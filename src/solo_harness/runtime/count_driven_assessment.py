"""Count-driven C1/C2 assessments (6 MCQ + 2 subjective) on the existing runtime.

Scope: C1 and C2 only, and only when ``Settings.count_driven_bank_dir`` is configured
(default: off, so existing behaviour - including C3/C4 - is unchanged). The candidate
banks are read from that directory and are never copied, modified or approved here.

Pieces
------
* ``validate_candidate_bank`` - read-only report of every invalid question (set, id, reason).
* ``freeze_candidate_set``    - one learner's frozen ``v051.fixed.2`` package (options shuffled once).
* ``parse_submission``        - strict, count-driven validation of the posted form.
* ``grade_mcqs`` / ``item_states`` / ``record_evaluation`` - MCQ scoring, per-question Judge
  results (0/1/2 or null = review hold, never zero) and persistence in the existing
  ``phase2_evaluations`` JSON columns.

Completion, score, review status and pass/fail are separate: ``passed`` is always NULL and no
section progression happens, because no pass policy has been approved.
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from sqlalchemy import select

from solo_harness.runtime.assessment_snapshot import (
    FIXED_2, SnapshotValidationError, _leaks, normalize_snapshot, thaw,
)

SECTION_STRUCTURE = {
    "C1": {"mcq": 6, "subjective": 2, "solo_from": "Prestructural", "solo_to": "Unistructural"},
    "C2": {"mcq": 6, "subjective": 2, "solo_from": "Unistructural", "solo_to": "Multistructural"},
}
# Sections that only become count-driven when explicitly opted in (COUNT_DRIVEN_OPTIN_SECTIONS), so adding one can never
# change a C1/C2-only deployment. C3 is the 4 MCQ + 1 subjective contract-driven REVIEW CANDIDATE (not human-approved).
OPT_IN_STRUCTURE = {
    "C3": {"mcq": 4, "subjective": 1, "solo_from": "Multistructural", "solo_to": "Relational",
           "assessment_mode": "fixed_c3_contract_driven"},
    # C4 V2.0: 3 MCQ + 1 four-part subjective, contract-driven REVIEW CANDIDATE. Only C4 may show a public
    # ``arrangement`` (System 1 on the MCQs, System 2 on SUB1); the snapshot adapter already supports the field.
    "C4": {"mcq": 3, "subjective": 1, "solo_from": "Relational", "solo_to": "Extended Abstract",
           "assessment_mode": "fixed_c4_contract_driven", "public_optional": ("arrangement",)},
}
# Explicit, per-section bank file naming (never a wildcard across naming classes). C3 V1.6 is a REVIEW candidate file.
BANK_FILE_PATTERN = {"C1": "EKAGRAAI_C1_ASSESSMENT_BANK_A_B_C_*CONTENT_CANDIDATE*.json",
                     "C2": "EKAGRAAI_C2_ASSESSMENT_BANK_A_B_C_*CONTENT_CANDIDATE*.json",
                     "C3": "EKAGRAAI_C3_ASSESSMENT_BANK_A_B_C_*REVIEW_CANDIDATE*.json",
                     "C4": "EKAGRAAI_C4_ASSESSMENT_BANK_A_B_C_*REVIEW_CANDIDATE*.json"}
SETS = ("A", "B", "C")
COUNT_DRIVEN_SCHEMA = FIXED_2


def optin_sections(settings) -> tuple[str, ...]:
    """Opted-in sections from ``COUNT_DRIVEN_OPTIN_SECTIONS`` (comma separated). Unknown names fail closed."""
    raw = getattr(settings, "count_driven_optin_sections", None)
    names = [x.strip().upper() for x in str(raw or "").replace(";", ",").split(",") if x.strip()]
    unknown = [n for n in names if n not in OPT_IN_STRUCTURE]
    if unknown:
        raise CountDrivenConfigurationError(f"COUNT_DRIVEN_OPTIN_SECTIONS names unsupported section(s): {', '.join(unknown)}")
    return tuple(dict.fromkeys(names))


def section_spec(section: str) -> dict | None:
    return SECTION_STRUCTURE.get(section) or OPT_IN_STRUCTURE.get(section)
RESPONSE_SCHEMA = "v051.count_driven.1"
EVALUATION_VERSION = "v051.count_driven.1"
MAX_SUBJECTIVE_CHARS = 12000
_SOLO_ABBREVIATION = {"P": "Prestructural", "U": "Unistructural", "M": "Multistructural",
                      "R": "Relational", "E": "Extended Abstract", "EA": "Extended Abstract"}   # R_to_EA is canonical
_OPTION_IDS = ["A", "B", "C", "D"]
_PUBLIC_MCQ_KEYS = {"id", "stem", "options"}
_PUBLIC_SUBJECTIVE_KEYS = {"id", "prompt", "blocks"}      # "blocks" is accepted in the bank but not delivered
_PUBLIC_SET_KEYS = {"mcqs", "subjectives", "notation"}
_PRIVATE_SET_KEYS = {"mcqs", "subjectives_resolved"}


class CandidateBankError(ValueError):
    def __init__(self, issues):
        self.issues = list(issues)
        super().__init__("; ".join(str(i) for i in self.issues[:5]) + (" ..." if len(self.issues) > 5 else ""))


@dataclass(frozen=True)
class BankIssue:
    set_id: str | None
    question_id: str | None
    reason: str

    def __str__(self):
        return f"[{self.set_id or '-'}/{self.question_id or '-'}] {self.reason}"


class CountDrivenConfigurationError(RuntimeError):
    """Count-driven C1/C2 delivery is required but the candidate banks are not configured or not usable."""


def enabled_for(settings, section: str) -> bool:
    configured = bool(getattr(settings, "count_driven_bank_dir", None))
    opted_in = optin_sections(settings)
    if section in opted_in:
        if not configured:
            raise CountDrivenConfigurationError(f"{section} is opted in but COUNT_DRIVEN_BANK_DIR is not configured")
        return True                                    # an explicit opt-in never falls back to the legacy 3+1 bank
    if (not configured and section in SECTION_STRUCTURE
            and getattr(settings, "require_count_driven_assessment", False)):
        # Never fall back to the old 3+1 banks when 6+2 delivery has been declared mandatory.
        raise CountDrivenConfigurationError(
            f"REQUIRE_COUNT_DRIVEN_ASSESSMENT is set but COUNT_DRIVEN_BANK_DIR is not configured ({section})")
    return configured and section in SECTION_STRUCTURE


def verify_deployment(settings) -> dict[str, str]:
    """Fail-fast startup check. No-op unless ``require_count_driven_assessment`` is true.

    When required, the bank directory must exist and hold exactly one valid candidate bank per
    count-driven section (all of sets A, B and C validated). If ``count_driven_manifest`` is set, each bank must also match its listed sha256. Returns ``{section: sha256}`` so the
    deployed bank versions can be logged; raises otherwise. Read-only: nothing is copied or approved.
    """
    required = bool(getattr(settings, "require_count_driven_assessment", False))
    opted_in = optin_sections(settings)
    if not required and not opted_in:
        return {}
    directory = getattr(settings, "count_driven_bank_dir", None)
    if not directory:
        raise CountDrivenConfigurationError("COUNT_DRIVEN_BANK_DIR is not configured but count-driven delivery is required or a section is opted in")
    if not Path(directory).is_dir():
        raise CountDrivenConfigurationError(f"COUNT_DRIVEN_BANK_DIR is not a directory: {directory}")
    sections = (tuple(SECTION_STRUCTURE) if required else ()) + opted_in
    manifest = parse_manifest(settings.count_driven_manifest, sections) if getattr(settings, "count_driven_manifest", None) else None
    hashes: dict[str, str] = {}
    for section in sections:
        bank, sha = load_candidate_bank(directory, section)   # exactly one file per section, else CandidateBankError
        validate_or_raise(bank, section)                      # every set/question structurally valid
        if manifest is not None:
            name = bank_path(directory, section).name
            if name not in manifest:
                raise CountDrivenConfigurationError(f"{section} bank file {name} is not listed in the bank manifest")
            if manifest[name] != sha:
                raise CountDrivenConfigurationError(
                    f"{section} bank {name} does not match the manifest (expected sha256 {manifest[name]}, found {sha}); "
                    "install the matching package with scripts/assessment_banks.py")
        hashes[section] = sha
    return hashes


def parse_manifest(path, sections=None) -> dict[str, str]:
    """``{file name: sha256}`` from a sha256sum-style manifest; ``#`` lines and blanks ignored. Raises if unusable."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise CountDrivenConfigurationError(f"COUNT_DRIVEN_MANIFEST cannot be read: {path} ({exc.strerror})") from exc
    entries: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"([0-9a-f]{64}) [ *](\S+)", line)
        if not match or match.group(2) in entries:
            raise CountDrivenConfigurationError(f"COUNT_DRIVEN_MANIFEST has an invalid or duplicate entry: {line[:80]}")
        entries[match.group(2)] = match.group(1)
    for section in (tuple(SECTION_STRUCTURE) if sections is None else sections):
        if not any(fnmatch.fnmatchcase(n, BANK_FILE_PATTERN[section]) for n in entries):
            raise CountDrivenConfigurationError(f"COUNT_DRIVEN_MANIFEST lists no {section} bank")
    return entries


