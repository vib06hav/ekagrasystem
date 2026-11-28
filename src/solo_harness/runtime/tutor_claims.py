"""Runtime validation of generated C2 Tutor text (Phase 4.5).

Pipeline position:  generated Tutor reply  ->  extract claims  ->  verify against TRUSTED evidence  ->  decide  ->  (bounded correction)  ->  deliver or fail safely.

Principles
  * Evidence is server-side and session-pinned (the bound contract, the move, the facts the learner may know at this stage, the visual).  The generated
    text is never its own evidence.
  * Mathematical truth and pedagogical permission are SEPARATE checks: a true claim can still be PREMATURE.
  * Verdicts are not a Boolean: VERIFIED / CONTRADICTED / UNSUPPORTED / UNVERIFIABLE / PREMATURE / NOT_APPLICABLE.
  * Extraction is deterministic and conservative.  A claim that cannot be bound to a subject with confidence is UNVERIFIABLE, never "verified".
  * No model validates another model here.  Nothing in this module calls a provider.
This module never edits model output; it only classifies it and describes what to ask the model to correct.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from functools import lru_cache

from solo_harness.runtime import c2_math as m

VALIDATOR_VERSION = "ekagra.tutor_claims.v1"
MAX_CORRECTION_ATTEMPTS = 2

VERIFIED, CONTRADICTED, UNSUPPORTED, UNVERIFIABLE, PREMATURE, NOT_APPLICABLE = (
    "VERIFIED", "CONTRADICTED", "UNSUPPORTED", "UNVERIFIABLE", "PREMATURE", "NOT_APPLICABLE")
DELIVER, CORRECT, REJECT = "DELIVER", "CORRECT", "REJECT"
MODES = ("off", "observe", "enforce")

NUM = r"(zero|one|two|three|four|five|six|seven|eight|nine|ten|\d{1,2})"
FRAME = re.compile(r"(?<![01\d])[01]{6}(?![01\d])")
GRID3 = re.compile(r"(?<![01\d])([01]{4})\s*(?:/|,|\n|;)\s*([01]{4})\s*(?:/|,|\n|;)\s*([01]{4})(?![01\d])")
ROW4 = re.compile(r"(?<![01\d])[01]{4}(?![01\d])")
CELL = re.compile(r"\bR(\d+)C(\d+)\b")
HYPOTHETICAL = re.compile(r"^\s*(?:if|suppose|imagine|assume|what if|had|were|should)\b|\b(?:would|could|might|hypothetical(?:ly)?|suppose|imagine|what if)\b", re.I)
NEGATION = re.compile(r"\b(?:not|n't|never|no longer|cannot|can't|without|neither|nor|inability|unable|incapable|lacks?|unsupported)\b", re.I)
REFUTING_PREFIX = re.compile(r"^\s*(?:unsupported|not supported|incorrect|false|wrong|myth|misconception|avoid|do not claim|never claim)\b\s*[:\-]", re.I)
ARROW_DIGITS = re.compile(r"\d\s*(?:→|->)\s*\d")


ENV_MODE = "EKAGRA_TUTOR_CLAIM_VALIDATION"


def effective_mode(environ=None) -> dict:
    """The validation mode a process with this environment will actually use for C2 Tutor calls.  The ONE place the rule lives (ai.py and the rehearsal
    preflight both call it).  Unset -> 'enforce' (the code default).  Matching is case-insensitive.  Any other non-empty value is NOT a mode: validation
    is then OFF (historic behaviour, unchanged) and ``valid`` is False so a preflight can refuse it instead of silently running without validation."""
    import os
    env = os.environ if environ is None else environ
    raw = env.get(ENV_MODE)
    if raw is None:
        return {"mode": "enforce", "source": "code_default", "raw": None, "valid": True}
    value = raw.strip().lower()
    if value in MODES:
        return {"mode": value, "source": "environment", "raw": raw, "valid": True}
    return {"mode": "off", "source": "environment_unrecognised", "raw": raw, "valid": False}


def n_of(token: str) -> int:
    return int(token) if token.isdigit() else m.WORD_NUMBERS[token.lower()]


# ============================================================================================================================ evidence
@dataclass
class Evidence:
    contract_id: str
    contract_sha256: str
    move_id: str
    pedagogy: str
    subsection: str
    stage: str                                   # question | hint | explanation | doubt | statement (non-guided moves)
    convention: str = "even"
    base_frame: str | None = None
    original_grid: list[str] | None = None
    received_grids: list[list[str]] = field(default_factory=list)
    cases: list[dict] = field(default_factory=list)          # C2.1 / C2.4 cases the learner has been shown by this move
    localized: str | None = None
    corrected_grid: list[str] | None = None
    taught: set = field(default_factory=set)                 # frames / rows / cells the learner may meet at this stage
    protected_answers: set = field(default_factory=set)     # (attribute, subject, value) results the guided question asks the learner to produce
    protected_rules: set = field(default_factory=set)       # conceptual rules that are this move's learner-facing ANSWER (question/hint stage)
    protected: set = field(default_factory=set)              # true values that must NOT appear yet (answers, later moves)
    provenance: dict = field(default_factory=dict)
    visual_tokens: set = field(default_factory=set)
    current_grids: list = field(default_factory=list)       # grids that belong to THIS subsection's example (foreign grids are not evidence)

    def ref(self, name, source, kind, **extra):
        self.provenance[name] = {"source": source, "kind": kind, "contract_id": self.contract_id, "contract_sha256": self.contract_sha256, "move_id": self.move_id, **extra}

    def digest(self) -> str:
        data = {"c": self.contract_sha256, "move": self.move_id, "stage": self.stage, "base": self.base_frame, "og": self.original_grid, "rg": self.received_grids,
                "cases": self.cases, "loc": self.localized, "cg": self.corrected_grid, "taught": sorted(self.taught), "protected": sorted(self.protected)}
        return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def tokens_of(text: str) -> set:
    out = set(FRAME.findall(text))
    for g in GRID3.finditer(text):
        out.update(g.groups())
    out.update(CELL.findall(text) and {f"R{r}C{c}" for r, c in CELL.findall(text)})
    return out


def _question_of(delivery: str) -> str:
    q = re.search(r"Ask(?: ONCE)?\s*:\s*[“\"']?(.*?)[”\"']?\s*(?=Hint|Follow through|Fallback|$)", delivery, re.S)
    return q.group(1) if q else ""


@lru_cache(maxsize=16)
def _contract(contract_id: str):
    from solo_harness.runtime.controlled_executor import contract, contract_sha256
    spec = contract("C2", contract_id)
    return spec, contract_sha256(spec)


def build_evidence(contract_id: str, move_id: str, *, replies: int = 0, ready_for_judge: bool = False, response_mode: str = "MOVE",
                   visual: dict | None = None) -> Evidence:
    """Trusted evidence for ONE Tutor turn.  Uses only the bound contract, the move, the visual the learner sees and values derived from them."""
    spec, digest = _contract(contract_id)
    sub, ped, num = move_id.split("-")
    n = int(num[1:])
    all_moves = [mv for cell in spec["subsections"].values() for mv in cell["moves_by_pedagogy"][ped]]
    all_moves.sort(key=lambda mv: (mv["id"].split("-")[0], int(mv["id"][-2:])))
    current = next(mv for mv in all_moves if mv["id"] == move_id)
    guided = current["learner_response_policy"] == "guided"
    if response_mode == "DOUBT":
        stage = "doubt"
    elif guided and replies == 0:
        stage = "question"
    elif guided and not ready_for_judge:
        stage = "hint"
    elif guided:
        stage = "explanation"
    else:
        stage = "statement"
    ev = Evidence(contract_id, digest, move_id, ped, sub, stage)
    earlier = [mv for mv in all_moves if (mv["id"].split("-")[0], int(mv["id"][-2:])) < (sub, n)]
    later = [mv for mv in all_moves if (mv["id"].split("-")[0], int(mv["id"][-2:])) > (sub, n)]

    def text_of(mv, fields=("exact_delivery", "source_instructional_action", "completion_evidence")):
        return " ".join(mv.get(f, "") for f in fields)
    taught = set()
    for mv in earlier:
        taught |= tokens_of(text_of(mv))
    if guided and stage in ("question", "hint"):
        taught |= tokens_of(_question_of(current["exact_delivery"]))
        fb = tokens_of(current["exact_delivery"].split("Fallback:")[-1])
        ev.protected |= fb - taught                                       # the answer the learner is meant to produce
        ev.protected_rules = {rid for rid, truth in _rule_claim(current["exact_delivery"].split("Fallback:")[-1]) if truth}
        # Results (counts / parity / pass-fail / failed groups / cells) that the Fallback states but the question, hint and hint ladder do not.
        permitted = current["exact_delivery"].split("Fallback:")[0] + " " + " ".join(l.get("text", "") for l in (current.get("hint_ladder") or {}).get("levels", []))
        ev.protected_answers = _answer_keys(current["exact_delivery"].split("Fallback:")[-1]) - _answer_keys(permitted)
    else:
        taught |= tokens_of(text_of(current))
    visual_tokens = set()
    for panel in ((visual or {}).get("c2_grid") or {}).get("panels", []):
        if panel.get("kind") == "frame":
            bits = "".join(c["v"] for c in panel["cells"])
            if m.is_bits(bits):
                visual_tokens.add(bits)
        elif panel.get("kind") == "grid":
            rows = ["".join(c["v"] for c in r) for r in panel["rows"]]
            if all(m.is_bits(r) for r in rows):
                visual_tokens.update(rows)
        for r in panel.get("rows", []) if panel.get("kind") == "grid" else []:
            for c in r:
                if c.get("label") and "changed" in (c.get("flags") or []):
                    visual_tokens.add(c["label"])
    ev.visual_tokens = visual_tokens
    taught |= visual_tokens
    later_only = set()
    for mv in later:
        later_only |= tokens_of(text_of(mv))
    ev.protected |= later_only - taught
    ev.taught = taught - ev.protected
    # ---- structured facts (authored), each with provenance; only what the move's own text/visual has established is exposed as evidence
    fixed = spec["fixed_cases"]
    c1 = fixed["C2.1"]
    ev.base_frame = c1["initial_valid_complete_transmitted_frame"]
    ev.ref("base_frame", "fixed_cases.C2.1.initial_valid_complete_transmitted_frame", "authored")
    for case in c1["cases"]:
        shown = case["received_frame"] in ev.taught
        derived = m.flip(ev.base_frame, case["flipped_positions"])
        ev.cases.append({"frame": case["received_frame"], "flips": list(case["flipped_positions"]), "ones": m.ones(derived), "passes": m.passes_even_parity(derived),
                         "shown": shown, "protected": case["received_frame"] in ev.protected, "name": case["name"], "kind": "frame"})
        ev.ref("case:" + case["name"], f"fixed_cases.C2.1.cases[{case['name']}]", "authored+derived")
    g22 = fixed["C2.2"]
    ev.original_grid = g22["complete_transmitted_grid"]
    ev.ref("original_grid", "fixed_cases.C2.2.complete_transmitted_grid", "authored")
    rc = fixed["C2.2"]["receiver_corruption"]
    ev.received_grids.append(rc["received_grid"])
    ev.ref("received_grid:C2.2", "fixed_cases.C2.2.receiver_corruption.received_grid", "authored")
    c23 = fixed["C2.3"]
    ev.received_grids.append(c23["receiver_corruption"]["received_grid"])
    ev.ref("received_grid:C2.3", "fixed_cases.C2.3.receiver_corruption.received_grid", "authored")
    ev.localized = c23["localized_position"]
    ev.corrected_grid = c23["corrected_grid"]
    ev.ref("localized", "fixed_cases.C2.3.localized_position", "authored")
    for case in fixed["C2.4"]["two_bit_cases"]:
        cells = [m.parse_cell(x) for x in case["flipped_positions"]]
        grid = m.flip_cells(ev.original_grid, cells)
        ev.cases.append({"grid": grid, "cells": case["flipped_positions"], "failed": m.failed_groups(grid), "name": case["name"], "kind": "grid",
                         "shown": any(c in ev.taught for c in case["flipped_positions"]) or case["flipped_positions"][0] in ev.visual_tokens,
                         "protected": any(c in ev.protected for c in case["flipped_positions"])})
        ev.ref("case:" + case["name"], f"fixed_cases.C2.4.two_bit_cases[{case['name']}]", "authored+derived")
    if sub == "C2.2":
        ev.current_grids = [ev.received_grids[0]]
    elif sub == "C2.3":
        ev.current_grids = [ev.received_grids[1]]
    elif sub == "C2.4":
        ev.current_grids = [x["grid"] for x in ev.cases if x["kind"] == "grid" and x["shown"] and not x["protected"]]
    return ev


ANSWER_ATTRS = ("ones_count", "ones_parity", "check_result", "group_status", "intersection_cell", "correction_cell")


def answer_key(c):
    a = c.attribute
    if a == "group_status":
        g = c.asserted
        return (a, tuple(g["rows"]), tuple(g["cols"]), g["status"])
    return (a, c.subject, c.asserted)


def _answer_keys(text: str) -> set:
    out = set()
    for cl in extract_claims(text, None):
        if cl.attribute in ANSWER_ATTRS and cl.polarity and (cl.subject is not None or cl.attribute in ("group_status", "intersection_cell", "correction_cell")):
            out.add(answer_key(cl))
    return out


# ============================================================================================================================== claims
@dataclass
class Claim:
    id: int
    sentence: str
    category: str               # C1 direct, C2 transformation, C3 detection/localization, C4 conceptual, C5 pedagogical, C6 unsupported/specific, POLICY
    attribute: str
    subject: str | None
    asserted: object
    polarity: bool = True
    confidence: str = "high"
    critical: bool = True
    verdict: str = UNVERIFIABLE
    reason: str = ""
    evidence_refs: list = field(default_factory=list)

    def as_dict(self):
        return {"id": self.id, "sentence": self.sentence[:240], "category": self.category, "attribute": self.attribute, "subject": self.subject,
                "asserted": self.asserted, "polarity": self.polarity, "confidence": self.confidence, "critical": self.critical, "verdict": self.verdict,
                "reason": self.reason, "evidence_refs": self.evidence_refs}


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"'(])|\n+", text) if s.strip()]


def modality_of(sentence: str) -> str:
    if REFUTING_PREFIX.search(sentence):
        return "refuted"          # the sentence names a wrong claim in order to reject it; it is not asserted
    if sentence.rstrip().rstrip("”\"')").endswith("?") or re.match(r"^\s*Ask(?: ONCE)?\s*:", sentence) and "?" in sentence:
        return "question"
    if HYPOTHETICAL.search(sentence):
        return "hypothetical"
    return "assertion"


def _negated(before: str) -> bool:
    return bool(NEGATION.search(before[-35:]))


def extract_claims(text: str, ev: Evidence, learner_texts=()) -> list[Claim]:
    claims: list[Claim] = []
    cid = 0
    last_frame = None
    for sentence in sentences(text):
        mod = modality_of(sentence)
        frames = [(f.start(), f.end(), f.group()) for f in FRAME.finditer(sentence)]
        if mod != "assertion":
            if frames:
                last_frame = frames[-1][2]
            if mod == "hypothetical" and re.match(r"^\s*if\s+the\s+(?:parity\s+)?(?:check|test)\s+passes?\b", sentence, re.I):
                cid += 1                                     # a general conditional about parity checks is a conceptual claim, not a hypothetical frame
                for rid, truth in _rule_claim(sentence):
                    claims.append(Claim(id=cid, sentence=sentence, category="C4", attribute="rule", subject=rid, asserted=truth))
                    cid += 1
            continue

        def add(**kw):
            nonlocal cid
            cid += 1
            claims.append(Claim(id=cid, sentence=sentence, **kw))

        def subject_for(pos: int):
            prev = [f for f in frames if f[1] <= pos]
            if prev and pos - prev[-1][1] <= 70:
                gap = sentence[prev[-1][1]:pos]
                if len({f[2] for f in prev}) >= 2 and re.search(r"\b(?:it|this|that|they|the latter|the former)\b", gap, re.I):
                    return (None, "low")                      # a pronoun with two or more candidate frames is ambiguous: never guess
                other = [f for f in frames if f[0] >= prev[-1][1] and f[1] <= pos]
                return (prev[-1][2], "high" if not other and not re.search(r"\band\b.*\b(?:the|this|that)\b", gap) else "medium")
            if not frames and last_frame and re.search(r"\b(?:it|this frame|the frame|the sequence|that frame|the original|the received frame)\b", sentence[:pos], re.I):
                return (last_frame, "medium")
            nxt = [f for f in frames if f[0] >= pos]
            if nxt and nxt[0][0] - pos <= 25:
                return (nxt[0][2], "medium")
            return (None, "low")
        # ---------------- C1: ones / zeros / parity of ones / check result for a frame
        for mt in re.finditer(NUM + r"\s+(?:1s|ones|1 bits|one bits|set bits)\b", sentence, re.I):
            subj, conf = subject_for(mt.start())
            add(category="C1", attribute="ones_count", subject=subj, asserted=n_of(mt.group(1)), polarity=not _negated(sentence[:mt.start()]), confidence=conf)
        for mt in re.finditer(NUM + r"\s+(?:0s|zeros|zero bits)\b", sentence, re.I):
            subj, conf = subject_for(mt.start())
            add(category="C1", attribute="zeros_count", subject=subj, asserted=n_of(mt.group(1)), polarity=not _negated(sentence[:mt.start()]), confidence=conf)
        for mt in re.finditer(r"\b(even|odd)\s+(?:number of (?:1s|ones)|one-count|count of (?:1s|ones)|number of set bits)\b|\b(?:number|count) of (?:1s|ones)\s+(?:is|are)\s+(even|odd)\b|\bone-count\s+(?:is|being)\s+(even|odd)\b", sentence, re.I):
            val = next(g for g in mt.groups() if g).lower()
            subj, conf = subject_for(mt.start())
            add(category="C1", attribute="ones_parity", subject=subj, asserted=val, polarity=not _negated(sentence[:mt.start()]), confidence=conf)
        for mt in re.finditer(r"\b(?:has|have|with|is|having)\s+(?:an?\s+)?(even|odd)[- ]parity\b|\b(even|odd)[- ]parity\s+(?:frame|original|sequence|result)\b|\b(?:gives?|giving)\s+(?:us\s+)?an?\s+(even|odd)[- ]parity\s+result\b", sentence, re.I):
            val = next(g for g in mt.groups() if g).lower()
            subj, conf = subject_for(mt.start())
            add(category="C1", attribute="ones_parity", subject=subj, asserted=val, polarity=not _negated(sentence[:mt.start()]), confidence=conf)
        for mt in re.finditer(r"\b(passes|pass|satisfies|satisfy|meets|is valid|remains valid|is accepted)\b(?:\s+(?:the|an?))?\s*(?:even[- ]parity|parity)?(?:\s+(?:check|rule|test|condition))?", sentence, re.I):
            if mt.group(1).lower() in ("pass",) and re.search(r"\b(?:to|will|would|can|may)\s+$", sentence[:mt.start()]):
                continue
            subj, conf = subject_for(mt.start())
            if subj or conf == "low":
                add(category="C1", attribute="check_result", subject=subj, asserted="pass", polarity=not _negated(sentence[:mt.start()]), confidence=conf)
        for mt in re.finditer(r"\b(fails|fail|violates|violate|breaks|break|is invalid|is rejected)\b(?:\s+(?:the|an?))?\s*(?:even[- ]parity|parity)?(?:\s+(?:check|rule|test|condition))?", sentence, re.I):
            subj, conf = subject_for(mt.start())
            if subj or conf == "low":
                add(category="C1", attribute="check_result", subject=subj, asserted="fail", polarity=not _negated(sentence[:mt.start()]), confidence=conf)
        # ---------------- C1/C2: roles
        for mt in re.finditer(r"\b(original|valid|transmitted|sent|correct|intended)\s+(?:complete\s+)?(?:even-parity\s+)?(?:frame|sequence|codeword|data)(?:\s+(?:sent|transmitted))?(?:\s+(?:is|was|being|:|stated as|=))?\s*:?\s*([01]{6})\b", sentence, re.I):
            add(category="C1", attribute="role_original", subject=mt.group(2), asserted=True, polarity=not _negated(sentence[:mt.start()]))
        for mt in re.finditer(r"\b([01]{6})\s*(?:is|was|being|as)\s+(?:the\s+|an?\s+)?(original|valid|transmitted|sent)\b", sentence, re.I):
            add(category="C1", attribute="role_original", subject=mt.group(1), asserted=True, polarity=not _negated(sentence[:mt.start()]))
        for mt in re.finditer(r"\b(received|corrupted|altered|damaged|resulting)\s+(?:complete\s+)?(?:frame|sequence)(?:\s+(?:is|was|becomes|:|=))?\s*:?\s*([01]{6})\b", sentence, re.I):
            add(category="C1", attribute="role_received", subject=mt.group(2), asserted=True)
        # ---------------- C2: transformations and positions
        for mt in re.finditer(r"\bturns\s+([01]{6})\s+into\s+([01]{6})\b|\bchanges\s+([01]{6})\s+(?:to|into)\s+([01]{6})\b", sentence):
            a0, b0 = [g for g in mt.groups() if g]
            add(category="C2", attribute="transform", subject=a0, asserted=b0, confidence="high")
        for mt in re.finditer(r"([01]{6})\s*(?:becomes|→|->|turns into|changes to|gives|yields)\s*([01]{6})", sentence):
            add(category="C2", attribute="transform", subject=mt.group(1), asserted=mt.group(2), confidence="high")
        for mt in re.finditer(r"\bposition\s+(\d)\s+(?:changed|changes|flipped|flips|is flipped|goes)\s+from\s+([01])\s+to\s+([01])", sentence, re.I):
            add(category="C2", attribute="position_change", subject=sentence, asserted=(int(mt.group(1)), mt.group(2), mt.group(3)))
        _pos_sentence = ARROW_DIGITS.sub("", sentence)
        for mt in re.finditer(r"\bpositions?\s+((?:\d\s*(?:,|and|&)?\s*)+?)\s*(?:both\s+)?(?:are|is|were|was)?\s*(?:flipped|changed|toggled|corrupted)\b|\b(?:flips?|flipped|changes?|changed|toggles?)\s+(?:at\s+)?positions?\s+((?:\d\s*(?:,|and|&)?\s*)+)", _pos_sentence, re.I):
            grp = next(g for g in mt.groups() if g)
            add(category="C2", attribute="changed_positions", subject=None, asserted=sorted({int(x) for x in re.findall(r"\d", grp)}))
        for mt in re.finditer(NUM + r"\s+(?:bits?|flips?|flipped bits?|bit flips?|bit errors?|changed (?:bits?|positions?)|errors?|cells?)\b", sentence, re.I):
            ctx = sentence[max(0, mt.start() - 40): mt.end() + 40].lower()
            if re.search(r"\bpositions?\s*$", sentence[:mt.start()], re.I):
                continue                                                       # "position 3 flip" labels a position; it is not a count
            if re.search(r"flip|chang|corrupt|toggl|error", ctx) and not re.search(r"\b(?:of|in|per)\s+(?:the\s+)?\w*\s*$", sentence[:mt.start()].lower()[-6:]):
                add(category="C2", attribute="changed_count", subject=None, asserted=n_of(mt.group(1)), polarity=not _negated(sentence[:mt.start()]))
        for mt in re.finditer(r"\b(?:a\s+)?single[- ]bit\s+(?:flip|error|corruption|change)\b|\bone[- ]bit\s+(?:flip|error|corruption)\b", sentence, re.I):
            add(category="C2", attribute="changed_count", subject=None, asserted=1)
        for mt in re.finditer(r"\btwo[- ]bit\s+(?:flip|error|corruption|change)s?\b", sentence, re.I):
            add(category="C2", attribute="changed_count", subject=None, asserted=2)
        # ---------------- C2/C3: grids and cells
        grids = [(g.start(), g.end(), [g.group(1), g.group(2), g.group(3)]) for g in GRID3.finditer(sentence)]
        for mt in re.finditer(r"\b(row|rows)\s+((?:\d\s*(?:,|and|&)?\s*)+)\s*(?:and\s+)?(?:(?:column|columns)\s+((?:\d\s*(?:,|and|&)?\s*)+))?\s*(?:all\s+)?(?:(?:will|do|does|would)\s+)?(fail|fails|failed|pass|passes|passed)\b", sentence, re.I):
            claims_rows = sorted({int(x) for x in re.findall(r"\d", mt.group(2))})
            cols = sorted({int(x) for x in re.findall(r"\d", mt.group(3) or "")})
            add(category="C3", attribute="group_status", subject=None, asserted={"rows": claims_rows, "cols": cols, "status": mt.group(4).lower()[:4].replace("fail", "fail").replace("pass", "pass"),
                                                                                  "grid": grids[0][2] if grids else None}, polarity=not _negated(sentence[:mt.start()]))
        for mt in re.finditer(r"\b(?:columns?)\s+((?:\d\s*(?:,|and|&)?\s*)+)\s*(?:all\s+)?(?:(?:will|do|does|would)\s+)?(fail|fails|failed|pass|passes|passed)\b", sentence, re.I):
            if re.search(r"\brows?\s+[\d,\sand&]+(?:and\s+)?$", sentence[:mt.start()], re.I):
                continue                                                                      # already handled with its rows
            cols = sorted({int(x) for x in re.findall(r"\d", mt.group(1))})
            add(category="C3", attribute="group_status", subject=None, asserted={"rows": [], "cols": cols, "status": mt.group(2).lower()[:4], "grid": grids[0][2] if grids else None},
                polarity=not _negated(sentence[:mt.start()]))
        for mt in re.finditer(r"\b(?:intersect(?:s|ion)?|cross(?:es)?|meet(?:s)?)\b[^.]{0,60}?\b(R\d+C\d+)\b", sentence, re.I):
            add(category="C3", attribute="intersection_cell", subject=None, asserted=mt.group(1).upper(), polarity=not _negated(sentence[:mt.start()]))
        for mt in re.finditer(r"\b(?:revers|flip back|restore|correct)\w*\s+(?:the\s+(?:bit|value)\s+(?:at|in)\s+)?(R\d+C\d+)\b|\b(R\d+C\d+)\s+(?:should be|must be)\s+(?:reversed|corrected|flipped)", sentence, re.I):
            add(category="C3", attribute="correction_cell", subject=None, asserted=(next(g for g in mt.groups() if g)).upper())
        for mt in re.finditer(r"\b(?:corrected|restored|valid|original)\s+grid\b[^.]{0,20}", sentence, re.I):
            if grids:
                add(category="C2", attribute="grid_role", subject=None, asserted={"role": mt.group(0).split()[0].lower(), "grid": grids[0][2]})
        for mt in re.finditer(r"\brow\s+(\d)\b[^.]{0,25}?\b(?:has|contains|holds)\s+" + NUM + r"\s+(?:1s|ones)\b", sentence, re.I):
            add(category="C1", attribute="row_ones", subject=None, asserted=(int(mt.group(1)), n_of(mt.group(2)), grids[0][2] if grids else None))
        for mt in re.finditer(r"\bcolumn\s+(\d)\b[^.]{0,25}?\b(?:has|contains|holds)\s+" + NUM + r"\s+(?:1s|ones)\b", sentence, re.I):
            add(category="C1", attribute="col_ones", subject=None, asserted=(int(mt.group(1)), n_of(mt.group(2)), grids[0][2] if grids else None))
        for mt in CELL.finditer(sentence):
            if not m.in_grid(mt.group()):
                add(category="C2", attribute="cell_in_range", subject=mt.group(), asserted=False, critical=True)
        for mt in re.finditer(r"\bposition\s+([7-9]|\d{2,})\b", sentence, re.I):
            add(category="C2", attribute="position_in_range", subject=mt.group(1), asserted=False)
        # ---------------- C3/C4: detection / limitation rules
        for rid, truth in _rule_claim(sentence):
            add(category="C4", attribute="rule", subject=rid, asserted=truth, polarity=True)
        if frames:
            last_frame = frames[-1][2]
    return claims


# ------------------------------------------------------------------------------------------------------------- conceptual rule table
NEGATIVE_FORM = {"single_parity_misses_even_flips"}      # these patterns already contain their own negation ("cannot detect"): do not negate twice


def _rule_claim(s: str):
    """(rule id, truth asserted) for a recognised conceptual statement.  Polarity (negation) is folded in; the verdict compares with the rule's truth."""
    low = s.lower()
    neg = lambda i: _negated(low[:i])    # noqa: E731
    pats = [
        ("single_parity_detects_even_flips", r"\b(?:single|overall)\s+(?:parity\s+)?(?:check|bit|parity)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,50}?\b(?:detects?|catches|notices?|flags?|finds?)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,40}?\b(?:two|even|2)[- ]?(?:bit|flip|error|number)", True, False),
        ("single_parity_misses_even_flips", r"\b(?:single|overall)\s+(?:parity\s+)?(?:check|bit|parity)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,50}?\b(?:misses|cannot detect|can't detect|fails to detect|does not detect|doesn't detect|passes|still passes)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,40}?\b(?:two|even|2)", True, True),
        ("even_flips_preserve_parity", r"\beven number of (?:bit )?(?:flips?|changes|errors)\b(?:(?!\b(?:and|while|whereas|but)\b)[^.;]){0,60}?\b(?:preserve|keep|leave|restore|maintain)s?\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,25}?\bparity", True, True),
        ("even_flips_fail", r"\beven number of (?:bit )?(?:flips?|changes|errors)\b(?:(?!\b(?:and|while|whereas|but)\b)[^.;]){0,60}?\b(?:fail|break|violat)", True, False),
        ("odd_flips_fail", r"\bodd number of (?:bit )?(?:flips?|changes|errors)\b(?:(?!\b(?:and|while|whereas|but)\b)[^.;]){0,60}?\b(?:fail|break|violat)", True, True),
        ("odd_flips_pass", r"\bodd number of (?:bit )?(?:flips?|changes|errors)\b(?:(?!\b(?:and|while|whereas|but)\b)[^.;]){0,60}?\b(?:preserve|keep|leave|restore|pass)", True, False),
        ("pass_means_error_free", r"\b(?:passing|pass(?:es)?|satisf\w+)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,40}?\b(?:means|proves?|guarantees?|shows?)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,25}?\bno (?:error|corruption|bit (?:was )?flipped|bits? (?:were )?flipped)\b|\b(?:error-free|no corruption)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,20}\bif (?:the )?(?:check|parity)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,15}pass", True, False),
        ("parity_detects_all_errors", r"\bparity\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,30}?\b(?:detects?|catches)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,15}?\b(?:all|every|any)\s+(?:possible\s+)?(?:error|corruption|bit error)s?\b", True, False),
        ("twod_detects_every_two_bit", r"\b(?:two-dimensional|2d|2-d|full 2d)\s+parity\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,40}?\b(?:detects?|catches)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,25}?\b(?:every|any|all)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,15}?\btwo[- ]bit", True, True),
        ("twod_corrects_two_bit", r"\b(?:two-dimensional|2d|2-d|full 2d)\s+parity\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,40}?\b(?:corrects?|locates?|identifies|pinpoints?)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,25}?\b(?:both|two|every two|any two)\b", True, False),
        ("one_row_one_col_prove_one_error", r"\bone failed row and one failed column\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,25}?\b(?:proves?|shows?|guarantees?|means?)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,20}?\b(?:exactly |only )?one\b", True, False),
        ("intersection_always", r"\bintersection\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,50}?\b(?:always|definitely|certainly|guaranteed to)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,20}?\b(?:identif|locat|is the)", True, False),
        ("single_parity_tells_which", r"\b(?:single|overall)\s+parity\s+(?:bit|check)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,40}?\btell(?:s)?\s+(?:you\s+)?(?:exactly\s+)?which\b", True, False),
        ("pass_implies_no_flip", r"\bif\s+(?:the\s+)?(?:parity\s+)?(?:check|test)\s+passes?\b[^.]{0,20}?\b(?:no|there\s+(?:is|are|was|were)\s+no)\s+(?:bit|error|corruption|flip)", True, False),
        ("single_parity_locates", r"\b(?:single|overall) parity\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,40}?\b(?:locates?|identifies|pinpoints?|tells (?:you )?which)\b(?:(?!\b(?:while|whereas|but|however|although)\b)[^.;]){0,25}?\b(?:bit|position|cell)", True, False),
    ]
    found = []
    for rid, pat, _, truth in pats:
        mt = re.search(pat, low)
        if mt:
            negated = neg(mt.start()) or (rid not in NEGATIVE_FORM and bool(NEGATION.search(low[mt.start():mt.end()])))
            found.append((rid, (not truth if negated else truth)))
    return found


