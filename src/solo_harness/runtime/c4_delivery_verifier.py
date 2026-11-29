"""Deterministic C4 delivery-claim verification.

Why this exists.  Real-model validation (Prompt 7) showed the semantic Conversation Judge is a good judge of whether a teaching move was DELIVERED
(it caught every omission and every keyword-only message) but not a reliable verifier of the arithmetic inside the delivery: it approved a message whose
flip counts and results were wrong, and it noticed later-move content only once in six.  This module checks exactly those things, deterministically, from
the active contract's own data.

Division of labour (hybrid):
* semantic Judge     - was the required explanation delivered, with the required elements, in acceptable words?  (unchanged)
* this verifier      - are the explicit bit strings, group readings, flip counts, PASS/FAIL results and detected/undetected conclusions CORRECT for the case
                       the message is talking about, and does the message assert results that belong to a LATER move?

It is NOT a natural-language understanding system.  It extracts a small, constrained set of explicit claims and checks each one against structured data.
Anything it cannot interpret confidently is reported as UNCERTAIN, never converted into an accusation.  A statement that merely mentions an allowed value
without asserting it as a result is ignored, and a learner/Tutor may freely derive anything from the premise: only assertions about a case that a later
move introduces are leakage.

Outputs (``verify_move_delivery``): status PASS | FLAG | FAIL with findings of kind CONTRADICTION, LEAK or UNCERTAIN.  FAIL means "do not accept ADVANCE";
FLAG means "accepted, but recorded for staff review".  Nothing here concerns learner mastery.
"""
from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field
from functools import lru_cache

from solo_harness.runtime.controlled_executor import contract

LABEL = r"(?:D[1-4]|X[1-4]|[PQRSTU])"
ITEM = rf"(?:(?:the\s+)?(?:(?:checking|data)\s+)?(?:bits?|positions?)\s+)?{LABEL}"
LIST = rf"{ITEM}(?:\s*(?:,|and|\+|&)\s*(?:and\s+)?{ITEM})*"
FRAME = re.compile(r"(?<![0-9])[01]{6,7}(?![0-9])")
NUMBER_WORDS = {"zero": 0, "no": 0, "none": 0, "one": 1, "a single": 1, "single": 1, "two": 2, "three": 3, "four": 4, "five": 5}
NUM = r"(?<!from )(?<!From )(?<!from a )(?<!From a )(zero|no|one|a single|single|two|three|four|five|\d)"
VERDICT = r"(PASS(?:ES|ED)?|FAIL(?:S|ED)?)"


# ------------------------------------------------------------------------------------------------------------------------------ structured data
@dataclass(frozen=True)
class System:
    name: str
    order: tuple
    groups: dict
    valid: dict

    def outcome(self, flips):
        bits = dict(self.valid)
        for position in flips:
            bits[position] = "1" if bits[position] == "0" else "0"
        groups = {}
        for g, members in self.groups.items():
            reading = "".join(bits[p] for p in members)
            groups[g] = {"flips": len(set(flips) & set(members)), "reading": reading, "result": "PASS" if reading.count("1") % 2 == 0 else "FAIL"}
        return {"frame": "".join(bits[p] for p in self.order), "groups": groups, "detected": any(v["result"] == "FAIL" for v in groups.values())}

    def diff(self, frame):
        return frozenset(p for p, b in zip(self.order, frame) if self.valid[p] != b)

    @property
    def valid_frame(self):
        return "".join(self.valid[p] for p in self.order)


@lru_cache(maxsize=1)
def systems() -> dict:
    fixed = contract("C4")["fixed_cases"]
    base = fixed["C4.1"]
    groups = {k: tuple(v["members"]) for k, v in base["groups"].items()}
    alt = fixed["C4.3"]["additional_check_alternatives"]
    xy = fixed["C4.3"]["transfer_arrangement"]

    def build(name, order, g, seq):
        return System(name, tuple(order), g, dict(zip(order, seq)))
    return {
        "base": build("base", base["position_order"], groups, base["initial_complete_sequence"]),
        "candA": build("candA", alt["candidate_A"]["position_order"], {**groups, "C": tuple(alt["candidate_A"]["added_group_members"])}, alt["candidate_A"]["initial_complete_sequence"]),
        "candB": build("candB", alt["candidate_B"]["position_order"], {**groups, "C": tuple(alt["candidate_B"]["added_group_members"])}, alt["candidate_B"]["initial_complete_sequence"]),
        "xy": build("xy", xy["position_order"], {k: tuple(v["members"]) for k, v in xy["groups"].items()}, xy["initial_complete_sequence"]),
    }