# --------------------------------------------------------------------------- bank loading
def bank_path(directory, section: str) -> Path:
    found = sorted(Path(directory).glob(BANK_FILE_PATTERN[section]))
    if len(found) != 1:
        raise CandidateBankError([BankIssue(None, None, f"expected exactly one {section} candidate bank file, found {len(found)}")])
    return found[0]


def load_candidate_bank(directory, section: str) -> tuple[dict, str]:
    """Return (bank, sha256 of the file bytes). Read-only."""
    raw = bank_path(directory, section).read_bytes()
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


# --------------------------------------------------------------------------- bank validation
def _text(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


def validate_candidate_bank(bank: Any, section: str) -> list[BankIssue]:
    """Every problem found, with exact set and question IDs. Never repairs anything."""
    issues: list[BankIssue] = []

    def add(set_id, qid, reason):
        issues.append(BankIssue(set_id, qid, reason))

    spec = section_spec(section)
    if spec is None:
        return [BankIssue(None, None, f"{section} is not a count-driven section")]
    if not isinstance(bank, Mapping):
        return [BankIssue(None, None, "bank is not an object")]
    if bank.get("transition_id") != section:
        add(None, None, f"transition_id is {bank.get('transition_id')!r}, expected {section}")
    if (bank.get("solo_from"), bank.get("solo_to")) != (spec["solo_from"], spec["solo_to"]):
        add(None, None, f"SOLO progression is {bank.get('solo_from')}->{bank.get('solo_to')}, "
                        f"expected {spec['solo_from']}->{spec['solo_to']}")
    status = str(bank.get("status", "")).upper()
    if "PENDING" not in status and "NOT" not in status:
        add(None, None, "bank status does not state that human approval is pending")
    if "approved_by" in bank or bank.get("approved") is True:
        add(None, None, "bank claims approval; this runtime never treats candidate banks as approved")
    per_set = (bank.get("blueprint") or {}).get("questions_per_set") or {}
    if (per_set.get("mcq"), per_set.get("subjective")) != (spec["mcq"], spec["subjective"]):
        add(None, None, f"blueprint declares {per_set.get('mcq')}+{per_set.get('subjective')} questions, "
                        f"expected {spec['mcq']}+{spec['subjective']}")
    expected_ids = [f"MCQ{i}" for i in range(1, spec["mcq"] + 1)] + [f"SUB{i}" for i in range(1, spec["subjective"] + 1)]
    slots = [s.get("slot") for s in (bank.get("blueprint") or {}).get("slots", [])]
    if slots != expected_ids:
        add(None, None, f"blueprint slots are {slots}, expected {expected_ids}")
    possible = ((bank.get("scoring") or {}).get("subjective") or {}).get("possible_points_per_item")
    if possible != [0, 1, 2, None]:
        add(None, None, "scoring.subjective.possible_points_per_item must be [0, 1, 2, null] (null = review hold)")
    sets = bank.get("sets")
    if not isinstance(sets, Mapping) or sorted(sets) != list(SETS):
        add(None, None, "sets must be exactly A, B and C")
        return issues
    for set_id in SETS:
        _validate_set(sets[set_id], set_id, section, spec, expected_ids, add)
    if spec.get("assessment_mode") == "fixed_c4_contract_driven":
        from solo_harness.runtime import c4_bank as _c4bank          # oracle-backed C4 checks (C4 only)
        for set_id, qid, reason in _c4bank.validate_bank_level(bank):
            add(set_id, qid, reason)
    return issues


def _validate_set(data, set_id, section, spec, expected_ids, add):
    if not isinstance(data, Mapping) or not isinstance(data.get("public"), Mapping) or not isinstance(data.get("private"), Mapping):
        add(set_id, None, "set must contain public and private objects")
        return
    public, private = data["public"], data["private"]
    for key in sorted(set(public) - _PUBLIC_SET_KEYS):
        add(set_id, None, f"unexpected public set field {key!r}")
    for key in sorted(set(private) - _PRIVATE_SET_KEYS):
        add(set_id, None, f"unexpected private set field {key!r}")
    if "notation" in public and not _text(public["notation"]):
        add(set_id, None, "notation must be non-empty text when present")
    leak = _leaks({k: v for k, v in public.items() if k != "notation"}, "public")
    if leak:
        add(set_id, None, f"private field name in public data at {leak}")
    pub_mcq, prv_mcq = public.get("mcqs"), private.get("mcqs")
    pub_sub, prv_sub = public.get("subjectives"), private.get("subjectives_resolved")
    if not all(isinstance(x, list) for x in (pub_mcq, prv_mcq, pub_sub, prv_sub)):
        add(set_id, None, "mcqs and subjectives must be lists on both public and private sides")
        return
    if (len(pub_mcq), len(prv_mcq)) != (spec["mcq"], spec["mcq"]):
        add(set_id, None, f"MCQ count public={len(pub_mcq)} private={len(prv_mcq)}, expected {spec['mcq']}")
    if (len(pub_sub), len(prv_sub)) != (spec["subjective"], spec["subjective"]):
        add(set_id, None, f"subjective count public={len(pub_sub)} private={len(prv_sub)}, expected {spec['subjective']}")
    ids = [q.get("id") if isinstance(q, Mapping) else None for q in (*pub_mcq, *pub_sub)]
    if len(set(ids)) != len(ids):
        add(set_id, None, "duplicate question IDs in public data")
    if ids != expected_ids:
        add(set_id, None, f"public question order is {ids}, expected {expected_ids}")
    if [q.get("id") if isinstance(q, Mapping) else None for q in (*prv_mcq, *prv_sub)] != ids:
        add(set_id, None, "private question IDs/order do not match public")
    for pub, prv in zip(pub_mcq, prv_mcq):
        if not isinstance(pub, Mapping) or not isinstance(prv, Mapping):
            add(set_id, None, "MCQ entry is not an object"); continue
        qid = pub.get("id")
        for key in sorted(set(pub) - _PUBLIC_MCQ_KEYS - set(spec.get("public_optional", ()))):
            add(set_id, qid, f"undeclared public MCQ field {key!r}")
        if not _text(pub.get("stem")):
            add(set_id, qid, "empty stem")
        options = pub.get("options")
        if not (isinstance(options, list) and [o.get("id") if isinstance(o, Mapping) else None for o in options] == _OPTION_IDS):
            add(set_id, qid, "options must be exactly A, B, C, D in order"); continue
        if any(not isinstance(o, Mapping) or set(o) != {"id", "text"} or not _text(o["text"]) for o in options):
            add(set_id, qid, "each option must be {id, text} with non-empty text"); continue
        texts = [o["text"].strip() for o in options]
        if len(set(texts)) != len(texts):
            add(set_id, qid, "duplicate option text")
        key = prv.get("correct_option_id")
        if key not in _OPTION_IDS:
            add(set_id, qid, "missing or invalid correct_option_id")
        elif _text(prv.get("correct_answer")) and options[_OPTION_IDS.index(key)]["text"].strip() != prv["correct_answer"].strip():
            add(set_id, qid, "correct_answer text does not match the option named by correct_option_id")
        elif not _text(prv.get("correct_answer")):
            add(set_id, qid, "missing correct_answer")
        if not (isinstance(prv.get("subsection_refs"), list) and prv["subsection_refs"]):
            add(set_id, qid, "missing subsection_refs")
        if not _text(prv.get("role")):
            add(set_id, qid, "missing role")
    for pub, prv in zip(pub_sub, prv_sub):
        if not isinstance(pub, Mapping) or not isinstance(prv, Mapping):
            add(set_id, None, "subjective entry is not an object"); continue
        qid = pub.get("id")
        for key in sorted(set(pub) - _PUBLIC_SUBJECTIVE_KEYS - set(spec.get("public_optional", ()))):
            add(set_id, qid, f"undeclared public subjective field {key!r}")
        if not _text(pub.get("prompt")):
            add(set_id, qid, "empty prompt")
        contract, case = prv.get("contract"), prv.get("case")
        if not isinstance(contract, Mapping) or not isinstance(case, Mapping) or not case:
            add(set_id, qid, "missing contract or case"); continue
        if contract.get("type") != "SUBJECTIVE":
            add(set_id, qid, "contract type is not SUBJECTIVE")
        if contract.get("transition_id") != section:
            add(set_id, qid, f"contract transition_id is {contract.get('transition_id')!r}")
        anchor = contract.get("score_anchor")
        if not (isinstance(anchor, Mapping) and set(anchor) == {"0", "1", "2"} and all(_text(v) for v in anchor.values())):
            add(set_id, qid, "score_anchor must have exactly non-empty levels 0, 1 and 2")
        target = contract.get("solo_target")
        parts = target.split("_to_") if isinstance(target, str) else []
        if len(parts) != 2 or (_SOLO_ABBREVIATION.get(parts[0]), _SOLO_ABBREVIATION.get(parts[1])) != (spec["solo_from"], spec["solo_to"]):
            add(set_id, qid, f"solo_target {target!r} does not match {spec['solo_from']}->{spec['solo_to']}")
        if spec.get("assessment_mode"):
            from solo_harness.runtime import c3_contract_judge as _c3
            if contract.get("assessment_mode") != spec["assessment_mode"]:
                add(set_id, qid, f"assessment_mode must be {spec['assessment_mode']}")
            elif spec["assessment_mode"] == _c3.MODE:
                for problem in _c3.check_item(contract, case):
                    add(set_id, qid, problem)
            else:
                from solo_harness.runtime import c4_contract_judge as _c4
                if spec["assessment_mode"] == _c4.MODE:
                    for problem in _c4.check_item(contract, case):
                        add(set_id, qid, problem)
    if spec.get("assessment_mode") == "fixed_c4_contract_driven":
        from solo_harness.runtime import c4_bank as _c4bank          # systems, keys and constructions recomputed (C4 only)
        for qid, reason in _c4bank.validate_set(set_id, data):
            add(set_id, qid, reason)


def validate_or_raise(bank, section: str) -> None:
    issues = validate_candidate_bank(bank, section)
    if issues:
        raise CandidateBankError(issues)


# --------------------------------------------------------------------------- freezing
def freeze_candidate_set(bank: Mapping, bank_sha256: str, section: str, set_id: str, rng=None) -> dict:
    """Frozen ``v051.fixed.2`` package for one learner: {public, private, metadata, fingerprint, status}.

    Options are shuffled once here; the key is remapped to the displayed letter. The bank's
    ``option_feedback`` (keyed by the authored letters) and public ``blocks`` are not carried:
    the subjective ``prompt`` (the bank's flattened text) is what the learner sees.
    """
    validate_or_raise(bank, section)
    if set_id not in SETS:
        raise CandidateBankError([BankIssue(set_id, None, "unknown set")])
    rng = rng or secrets.SystemRandom()
    spec = section_spec(section)
    data = bank["sets"][set_id]
    solo = {"transition_id": section, "solo_from": spec["solo_from"], "solo_to": spec["solo_to"]}
    pub_q, prv_q = [], []
    order = 0
    for pub, prv in zip(data["public"]["mcqs"], data["private"]["mcqs"]):
        order += 1
        perm = list(range(4)); rng.shuffle(perm)
        options = [{"id": chr(65 + i), "text": pub["options"][old]["text"]} for i, old in enumerate(perm)]
        old_key = _OPTION_IDS.index(prv["correct_option_id"])
        pub_q.append({"id": pub["id"], "order": order, "type": "MCQ", "stem": pub["stem"], "options": options})
        if "arrangement" in pub:
            pub_q[-1]["arrangement"] = thaw(pub["arrangement"])
        prv_q.append({"id": pub["id"], "order": order, "type": "MCQ", "correct_option_id": chr(65 + perm.index(old_key)),
                      "correct_answer": prv["correct_answer"], "role": prv["role"],
                      "subsection_refs": list(prv["subsection_refs"]),
                      "oracle": thaw(prv["oracle"]) if prv.get("oracle") is not None else None,
                      "solo": {**solo, "role": prv["role"]}})
    for pub, prv in zip(data["public"]["subjectives"], data["private"]["subjectives_resolved"]):
        order += 1
        pub_q.append({"id": pub["id"], "order": order, "type": "SUBJECTIVE", "prompt": pub["prompt"]})
        if "arrangement" in pub:
            pub_q[-1]["arrangement"] = thaw(pub["arrangement"])
        prv_q.append({"id": pub["id"], "order": order, "type": "SUBJECTIVE",
                      "resolved": {"contract": thaw(prv["contract"]), "case": thaw(prv["case"])},
                      "solo": {**solo, "solo_target": prv["contract"]["solo_target"]}})
    public = {"questions": pub_q}
    if "notation" in data["public"]:
        public["notation"] = data["public"]["notation"]
    private = {"questions": prv_q}
    metadata = {"bank_version": bank.get("bank_version"), "bank_schema_version": bank.get("schema_version"),
                "bank_status": bank.get("status"), "bank_approved": False, "fixed_set_id": set_id,
                "fixed_bank_source_hash": bank_sha256, "generation_method": "count_driven_candidate_fixed",
                "structure": {"mcq": spec["mcq"], "subjective": spec["subjective"]}, "solo": solo,
                "mcq_points_per_correct": 1, "v051": True}
    normalize_snapshot(public, private, FIXED_2, metadata)      # self-check against the adapter
    canonical = json.dumps({"public": public, "private": private, "metadata": metadata}, sort_keys=True,
                           separators=(",", ":"), ensure_ascii=False)
    return {"public": public, "private": private, "metadata": metadata, "status": "FROZEN",
            "fingerprint": hashlib.sha256(canonical.encode("utf-8")).hexdigest()}


def snapshot_of(item):
    """Normalized snapshot of a frozen count-driven AssessmentInstance (fails closed)."""
    if item is None or item.frozen_schema_version != COUNT_DRIVEN_SCHEMA:
        raise ValueError("assessment is not a count-driven snapshot")
    return normalize_snapshot(item.frozen_public_snapshot, item.frozen_private_snapshot, item.frozen_schema_version,
                              item.frozen_metadata_snapshot)


def is_count_driven(item) -> bool:
    return bool(item is not None and item.frozen_schema_version == COUNT_DRIVEN_SCHEMA)


def learner_view(item) -> dict | None:
    """Participant-safe projection; None if the snapshot cannot be validated."""
    try:
        return snapshot_of(item).public_projection()
    except (SnapshotValidationError, ValueError):
        return None


# --------------------------------------------------------------------------- submission
_FIELD = re.compile(r"^(mcq|sub)[a-z0-9_]*_(answer|response)$")
_IGNORED_FIELDS = {"idempotency_key", "response_text"}


def parse_submission(form, snapshot) -> tuple[dict[str, str], dict[str, str]]:
    """Validate a posted form against the frozen snapshot. Returns (mcq_answers, subjective_responses).

    Rejects: missing, duplicated, unknown or non-text fields; options that do not belong to the
    question; blank or over-long subjective answers. Nothing is inferred or defaulted.
    """
    expected: dict[str, Any] = {}
    for q in snapshot.mcqs:
        expected[f"{q.id.lower()}_answer"] = q
    for q in snapshot.subjectives:
        expected[f"{q.id.lower()}_response"] = q
    for name in sorted(set(form.keys())):
        if name not in expected and name not in _IGNORED_FIELDS and _FIELD.match(name):
            raise ValueError(f"unknown question field {name}")
    mcq_answers: dict[str, str] = {}
    subjective: dict[str, str] = {}
    for name, q in expected.items():
        values = form.getlist(name)
        if len(values) == 0:
            raise ValueError(f"missing answer for {q.id}")
        if len(values) > 1:
            raise ValueError(f"duplicate answer for {q.id}")
        value = values[0]
        if not isinstance(value, str):
            raise ValueError(f"answer for {q.id} must be text")
        if q.type == "MCQ":
            if value not in q.option_ids:
                raise ValueError(f"answer for {q.id} is not one of its options")
            mcq_answers[q.id] = value
        else:
            text = value.strip()
            if not text:
                raise ValueError(f"empty response for {q.id}")
            if len(text) > MAX_SUBJECTIVE_CHARS:
                raise ValueError(f"response for {q.id} is too long")
            subjective[q.id] = text
    return mcq_answers, subjective


def submit_count_driven_response(db, runtime, session_id, mcq_answers: dict, subjective_responses: dict,
                                 client_action_id: uuid.UUID):
    """Persist the learner's answers (same state transition as ``submit_f1_response``)."""
    from solo_harness.db.models import AssessmentInstance, AssessmentResponse, Attempt, Session
    session = db.scalar(select(Session).where(Session.id == session_id).with_for_update())
    attempt = db.get(Attempt, session.current_attempt_id)
    item = db.scalar(select(AssessmentInstance).where(AssessmentInstance.attempt_id == attempt.id).with_for_update())
    if session.phase != "ASSESSMENT_ACTIVE" or item.status != "ACTIVE":
        raise ValueError("assessment is not active")
    snapshot = snapshot_of(item)
    if set(mcq_answers) != {q.id for q in snapshot.mcqs} or set(subjective_responses) != {q.id for q in snapshot.subjectives}:
        raise ValueError("answers do not match the frozen questions")
    for q in snapshot.mcqs:
        if mcq_answers[q.id] not in q.option_ids:
            raise ValueError("answer is not an option for its question")
    if any(not isinstance(t, str) or not t.strip() or len(t) > MAX_SUBJECTIVE_CHARS for t in subjective_responses.values()):
        raise ValueError("invalid subjective response")
    if db.scalar(select(AssessmentResponse.id).where(AssessmentResponse.assessment_instance_id == item.id)):
        raise ValueError("assessment already submitted")
    ordered = {q.id: subjective_responses[q.id] for q in snapshot.subjectives}
    response = AssessmentResponse(
        assessment_instance_id=item.id, response_format="plain", client_action_id=client_action_id,
        response_text=json.dumps(ordered, sort_keys=True, ensure_ascii=False),
        structured_response={"schema_version": RESPONSE_SCHEMA,
                             "mcq_answers": {q.id: mcq_answers[q.id] for q in snapshot.mcqs},
                             "subjective_responses": ordered},
        response_schema_version=RESPONSE_SCHEMA)
    db.add(response)
    item.status = "AWAITING_EVALUATION"; item.submitted_at = datetime.now(timezone.utc)
    attempt.status = "AWAITING_EVALUATION"; session.phase = "ASSESSMENT_AWAITING_EVALUATION"
    runtime._event(db, session, "ASSESSMENT_SUBMITTED", {"assessment_id": str(item.id), "count_driven": True}, attempt.id)
    return response


# --------------------------------------------------------------------------- scoring and results
def grade_mcqs(snapshot, mcq_answers: Mapping[str, str]) -> dict:
    items = []
    for q in snapshot.mcqs:
        selected = mcq_answers.get(q.id)
        items.append({"id": q.id, "order": q.order, "selected_option_id": selected, "correct": selected == q.answer_key})
    return {"schema_version": EVALUATION_VERSION, "items": items,
            "points": sum(1 for i in items if i["correct"]), "possible": len(items)}


def _judge_calls(db, assessment_id):
    from solo_harness.db.models import LLMCall
    calls = db.scalars(select(LLMCall).where(LLMCall.assessment_instance_id == assessment_id, LLMCall.purpose == "JUDGE")
                       .order_by(LLMCall.started_at.asc(), LLMCall.retry_number.asc())).all()
    latest: dict[str, Any] = {}
    counts: dict[str, int] = {}
    for call in calls:
        item_id = ((call.request_payload or {}).get("audit") or {}).get("subjective_item_id")
        if item_id:
            latest[item_id] = call           # ascending by start, so the last one wins
            counts[item_id] = counts.get(item_id, 0) + 1
    return latest, counts


def item_states(db, item) -> list[dict]:
    """Per-subjective-question state from the latest independent Judge call for each question.

    PENDING | SCORED (points 0/1/2) | REVIEW_HOLD (null, never zero) | FAILED | TECHNICAL_HOLD
    """
    snapshot = snapshot_of(item)
    latest, counts = _judge_calls(db, item.id)
    states = []
    for q in snapshot.subjectives:
        call = latest.get(q.id)
        state = {"id": q.id, "order": q.order, "status": "PENDING", "points": None, "reason": None,
                 "judge_call_id": str(call.id) if call else None, "judge_attempts": counts.get(q.id, 0), "call": call}
        if call is not None:
            parsed = call.parsed_response or {}
            if call.status == "TECHNICAL_HOLD":
                state["status"] = "TECHNICAL_HOLD"
            elif call.status in ("FAILED", "INVALID_OUTPUT") or (call.status == "RECEIVED" and call.error_class == "APPLICATION_FAILURE"):
                state["status"] = "FAILED"
            elif call.status == "SUCCEEDED":
                points = parsed.get("subjective_points")
                state["reason"] = parsed.get("reason")
                from solo_harness.runtime import c3_contract_judge as _c3
                detail = _c3.findings_view(parsed)          # element-level decisions only (no evidence text); None for C1/C2
                if detail is None:
                    from solo_harness.runtime import c4_contract_judge as _c4
                    detail = _c4.findings_view(parsed)      # C4: backend element/hold codes only; None for C1-C3
                if detail is not None:
                    state["contract_detail"] = detail
                if call.error_class == "REVIEW_HOLD" or points is None:
                    state["status"] = "REVIEW_HOLD"
                elif points in (0, 1, 2) and not isinstance(points, bool):
                    state["status"], state["points"] = "SCORED", points
                else:
                    state["status"] = "FAILED"
        states.append(state)
    return states


def summarize(states: list[dict]) -> dict:
    """Completion, review status and score are reported separately; pass/fail is not computed."""
    held = [s["id"] for s in states if s["status"] in ("REVIEW_HOLD", "FAILED", "TECHNICAL_HOLD")]
    pending = [s["id"] for s in states if s["status"] == "PENDING"]
    complete = all(s["status"] == "SCORED" for s in states)
    return {"complete": complete, "review_status": "HELD" if held else ("PENDING" if pending else "NONE"),
            "held": held, "pending": pending,
            "subjective_score": sum(s["points"] for s in states) if complete else None,
            "pass_fail": "NOT_DETERMINED"}


def record_evaluation(db, runtime, session_id, assessment_id=None):
    """Upsert the per-response evaluation row from current MCQ and per-question Judge results.

    Safe to call after every Judge result: a held or pending question never erases scored ones,
    ``subjective_score`` stays NULL until every question has a numeric score, ``passed`` stays
    NULL (no approved pass policy), and no attempt/session progression happens.

    ``assessment_id`` (optional) must name the session's active assessment, so a late Judge result can never be
    recorded against another attempt. A FINALIZED row is returned unchanged.
    """
    from solo_harness.db.models import AssessmentInstance, AssessmentResponse, Attempt, Session, V04Evaluation
    session = db.scalar(select(Session).where(Session.id == session_id).with_for_update())
    attempt = db.get(Attempt, session.current_attempt_id)
    item = db.scalar(select(AssessmentInstance).where(AssessmentInstance.attempt_id == attempt.id).with_for_update())
    if item is None or (assessment_id is not None and item.id != assessment_id):
        raise ValueError("Judge result does not belong to the active assessment")
    if item.status != "AWAITING_EVALUATION":
        raise ValueError("assessment is not awaiting evaluation")
    response = db.scalar(select(AssessmentResponse).where(AssessmentResponse.assessment_instance_id == item.id).with_for_update())
    if response is None:
        raise ValueError("no submitted response")
    snapshot = snapshot_of(item)
    states = item_states(db, item)
    summary = summarize(states)
    mcq = grade_mcqs(snapshot, (response.structured_response or {}).get("mcq_answers", {}))
    findings = {"schema_version": EVALUATION_VERSION,
                "items": [{k: v for k, v in s.items() if k != "call"} for s in states],
                "complete": summary["complete"], "review_status": summary["review_status"],
                "held": summary["held"], "pending": summary["pending"], "pass_fail": summary["pass_fail"]}
    status = "FINALIZED" if summary["complete"] else ("REVIEW_HOLD" if summary["held"] and not summary["pending"] else "PENDING_ITEMS")
    now = datetime.now(timezone.utc)
    row = db.scalar(select(V04Evaluation).where(V04Evaluation.assessment_response_id == response.id).with_for_update())
    if row is None:
        row = V04Evaluation(assessment_response_id=response.id, status=status, evaluation_version=EVALUATION_VERSION)
        db.add(row)
    elif row.status == "FINALIZED":
        db.commit()      # the caller only flushed its Judge call; keep that record without touching the final result
        return row
    row.status = status; row.mcq_results = mcq; row.mcq_score = mcq["points"]
    row.subjective_score = summary["subjective_score"]; row.judge_findings = findings
    row.passed = None
    row.finalized_at = now if status == "FINALIZED" else None
    if status == "FINALIZED":
        runtime._event(db, session, "ASSESSMENT_EVALUATED", {"count_driven": True, "mcq_score": mcq["points"],
                       "subjective_score": summary["subjective_score"], "passed": None,
                       "pass_fail": "NOT_DETERMINED", "formal_state_advanced": False}, attempt.id)
    db.commit()
    return row


def learner_status(states: list[dict]) -> dict:
    """What the learner may see: question numbers and review status only - never scores, keys or reasons."""
    s = summarize(states)
    return {"state": "COMPLETE" if s["complete"] else ("REVIEW" if s["held"] else "EVALUATING"),
            "held_numbers": [x["order"] for x in states if x["id"] in s["held"]]}