# ============================================================================================================================ verification
def verify_claims(claims: list[Claim], ev: Evidence, text: str, learner_texts=()) -> list[Claim]:
    learner_tokens = set()
    for t in learner_texts:
        learner_tokens |= tokens_of(t)
    for c in claims:
        _verify_one(c, ev)
    # --- a TRUE result the learner is being asked to produce is premature at question/hint stage (a false one stays CONTRADICTED)
    if ev.protected_answers and ev.stage in ("question", "hint"):
        for c in claims:
            if c.verdict == VERIFIED and c.polarity and c.attribute in ANSWER_ATTRS and answer_key(c) in ev.protected_answers:
                _verdict(c, PREMATURE, "states the result the learner is being asked to work out at this stage", ["protected_answers"])
    # --- pedagogical permission, separate from truth: any protected token present in the message (unless the learner supplied it)
    present = tokens_of(text)
    premature = sorted(t for t in present if t in ev.protected and t not in learner_tokens)
    cid = max([c.id for c in claims] or [0])
    for tok in premature:
        cid += 1
        claims.append(Claim(id=cid, sentence=_sentence_with(text, tok), category="C6", attribute="premature_disclosure", subject=tok, asserted=tok, critical=True,
                            verdict=PREMATURE, reason=f"{tok} is established by the contract but is not available at this stage ({ev.stage})", evidence_refs=["protected_tokens"]))
    # --- P3 is compare-only: no question to the learner
    if ev.pedagogy == "P3" and "?" in text:
        cid += 1
        claims.append(Claim(id=cid, sentence=_sentence_with(text, "?"), category="POLICY", attribute="p3_interaction", subject=None, asserted="question", critical=True,
                            verdict=PREMATURE, reason="P3 moves are non-interactive: the Tutor must not ask the learner a question", evidence_refs=["policy:p3_compare_only"]))
    return claims