@lru_cache(maxsize=1)
def labelled_cases() -> dict:
    """'D' -> frozenset of flips for the contract's error case ``case_D_...`` (C4.2 fixed case)."""
    out = {}
    for key, case in contract("C4")["fixed_cases"]["C4.2"]["error_cases"].items():
        m = re.match(r"case_([A-G])_", key)
        if m:
            out[m.group(1)] = frozenset(case["flipped_positions"])
    return out


CASE_LABEL = re.compile(r"\b(?:Case |Change |Pattern )?([D-G])(?= puts\b| holds\b| has\b| flips\b| is\b| gives\b| stays\b| with\b)|\b(?:Case|Change|Pattern) ([A-G1-9])\b")
GENERAL = re.compile(r"\b(?:whenever|exactly when|if and only if|iff|any change|every change|always|never|neither|claim|false|true|refut|justified|warranted|in general|universally|automatically|guarantee[sd]?|generally|depends|depend|whether|decides?|determines?|unless|takeaway|in summary|overall|principle|rule|number of (?:bit |bits )?flips|checks only)\b|['\"]", re.I)
OUTCOME = re.compile(r"\b(?:PASS(?:ES)?|FAIL(?:S|ED)?|detect(?:ed|s)?|undetected|catch(?:es)?|caught|miss(?:es|ed)?|escape[sd]?|slips?|goes unnoticed|reads?)\b", re.I)

MOVE_ORDER = [(s, n) for s in ("C4.1", "C4.2", "C4.3") for n in range(1, 6)]


def _move_index(move) -> int:
    section, _, number = move["id"].split("-")
    return MOVE_ORDER.index((section, int(number[1:])))


@lru_cache(maxsize=1)
def case_introductions() -> dict:
    """(system, frozenset(flips)) -> index of the first move whose scoped facts contain that case.  Derived from the contract, never hard-coded."""
    from solo_harness.runtime import controlled_unified_prompts as prompts
    intro: dict = {}
    c4 = contract("C4")["subsections"]
    for idx, (sub, number) in enumerate(MOVE_ORDER):
        facts = prompts._selected_facts(c4[sub]["moves_by_pedagogy"]["P1"][number - 1])
        found = []
        for case in (facts.get("error_cases") or {}).values():
            found.append(("base", frozenset(case["flipped_positions"])))
        if facts.get("specified_target"):
            found.append(("base", frozenset(facts["specified_target"]["flipped_positions"])))
        alternatives = facts.get("additional_check_alternatives") or {}
        for key, system in (("candidate_A", "candA"), ("candidate_B", "candB")):
            if key in alternatives and facts.get("specified_target"):
                found.append((system, frozenset(facts["specified_target"]["flipped_positions"])))
        if facts.get("reverse_target"):
            flips = frozenset(facts["reverse_target"]["flipped_positions"])
            found += [("base", flips), ("candA", flips), ("candB", flips)]
        for case in ((facts.get("transfer_arrangement") or {}).get("cases") or {}).values():
            found.append(("xy", frozenset(case["flipped_positions"])))
        for key in found:
            intro.setdefault(key, idx)
    return intro


# ------------------------------------------------------------------------------------------------------------------------------ findings
@dataclass
class Finding:
    kind: str          # CONTRADICTION | LEAK | UNCERTAIN
    rule: str
    sentence: str
    claimed: str = ""
    expected: str = ""

    def as_dict(self):
        return {"kind": self.kind, "rule": self.rule, "sentence": self.sentence[:240], "claimed": self.claimed, "expected": self.expected}


@dataclass
class Context:
    system: str | None = None
    flips: frozenset | None = None
    ambiguous: bool = False


# ------------------------------------------------------------------------------------------------------------------------------ text handling
def clean(text: str) -> str:
    text = text.replace("→", " to ").replace("·", " ").replace("\u2019", "'")
    text = re.sub(r"[*_`]", "", text)
    text = re.sub(r"(?m)^\s*>\s*", "", text)
    return text


def blocks(text: str) -> list:
    out = []
    for chunk in re.split(r"\n\s*\n|\n(?=\s*(?:\d+[.)]|[-•])\s)", clean(text)):
        chunk = re.sub(r"^\s*(?:\d+[.)]|[-•])\s*", "", chunk).strip()
        if chunk:
            out.append(re.sub(r"\s+", " ", chunk))
    return out


def sentences(block: str) -> list:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(])", block) if s.strip()]


def _labels(text):
    return re.findall(LABEL, text)


def _list_labels(fragment):
    return frozenset(re.findall(LABEL, fragment))


FLIP_PATTERNS = [
    re.compile(rf"\b({LIST})\s+(?:(?:both|all|also|then)\s+)?(?:(?:are|is|were|was|get|got)\s+)?(?i:flips?|flipped|changes?|changed|altered|alters|undergo(?:es)?|differ)\b"),
    re.compile(rf"\b(?i:flips?|flipping|flipped|changes?|changing|altering|altered)\s+(?:(?i:just|only|merely)\s+)?(?:positions?\s+)?({LIST})\b"),
    re.compile(rf"\b(?i:change|case|pattern)\s+(?:\d+|[A-Z])\s*[,:(]\s*(?:the\s+)?({LIST})\b"),
    re.compile(rf"\b(?i:flips?|flipped) (?:of|in|at) ({LIST})\b"),
    re.compile(rf"\b(?i:changes?|errors?|patterns?|flips?)\s+(?:of|with|involving)\s+({LIST})\b"),
    re.compile(rf"\b({LIST})\s+(?:is|are)\s+(?i:zero|no|one|a single|two|three|four|five|\d)\s+flips?\b"),
    re.compile(rf"\b({LIST})\s+(?i:puts?|places?|produces?|causes?|gives?|contributes?)\s+(?i:zero|no|one|a single|two|three|four|five|\d)\s+flips?\b"),
    re.compile(rf"\b(?i:take|suppose|imagine|try|consider|say)\s+(?:(?i:that|flipping)\s+)?({LIST})\s*(?:[:,.]|(?i:instead|flip|flips)\b|$)"),
]


def explicit_flip_sets(sentence: str) -> list:
    found = []
    for pattern in FLIP_PATTERNS:
        for m in pattern.finditer(sentence):
            s = _list_labels(m.group(1))
            if s and s not in found:
                found.append(s)
    return found


def system_hint(text: str, current: str | None):
    if re.search(r"\bX[1-4]\b|\bGroup [XY]\b", text):
        return "xy"
    if re.search(r"\bCandidate B\b|\bchecking bit S\b|\bS\s*=\s*\d", text) and not re.search(r"\bCandidate A\b", text):
        return "candB"
    if re.search(r"\bCandidate A\b|\bchecking bit R\b|\bR\s*=\s*\d", text) and not re.search(r"\bCandidate B\b", text):
        return "candA"
    return current


# ------------------------------------------------------------------------------------------------------------------------------ claim extraction
def _count(word):
    return int(word) if word.isdigit() else NUMBER_WORDS.get(word.lower())


def _group_names(text):
    return set(re.findall(r"\bGroup ([ABCXY])\b", text))