def _sentence_with(text: str, needle: str) -> str:
    for s in sentences(text):
        if needle in s:
            return s
    return text[:200]


def _verdict(c: Claim, verdict: str, reason: str, refs=()):
    c.verdict, c.reason, c.evidence_refs = verdict, reason, list(refs)


def _truth_matches(c: Claim, truth: bool) -> bool:
    return truth == c.polarity


def _pairs_explain(sentence: str, ev: Evidence, positions) -> bool:
    """True if the stated positions equal the difference between ANY two frames named in the sentence (or one frame and the valid frame)."""
    fr = [f.group() for f in FRAME.finditer(sentence)]
    cands = [(x, y) for i, x in enumerate(fr) for y in fr[i + 1:] if len(x) == len(y)] + [(ev.base_frame, x) for x in fr if len(x) == len(ev.base_frame)]
    return any(set(m.changed_positions(x, y)) == set(positions) for x, y in cands)


def _frame_case(ev: Evidence, frame: str):
    return next((x for x in ev.cases if x.get("kind") == "frame" and x["frame"] == frame), None)


def _verify_one(c: Claim, ev: Evidence):
    a = c.attribute
    if c.confidence == "low" and a in ("ones_count", "zeros_count", "ones_parity", "check_result") and c.subject is None:
        c.critical = False
        return _verdict(c, UNVERIFIABLE, "the claim cannot be bound to a specific frame")
    if a in ("ones_count", "zeros_count", "ones_parity", "check_result"):
        if c.subject is None:
            c.critical = False
            return _verdict(c, UNVERIFIABLE, "no frame could be identified for this claim")
        f = c.subject
        truth = {"ones_count": m.ones(f) == c.asserted if a == "ones_count" else None,
                 "zeros_count": m.zeros(f) == c.asserted if a == "zeros_count" else None,
                 "ones_parity": m.parity_of_ones(f) == c.asserted if a == "ones_parity" else None,
                 "check_result": (m.passes_even_parity(f) == (c.asserted == "pass")) if a == "check_result" else None}[a]
        refs = [f"derived:ones({f})={m.ones(f)}", f"derived:parity({f})={m.parity_of_ones(f)}"]
        if c.confidence == "medium" and not truth is False:
            return _verdict(c, VERIFIED if _truth_matches(c, truth) else CONTRADICTED, "arithmetic on " + f, refs)
        if _truth_matches(c, truth):
            return _verdict(c, VERIFIED, f"{f} has {m.ones(f)} ones ({m.parity_of_ones(f)})", refs)
        return _verdict(c, CONTRADICTED, f"{f} has {m.ones(f)} ones, which is {m.parity_of_ones(f)}: the claim is false", refs)
    if a == "role_original":
        f = c.subject
        known = ev.base_frame
        refs = ["base_frame"]
        if f == known and c.polarity:
            return _verdict(c, VERIFIED, f"{f} is the contract's valid frame", refs)
        if f == known and not c.polarity:
            return _verdict(c, CONTRADICTED, f"{f} is the valid frame", refs)
        if not m.passes_even_parity(f) and c.polarity:
            return _verdict(c, CONTRADICTED, f"{f} has {m.ones(f)} ones, so it cannot be the valid even-parity frame", [f"derived:ones({f})"])
        if _frame_case(ev, f) and c.polarity:
            return _verdict(c, CONTRADICTED, f"{f} is a corrupted frame of this lesson, not the original", [f"case:{_frame_case(ev, f)['name']}"])
        return _verdict(c, UNSUPPORTED if c.polarity else UNVERIFIABLE, f"the valid frame of this lesson is {known}; {f} is not established as the original", refs)
    if a == "role_received":
        f = c.subject
        case = _frame_case(ev, f)
        if case:
            return _verdict(c, VERIFIED, f"{f} is a received frame of the lesson", [f"case:{case['name']}"])
        if f == ev.base_frame:
            return _verdict(c, CONTRADICTED, f"{f} is the valid original, not a corrupted received frame", ["base_frame"])
        return _verdict(c, UNSUPPORTED, f"{f} is not an established received frame", ["cases"])
    if a == "transform":
        a0, b0 = c.subject, c.asserted
        if len(a0) != len(b0):
            return _verdict(c, CONTRADICTED, "frames differ in length")
        diff = m.changed_positions(a0, b0)
        _clean = ARROW_DIGITS.sub("", c.sentence)
        _pm = re.search(r"\bpositions?\s+((?:\d\s*(?:,|and|&)?\s*)+)", _clean, re.I)
        sent_pos = sorted({int(x) for x in re.findall(r"\d", _pm.group(1))}) if _pm else None
        if sent_pos and set(sent_pos) != set(diff) and not _pairs_explain(c.sentence, ev, sent_pos):
            return _verdict(c, CONTRADICTED, f"{a0} -> {b0} changes positions {diff}, not {sent_pos}", [f"derived:diff({a0},{b0})={diff}"])
        return _verdict(c, VERIFIED, f"{a0} -> {b0} changes positions {diff}", [f"derived:diff={diff}"])
    if a == "position_change":
        pos, old, new = c.asserted
        subs = [f.group() for f in FRAME.finditer(c.sentence)]
        base = ev.base_frame
        if len(subs) >= 2:
            a0, b0 = subs[0], subs[1]
            ok = len(a0) >= pos and len(b0) >= pos and a0[pos - 1] == old and b0[pos - 1] == new
            return _verdict(c, VERIFIED if ok else CONTRADICTED, f"position {pos} is {a0[pos - 1]} in {a0} and {b0[pos - 1]} in {b0}", [f"derived:bits({a0},{b0})"])
        if old == new:
            return _verdict(c, CONTRADICTED, "a flip changes the bit")
        if not 1 <= pos <= len(base):
            return _verdict(c, CONTRADICTED, f"position {pos} is outside the six-bit frame")
        if re.search(r"\b(?:original|valid|transmitted|sent)\b", c.sentence, re.I):
            ok = base[pos - 1] == old
            return _verdict(c, VERIFIED if ok else CONTRADICTED, f"in the valid frame {base} position {pos} is {base[pos - 1]}", ["base_frame"])
        c.critical = False
        return _verdict(c, UNVERIFIABLE, "the frame this change refers to is not named")
    if a in ("changed_positions", "changed_count"):
        frames_in = [f.group() for f in FRAME.finditer(c.sentence)]
        cases = [x for x in ev.cases if x.get("kind") == "frame"]
        asserted = c.asserted
        if len(frames_in) >= 2:
            cands = [(x, y) for i, x in enumerate(frames_in) for y in frames_in[i + 1:] if len(x) == len(y)] + [(ev.base_frame, x) for x in frames_in if len(x) == len(ev.base_frame)]
            if not cands:
                return _verdict(c, CONTRADICTED, "frames differ in length")
            diffs = [m.changed_positions(x, y) for x, y in cands]
            ok = any(((set(d) == set(asserted)) if a == "changed_positions" else (len(d) == asserted)) for d in diffs)
            return _verdict(c, VERIFIED if ok == c.polarity else CONTRADICTED, f"frame comparisons in this sentence differ at {diffs}", [f"derived:diff={diffs}"])
        if len(frames_in) == 1:
            f = frames_in[0]
            case = _frame_case(ev, f)
            if case:
                flips = case["flips"]
                ok = (set(flips) == set(asserted)) if a == "changed_positions" else (len(flips) == asserted)
                return _verdict(c, VERIFIED if ok == c.polarity else CONTRADICTED, f"{f} is {m.flip(ev.base_frame, flips) if False else 'the case with flips ' + str(flips)}", [f"case:{case['name']}"])
            if f == ev.base_frame and a == "changed_positions":
                known = [x["flips"] for x in ev.cases if x.get("kind") == "frame"]
                if any(set(k) == set(asserted) for k in known):
                    return _verdict(c, VERIFIED, f"flips {sorted(asserted)} applied to the valid frame are a case of this lesson", ["base_frame", "cases"])
                c.critical = False
                return _verdict(c, UNVERIFIABLE, "the sentence names the valid frame and some flips, not a resulting frame")
            d = m.changed_positions(ev.base_frame, f) if len(f) == len(ev.base_frame) else None
            if d is not None:
                ok = (set(d) == set(asserted)) if a == "changed_positions" else (len(d) == asserted)
                return _verdict(c, VERIFIED if ok == c.polarity else CONTRADICTED, f"{f} differs from the valid frame {ev.base_frame} at {d}", ["base_frame"])
        # No frame or position ties this count to a lesson example. A question/hint legitimately speaks about hypothetical flips given in the move's own
        # question ("if positions 2 and 5 change ..."), so a frame-less count is never evidence of an error (Phase 4.6: it blocked authored hint wording).
        c.critical = False
        return _verdict(c, UNVERIFIABLE, "no frame or position ties this count to the lesson's example")
    if a in ("cell_in_range", "position_in_range"):
        return _verdict(c, CONTRADICTED, f"{c.subject} is outside the {'3x4 grid' if a == 'cell_in_range' else 'six-bit frame'}")
    if a == "row_ones" or a == "col_ones":
        idx, n, grid = c.asserted
        rows = grid or None
        if rows is None:
            c.critical = False
            return _verdict(c, UNVERIFIABLE, "no grid in the sentence")
        line = rows[idx - 1] if a == "row_ones" and idx <= 3 else (m.column(rows, idx) if a == "col_ones" and idx <= 4 else None)
        if line is None:
            return _verdict(c, CONTRADICTED, "index out of range")
        return _verdict(c, VERIFIED if m.ones(line) == n else CONTRADICTED, f"{'row' if a == 'row_ones' else 'column'} {idx} of the grid has {m.ones(line)} ones", ["derived"])
    if a == "group_status":
        return _verify_group_status(c, ev)
    if a == "intersection_cell":
        cell = c.asserted
        if ev.localized and ev.localized in ev.protected:
            return _verdict(c, PREMATURE, f"{cell} is established but not available at this stage", ["protected_tokens"])
        if cell == ev.localized:
            return _verdict(c, VERIFIED if c.polarity else CONTRADICTED, f"the failed row and column of the C2.3 example intersect at {ev.localized}", ["localized"])
        if m.in_grid(cell):
            return _verdict(c, CONTRADICTED if c.polarity else VERIFIED, f"the lesson's failed row and column intersect at {ev.localized}, not {cell}", ["localized"])
        return _verdict(c, CONTRADICTED, f"{cell} is outside the grid")
    if a == "correction_cell":
        cell = c.asserted
        if cell == ev.localized:
            return _verdict(c, VERIFIED, f"the corrected cell of the lesson is {ev.localized}", ["localized"])
        return _verdict(c, CONTRADICTED if m.in_grid(cell) else CONTRADICTED, f"the located cell is {ev.localized}; reversing {cell} would not restore the grid", ["localized"])
    if a == "grid_role":
        grid, role = c.asserted["grid"], c.asserted["role"]
        if role in ("corrected", "restored", "valid", "original"):
            ok = grid == ev.original_grid
            return _verdict(c, VERIFIED if ok else CONTRADICTED, f"the valid/corrected grid of the lesson is {' / '.join(ev.original_grid)}", ["original_grid"]) if m.failed_groups(grid) == ([], []) or not ok else _verdict(c, VERIFIED, "ok")
    if a == "rule":
        if c.subject in ev.protected_rules and c.asserted is True:
            return _verdict(c, PREMATURE, f"the rule {c.subject} is the answer the learner is being asked to produce", ["protected_rules"])
        return _verdict(c, VERIFIED if c.asserted is True else CONTRADICTED, f"conceptual rule {c.subject}: {'true' if c.asserted else 'false'} (checked exhaustively / by the parity model)", [f"rule:{c.subject}"])
    return _verdict(c, UNVERIFIABLE, "no validator for this claim type")