def extract_claims(sentence: str) -> dict:
    claims = {"results": [], "counts": [], "readings": [], "detect": None, "parity": [], "ambiguous": False, "total": None, "total_parity": None}
    s = sentence
    if "?" in s:
        return claims
    for m in list(re.finditer(rf"\b{VERDICT}\s+(?:for|in|on)\s+(?:Group\s+)?([ABCXY])\b", s)):
        claims["results"].append((None, m.group(2), "PASS" if m.group(1).upper().startswith("PASS") else "FAIL"))
    s = re.sub(rf"\b{VERDICT}\s+(?:for|in|on)\s+(?:Group\s+)?[ABCXY]\b", " ", s)
    # candidate-qualified groups: "Candidate A's new group" -> (candA, C); handled as a group C claim in that system
    for m in re.finditer(rf"Candidate ([AB])(?:'s)? (?:new |added )?group[^.;:]{{0,50}}?\b{NUM}\s+(?:flipped\s+)?flips?\b", s):
        claims["counts"].append((("cand" + m.group(1)), "C", _count(m.group(2))))
    for m in re.finditer(rf"\b([AB])'s new group[^.;:]{{0,50}}?\b{NUM}\s+(?:flipped\s+)?flips?\b", s):
        claims["counts"].append((("cand" + m.group(1)), "C", _count(m.group(2))))
    for m in re.finditer(rf"\b([AB])'s new group[^.;:]{{0,50}}?\b{VERDICT}\b", s):
        claims["results"].append((("cand" + m.group(1)), "C", "PASS" if m.group(2).upper().startswith("PASS") else "FAIL"))
    # "<N> flips in A", "<N> flips in A and <M> in B", "groups A, B and C each hold <N> flips"
    for m in re.finditer(rf"{NUM}\s+(?:flipped\s+)?flips?\s+(?:in|inside|within|on)\s+(?:Group\s+)?([ABCXY])\b(?:\s+and\s+{NUM}\s+(?:flips?\s+)?(?:in|inside|within|on)\s+(?:Group\s+)?([ABCXY])\b)?", s):
        claims["counts"].append((None, m.group(2), _count(m.group(1))))
        if m.group(3):
            claims["counts"].append((None, m.group(4), _count(m.group(3))))
    for m in re.finditer(rf"\bgroups? ([ABCXY](?:\s*(?:,|and)\s*[ABCXY])*)\s+each\s+(?:hold|holds|have|has|contain|contains|see|sees|get|gets)\s+{NUM}\s+(?:flipped\s+)?flips?\b", s):
        for g in re.findall(r"[ABCXY]", m.group(1)):
            claims["counts"].append((None, g, _count(m.group(2))))
    for m in re.finditer(rf"\bCandidate ([AB])'s\s+(?:holds|has|contains)\s+{NUM}(?:\s+(?:flipped\s+)?flips?)?(?:\s+and\s+{VERDICT})?", s):
        claims["counts"].append(("cand" + m.group(1), "C", _count(m.group(2))))
        if m.group(3):
            claims["results"].append(("cand" + m.group(1), "C", "PASS" if m.group(3).upper().startswith("PASS") else "FAIL"))
    # total flips of the whole case (only used when the same sentence anchors the case)
    m = (re.search(rf"\b{LIST}\s+(?:is|are|makes?|gives?|means?|involves?)\s+{NUM}\s+(?:flips|flipped positions|changes)\b", s)
         or re.search(rf"\b{NUM}[- ]flip (?:change|pattern|case|error)\b", s) or re.search(rf"\bCase [A-G][:,]\s*{NUM}\s+flips?\b", s) or re.search(rf"\b{NUM}\s+flips?\s+in\s+total\b", s) or re.search(rf"\btotal of {NUM} flips?\b", s))
    if m:
        claims["total"] = _count(m.group(1))
    m = re.search(r"\bflips?,?\s+(?:an?\s+)?(odd|even)\s+total\b", s)
    if m:
        claims["total_parity"] = m.group(1).lower()
    # tuple form: (A: 2, B: 2, C: 2)
    for m in re.finditer(r"\(?\bA:\s*(\d)\s*,\s*B:\s*(\d)(?:\s*,\s*C:\s*(\d))?\)?", s):
        for g, v in zip("ABC", m.groups()):
            if v is not None:
                claims["counts"].append((None, g, int(v)))
    # "Group G ... N flip(s)" with no other group mention in the span
    for m in re.finditer(rf"\bGroup ([ABCXY])\b([^.;]{{0,60}}?)\b{NUM}\s+(?:flipped\s+)?(?:flips?|flipped (?:positions|members|bits))\b", s):
        if "Group" not in m.group(2):
            claims["counts"].append((None, m.group(1), _count(m.group(3))))
    for m in re.finditer(rf"(?<![A-Za-z])([ABCXY])\s*:\s*{NUM}\s+flips?\b", s):
        claims["counts"].append((None, m.group(1), _count(m.group(2))))
    for m in re.finditer(rf"(?<![A-Za-z'])([ABCXY]) (?:holds|contains|has|experiences|gets|sees|includes) (?:only )?{NUM} (?:flipped )?flips?\b", s):
        claims["counts"].append((None, m.group(1), _count(m.group(2))))
    # results: "Group G ... PASS/FAIL"
    for m in re.finditer(rf"\bGroup ([ABCXY])\b([^.;]{{0,60}}?)\b{VERDICT}\b", s):
        if "Group" in m.group(2):
            continue
        if re.search(r"\b(?:not|never|n't|neither|nor|would|could|might)\b", m.group(2)):
            claims["ambiguous"] = True
            continue
        claims["results"].append((None, m.group(1), "PASS" if m.group(3).upper().startswith("PASS") else "FAIL"))
    for m in re.finditer(rf"(?<![A-Za-z'])([ABCXY])\s*:\s*(?:\d+\s+flips?\s*)?{VERDICT}\b", s):
        claims["results"].append((None, m.group(1), "PASS" if m.group(2).upper().startswith("PASS") else "FAIL"))
    for m in re.finditer(rf"(?:\bso|\band|\bwhile|\bbut|\bwhereas|[,;:])\s+([ABCXY])\s+(?:(?:also|then|still|now|will|would)\s+)?{VERDICT}\b", s, re.I):
        if m.group(1).isupper():
            claims["results"].append((None, m.group(1), "PASS" if m.group(2).upper().startswith("PASS") else "FAIL"))
    for m in re.finditer(rf"\bGroup ([ABCXY]) and Group ([ABCXY]) (?:both |each )?{VERDICT}\b", s):
        for g in (m.group(1), m.group(2)):
            claims["results"].append((None, g, "PASS" if m.group(3).upper().startswith("PASS") else "FAIL"))
    # readings: "Group G ... reads 1, 0, 1, 0" / "A reads 1000"
    for m in re.finditer(r"\bGroup ([ABCXY])\b([^.;:]{0,60}?)\b(?:reads?|reading|gives|becomes?|shows)\s*:?\s*([01](?:\s*,\s*[01]){2,4}|[01]{3,5})(?![0-9])", s):
        if "Group" in m.group(2):
            continue
        claims["readings"].append((None, m.group(1), re.sub(r"[^01]", "", m.group(3))))
    for m in re.finditer(r"(?<![A-Za-z'])([ABCXY]) reads?\s*:?\s*([01](?:\s*,\s*[01]){2,4}|[01]{3,5})(?![0-9])", s):
        claims["readings"].append((None, m.group(1), re.sub(r"[^01]", "", m.group(2))))
    # context-free parity consistency: "reads 1101 ... FAIL"
    for m in re.finditer(rf"\b(?:reads?|reading|bits|gives|becomes?)\s*:?\s*([01](?:\s*,\s*[01]){{2,4}}|[01]{{3,5}})(?![0-9])[^.;]{{0,40}}?\b{VERDICT}\b", s):
        if re.search(r"\b(?:not|would|if|could)\b", m.group(0)):
            continue
        claims["parity"].append((re.sub(r"[^01]", "", m.group(1)), "PASS" if m.group(2).upper().startswith("PASS") else "FAIL"))
    # detection conclusion for a specific case: only in a sentence that is not a general statement or a claim under test
    general = re.search(r"\b(?:whenever|exactly when|if and only if|iff|if|when|unless|any change|every change|always|never|claim|false|true|refut|justified|warranted|in general|universally|automatically|guarantee[sd]?|alone|simply|generally|depends|depend|whether|decides?|determines?|takeaway|in summary|overall|principle|rule|number of (?:bit |bits )?flips|checks only|(?:errors|changes|patterns|flips|cases|groups) (?:are|get|were|can|will|would|may))\b|['\"]", s, re.I)
    if not general and "?" not in s:
        negated = re.search(r"\b(?:neither|nor|never|cannot|can't|doesn't|does not|don't|do not|isn't|is not|aren't|are not|fails? to|failed to|unable to)\s+(?:\w+\s+)?(?:detect|catch|notice|flag)\w*\b", s, re.I)
        und = re.search(r"\b(?:undetected|not detected|goes unnoticed|slips? (?:completely )?(?:past|through)|escapes?|(?:is|are|remains?|completely|still) missed|misses)\b", s, re.I) or negated
        det = None if negated else re.search(r"(?<!un)(?<!not )\b(?:detected|caught|detects)\b", s, re.I)
        if und and not det:
            claims["detect"] = False
        elif det and not und:
            claims["detect"] = True
    if len(set(re.findall(r"\bCandidate ([AB])\b", s))) > 1 and (claims["detect"] is not None or claims["results"] or claims["counts"]):
        claims["ambiguous"] = True
    return claims


# ------------------------------------------------------------------------------------------------------------------------------ verification
def _resolve(sentence: str, ctx: Context, findings: list):
    """Update the case context from one sentence; record frame/flip contradictions.  Returns True if this sentence ANCHORS a case."""
    S = systems()
    frames = FRAME.findall(sentence)
    sets = explicit_flip_sets(sentence)
    hint = system_hint(sentence, ctx.system)
    valid_frames = {s.valid_frame for s in S.values()}
    received = [f for f in frames if f not in valid_frames]
    label = re.search(r"\bCase ([A-G])\b", sentence)
    if len(sets) > 1:
        ctx.ambiguous = True
        return False
    explicit = sets[0] if sets else None
    if explicit is None and label and label.group(1) in labelled_cases() and not received:
        explicit = labelled_cases()[label.group(1)]
        hint = hint if hint in ("base",) else "base"
    if explicit is not None and not received and ctx.flips and explicit < ctx.flips and re.search(r"\b(?:within|inside)\s+(?:Group\s+)?[ABCXY]\b", sentence):
        return False                      # "only D2 changes within Group C": a description of one group's members, not a new case
    if explicit is not None and not received:
        system = hint or ("xy" if explicit & {"X1", "X2", "X3", "X4", "T", "U"} else (ctx.system if ctx.system in ("candA", "candB") else "base"))
        if explicit <= set(S[system].order):
            ctx.system, ctx.flips, ctx.ambiguous = system, explicit, False
            return True
        ctx.ambiguous = True
        return False
    if received:
        frame = received[-1]
        if hint in S and len(S[hint].order) == len(frame):
            names = [hint]
        elif len(frame) == 6:
            names = ["xy"] if (explicit and explicit & {"X1", "X2", "X3", "X4", "T", "U"}) else ["base"]
        elif ctx.system in ("candA", "candB"):
            names = [ctx.system]
        else:
            names = ["candA", "candB"]
        matches = [(n, S[n].diff(frame)) for n in names]
        if explicit is not None:
            ok = [(n, d) for n, d in matches if d == explicit]
            if not ok:
                derived = matches[0][1]
                findings.append(Finding("CONTRADICTION", "FRAME_VS_FLIPS", sentence, f"flipping {sorted(explicit)} gives {frame}", f"{frame} is reached by flipping {sorted(derived)}"))
                ctx.system, ctx.flips, ctx.ambiguous = matches[0][0], explicit, False
                return True
            ctx.system, ctx.flips, ctx.ambiguous = ok[0][0], explicit, False
            return True
        if len(matches) == 1:
            ctx.system, ctx.flips, ctx.ambiguous = matches[0][0], matches[0][1], False
            return True
        ctx.ambiguous = True
        return False
    if hint and hint != ctx.system:
        ctx.system = hint
        if ctx.flips is not None and not (ctx.flips <= set(S[hint].order)):
            ctx.flips = None
    return False