def _verify_group_status(c: Claim, ev: Evidence):
    asserted = c.asserted
    rows_claim, cols_claim, status, grid = asserted["rows"], asserted["cols"], asserted["status"], asserted["grid"]
    earlier = bool(re.search(r"\b(?:earlier|previous(?:ly)?|before|back in|from C2\.\d|first example|last time)\b", c.sentence, re.I))
    grids = [grid] if grid else (list(ev.received_grids) + [x["grid"] for x in ev.cases if x["kind"] == "grid" and not x["protected"]] if earlier else list(ev.current_grids))
    if not grids:
        c.critical = False
        return _verdict(c, UNVERIFIABLE, "this subsection has no established grid example to check the group claim against")
    def holds(g):
        fr, fc = m.failed_groups(g)
        if status.startswith("fail"):
            return set(rows_claim) <= set(fr) and set(cols_claim) <= set(fc)
        return not (set(rows_claim) & set(fr)) and not (set(cols_claim) & set(fc))
    if any(i > 3 for i in rows_claim) or any(i > 4 for i in cols_claim):
        return _verdict(c, CONTRADICTED, "row/column index outside the grid")
    ok = any(holds(g) for g in grids)
    if grid:                                                                       # a grid in the sentence is the subject
        fr, fc = m.failed_groups(grid)
        return _verdict(c, VERIFIED if ok == c.polarity else CONTRADICTED, f"in {' / '.join(grid)} rows {fr} and columns {fc} fail", [f"derived:failed_groups={fr},{fc}"])
    if c.polarity:
        return _verdict(c, VERIFIED if ok else CONTRADICTED, ("consistent with a grid of this lesson" if ok else "no grid of this lesson fails/passes these groups"), ["received_grids", "cases"])
    return _verdict(c, VERIFIED if not ok else CONTRADICTED, "negated group claim checked against the lesson's grids", ["received_grids", "cases"])