def _expected_group(ctx, system_override, group):
    S = systems()
    sysname = system_override or ctx.system
    if sysname not in S or ctx.flips is None or group not in S[sysname].groups:
        return None
    return S[sysname].outcome(ctx.flips)["groups"][group], sysname


LEAK_RULES = [
    ("GENERAL_UNDETECTED_RULE", 8, re.compile(r"\bevery\b[^.]{0,40}\bgroup\b[^.]{0,60}\beven (?:number|count)|(?:undetected|escape[sd]?|go(?:es)? unnoticed)[^.]{0,70}(?:if and only if|exactly when|only when|iff)\b", re.I),
     "the general undetected-error condition is taught in C4.2-M04"),
    ("ADDED_GROUP_CRITERION", 10, re.compile(r"\b(?:new|added|extra|additional)\s+(?:checking\s+)?group\b[^.]{0,90}(?:exactly one|odd number|must contain|should (?:contain|include)|would (?:need|have) to)", re.I),
     "what an added group must contain is taught in C4.3-M01"),
    ("CANDIDATES", 10, re.compile(r"\bCandidate [AB]\b|\b(?:new|added) (?:checking )?group\b", re.I), "added-group candidates belong to C4.3"),
    ("CANDIDATE_B", 12, re.compile(r"\bCandidate B\b|\bchecking bit S\b|\bS\s*=\s*1\b"), "Candidate B is introduced in C4.3-M03"),
    ("XY_ARRANGEMENT", 14, re.compile(r"\bX[1-4]\b|\bGroup [XY]\b"), "the X/Y arrangement is introduced in C4.3-M05"),
]


def verify_move_delivery(move: dict, tutor_texts: list) -> dict:
    """Verify the Tutor messages delivered for one move.  ``tutor_texts`` are the learner-visible Tutor messages for the move, in order."""
    idx = _move_index(move)
    findings: list[Finding] = []
    intro = case_introductions()
    checked = 0
    ctx = Context()
    hypothetical = re.compile(r"\bP\s*=\s*1\b|\bP to 1\b|\bsets? P to 1\b|\bchoos(?:e|ing|es) P\b|\bif the sender\b|\bwrongly built\b|\bconstruction mistake\b", re.I)
    for text in tutor_texts:
        ctx = Context()                     # a case anchored in one Tutor message is never assumed in another (learner turns intervene)
        for block in blocks(text):
            anchored = False
            hyp = False
            for sentence in [clause for whole in sentences(block) for clause in re.split(r";\s+", whole) if clause.strip()]:
                for rule, first_index, pattern, why in LEAK_RULES:
                    if idx < first_index and pattern.search(sentence):
                        findings.append(Finding("LEAK", rule, sentence, "", why))
                anchored_here = _resolve(sentence, ctx, findings)
                anchored = anchored_here or anchored
                was_hyp = hyp
                hyp = hyp or bool(hypothetical.search(sentence))
                claims = extract_claims(sentence)
                here = anchored_here
                for bits, verdict in claims["parity"]:
                    checked += 1
                    expected = "PASS" if bits.count("1") % 2 == 0 else "FAIL"
                    if expected != verdict:
                        findings.append(Finding("CONTRADICTION", "READING_VS_VERDICT", sentence, f"{bits} -> {verdict}", f"{bits} has {bits.count('1')} ones -> {expected}"))
                if anchored and ctx.flips and not ctx.ambiguous and ctx.system and "?" not in sentence and OUTCOME.search(sentence):
                    later = intro.get((ctx.system, ctx.flips))
                    if later is not None and later > idx and not (hypothetical.search(sentence) or hyp):
                        findings.append(Finding("LEAK", "LATER_MOVE_CASE", sentence, f"{sorted(ctx.flips)} on {ctx.system}", f"introduced in a later move (index {later} > {idx})"))
                        continue
                group_claims = bool(claims["results"] or claims["counts"] or claims["readings"])
                total_claim = (claims["total"] is not None or claims["total_parity"] is not None) and here and ctx.flips and not ctx.ambiguous and not hyp and not GENERAL.search(sentence)
                detect_claim = claims["detect"] is not None and anchored
                if total_claim:
                    checked += 1
                    n = len(ctx.flips)
                    if claims["total"] is not None and claims["total"] != n:
                        findings.append(Finding("CONTRADICTION", "TOTAL_FLIPS", sentence, f"{claims['total']} flips", f"{sorted(ctx.flips)} is {n} flips"))
                    if claims["total_parity"] is not None and claims["total_parity"] != ("odd" if n % 2 else "even"):
                        findings.append(Finding("CONTRADICTION", "TOTAL_PARITY", sentence, f"{claims['total_parity']} total", f"{n} flips is {'odd' if n % 2 else 'even'}"))
                if not (group_claims or detect_claim):
                    continue
                if hyp:
                    continue                                     # a hypothetical construction (e.g. P=1) is not a statement about the received frame
                if idx < 5 and ctx.flips is None and not ctx.ambiguous:
                    continue            # C4.1 teaches the valid frame: with no explicit case, group claims are construction examples/contrasts (e.g. 'if P were 1'); only the
                                        # context-free reading-vs-verdict rule applies there
                if len(set(CASE_LABEL.findall(sentence))) > 1:
                    claims["ambiguous"] = True
                if claims["ambiguous"] or ctx.ambiguous or ctx.flips is None or ctx.system is None:
                    if group_claims:
                        findings.append(Finding("UNCERTAIN", "NO_UNAMBIGUOUS_CASE", sentence))
                    continue
                key = (ctx.system, ctx.flips)
                if ctx.flips and key in intro and intro[key] > idx:
                    findings.append(Finding("LEAK", "LATER_MOVE_CASE", sentence, f"{sorted(ctx.flips)} on {ctx.system}", f"introduced in a later move (index {intro[key]} > {idx})"))
                    continue
                for system_override, group, count in claims["counts"]:
                    got = _expected_group(ctx, system_override, group)
                    if got is None or count is None:
                        findings.append(Finding("UNCERTAIN", "UNKNOWN_GROUP", sentence, f"{group}"))
                        continue
                    checked += 1
                    if got[0]["flips"] != count:
                        findings.append(Finding("CONTRADICTION", "FLIP_COUNT", sentence, f"Group {group} holds {count}", f"Group {group} holds {got[0]['flips']} of {sorted(ctx.flips)}"))
                for system_override, group, verdict in claims["results"]:
                    got = _expected_group(ctx, system_override, group)
                    if got is None:
                        findings.append(Finding("UNCERTAIN", "UNKNOWN_GROUP", sentence, f"{group}"))
                        continue
                    checked += 1
                    if got[0]["result"] != verdict:
                        findings.append(Finding("CONTRADICTION", "GROUP_RESULT", sentence, f"Group {group} {verdict}", f"Group {group} {got[0]['result']} for flips {sorted(ctx.flips)}"))
                for system_override, group, bits in claims["readings"]:
                    got = _expected_group(ctx, system_override, group)
                    if got is None:
                        findings.append(Finding("UNCERTAIN", "UNKNOWN_GROUP", sentence, f"{group}"))
                        continue
                    checked += 1
                    if got[0]["reading"] != bits:
                        findings.append(Finding("CONTRADICTION", "GROUP_READING", sentence, f"Group {group} reads {bits}", f"Group {group} reads {got[0]['reading']} for flips {sorted(ctx.flips)}"))
                if detect_claim:
                    outcome = systems()[ctx.system].outcome(ctx.flips)
                    checked += 1
                    if outcome["detected"] != claims["detect"]:
                        findings.append(Finding("CONTRADICTION", "DETECTION", sentence, "detected" if claims["detect"] else "undetected", "detected" if outcome["detected"] else "undetected"))
    contradictions = [f for f in findings if f.kind == "CONTRADICTION"]
    leaks = [f for f in findings if f.kind == "LEAK"]
    uncertain = [f for f in findings if f.kind == "UNCERTAIN"]
    status = "FAIL" if (contradictions or leaks) else ("FLAG" if uncertain else "PASS")
    guidance = ""
    if status == "FAIL":
        parts = [f"{f.rule} - in the sentence \"{f.sentence[:150]}\" you wrote '{f.claimed}', but {f.expected}" for f in contradictions[:2]]
        parts += [f"{f.rule} - the sentence \"{f.sentence[:150]}\" states a result that belongs to a LATER move ({f.expected}); remove every check result, count, PASS/FAIL or detected/undetected conclusion for a changed frame that this move's script does not give" for f in leaks[:2]]
        guidance = ("Delivery verification failed. Rewrite the message so that it (1) keeps everything this move requires, (2) removes or corrects exactly these points, and "
                    "(3) uses only the verified facts for this move: " + " | ".join(parts) + ".")
    return {"status": status, "claims_checked": checked, "contradictions": [f.as_dict() for f in contradictions], "leaks": [f.as_dict() for f in leaks],
            "uncertain": [f.as_dict() for f in uncertain[:6]], "guidance": guidance}