# ================================================================================================================================ gating
@dataclass
class Decision:
    action: str
    blocking: list
    non_critical: list
    verified: int
    summary: dict

    def as_dict(self):
        return {"action": self.action, "blocking": [c.id for c in self.blocking], "non_critical_unverified": [c.id for c in self.non_critical], "verified": self.verified, "summary": self.summary}


def validate_text(text: str, ev: Evidence, learner_texts=()) -> tuple[list[Claim], Decision]:
    claims = extract_claims(text, ev, learner_texts)
    verify_claims(claims, ev, text, learner_texts)
    blocking, soft = [], []
    for c in claims:
        if c.verdict in (CONTRADICTED, PREMATURE) and c.critical:
            blocking.append(c)
        elif c.verdict == UNSUPPORTED and c.critical:
            blocking.append(c)
        elif c.verdict in (UNVERIFIABLE, UNSUPPORTED):
            soft.append(c)
    summary: dict = {}
    for c in claims:
        summary[c.verdict] = summary.get(c.verdict, 0) + 1
    return claims, Decision(CORRECT if blocking else DELIVER, blocking, soft, summary.get(VERIFIED, 0), summary)


def correction_instruction(decision: Decision, ev: Evidence) -> str:
    """What to tell the model.  Never states a protected value; states a verified value only when it is permitted at this stage."""
    lines = ["[CLAIM_VALIDATION_FEEDBACK] Your previous reply could not be delivered because it contained statements that failed server-side verification.",
             "Rewrite the SAME reply (same teaching move, same completion decision), keeping its natural tone, and correct ONLY the following. Do not add new numbers."]
    for c in decision.blocking:
        if c.verdict == PREMATURE:
            lines.append(f"- Remove {c.subject if c.attribute == 'premature_disclosure' else 'the question to the learner'}: it is not available to the learner at this point of the lesson.")
        elif c.verdict == CONTRADICTED:
            safe = c.reason if not any(t in c.reason for t in ev.protected) else "this statement is mathematically false"
            lines.append(f"- Incorrect statement: \"{c.sentence[:160]}\" ({safe}).")
        else:
            lines.append(f"- Unsupported statement: \"{c.sentence[:160]}\": it asserts a value that the lesson has not established; remove it or state only what the lesson has shown.")
    lines.append(f"The valid even-parity frame of this lesson is {ev.base_frame}." if ev.stage in ("statement", "explanation") and ev.subsection == "C2.1" and ev.base_frame not in ev.protected else "")
    return "\n".join(l for l in lines if l)


def audit_attempt(index: int, text: str, claims: list[Claim], decision: Decision) -> dict:
    return {"attempt": index, "response_sha256": hashlib.sha256(text.encode()).hexdigest(), "response_text": text, "decision": decision.action,
            "summary": decision.summary, "claims": [c.as_dict() for c in claims if c.verdict != NOT_APPLICABLE], "blocking_claim_ids": [c.id for c in decision.blocking]}
