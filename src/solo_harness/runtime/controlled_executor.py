"""# CHANGED: One C1-compatible move ledger for the complete C1--C4 study.

The original C1 state key and source validators remain untouched.  The later
sections use an equivalent state machine, backed by their reviewed contracts.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from solo_harness.studies import controlled_c1

SECTIONS = ("C1", "C2", "C3", "C4")
MOVE_COUNTS = {"C1": 52, "C2": 60, "C3": 30, "C4": 45}


def section_of(progress):
    return progress.subsection_id.split(".", 1)[0]


def state_key(progress):
    return "controlled_c11" if section_of(progress) == "C1" else "controlled_executor"


def state(progress):
    return (progress.instructional_state or {}).get(state_key(progress), {})


def write_state(progress, value):
    progress.instructional_state = {**(progress.instructional_state or {}), state_key(progress): value}


# Side-by-side, versioned contracts.  A session binds to ONE version when its section is reached and keeps it (see ``bound_contract_id``);
# the superseded file is never edited.  Sections without an entry have a single contract file (the original naming).
CONTRACT_FILES = {
    "C2": {"EKAGRAAI_CONTROLLED_C2_V2": "controlled_c2_contracts.json",          # original, preserved byte-for-byte
           "EKAGRAAI_CONTROLLED_C2_V3": "controlled_c2_contracts_v3.json"},      # independent C2.3 example, answer isolation, full questions
}
ACTIVE_CONTRACT_ID = {"C2": "EKAGRAAI_CONTROLLED_C2_V3"}                         # used for sessions that reach the section from now on
LEGACY_CONTRACT_ID = {"C2": "EKAGRAAI_CONTROLLED_C2_V2"}                         # what every session persisted before versioning is bound to


def contract(section, contract_id=None):
    """The reviewed contract for ``section``.  ``contract_id=None`` means the version ACTIVE for new sessions; a session's own version
    is obtained with ``bound_contract_id`` and passed explicitly, so a persisted session never silently switches version."""
    if section == "C1":
        return controlled_c1.contract()
    if section not in SECTIONS:
        raise ValueError(f"unsupported controlled section: {section}")
    return _load_contract(section, contract_id or ACTIVE_CONTRACT_ID.get(section))


@lru_cache(maxsize=8)
def _load_contract(section, contract_id):
    files = CONTRACT_FILES.get(section)
    if files is None:
        name = f"controlled_{section.lower()}_contracts.json"
    elif contract_id in files:
        name = files[contract_id]
    else:
        raise ValueError(f"unknown {section} contract version: {contract_id}")
    path = Path(__file__).parent.parent / "studies" / name
    result = json.loads(path.read_text(encoding="utf-8"))
    if files is not None and result.get("contract_id") != contract_id:
        raise ValueError(f"{name} does not carry the contract id {contract_id}")
    subsections = result["subsections"]
    actual = [m for cell in subsections.values() for track in cell["moves_by_pedagogy"].values() for m in track]
    if len(actual) != MOVE_COUNTS[section] or len({m["id"] for m in actual}) != len(actual):
        raise ValueError(f"invalid controlled {section} move catalog")
    for subsection_id, cell in subsections.items():
        refs = set(cell["content_reference_legend"])
        for pedagogy in ("P1", "P2", "P3"):
            moves = cell["moves_by_pedagogy"].get(pedagogy, [])
            if len(moves) != 5:
                raise ValueError(f"{subsection_id}-{pedagogy}: expected five moves")
            for index, move in enumerate(moves, 1):
                if (move["id"] != f"{subsection_id}-{pedagogy}-M{index:02d}"
                        or not set(move["required_content_refs"]).issubset(refs)):
                    raise ValueError(f"invalid {section} contract identity/coverage")
    return result


def contract_sha256(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def bound_contract_id(progress):
    """The contract version a session's section is bound to, or ``None`` if nothing is recorded (then: the active version)."""
    record = ((getattr(progress, "instructional_state", None) or {}).get("controlled_executor") or {})
    return record.get("contract_id") if isinstance(record, dict) else None


def contract_hash(progress=None):
    if progress is None or section_of(progress) == "C1":
        return controlled_c1.contract_hash()
    return contract_sha256(contract(section_of(progress), bound_contract_id(progress)))


def is_controlled(progress):
    if progress is None or not isinstance(progress.instructional_state, dict):
        return False
    if section_of(progress) == "C1":
        return controlled_c1.is_controlled_c1(progress)
    record = state(progress)
    return isinstance(record, dict) and record.get("section") == section_of(progress)


def initial_state(subsection_id, full_c1=False, unified=False):
    section = subsection_id.split(".", 1)[0]
    if section == "C1":
        return {"controlled_c11": controlled_c1.new_c1_state() if full_c1 else controlled_c1.new_c11_state()}
    if not unified or section not in ("C2", "C3", "C4"):
        return {}
    data = contract(section)                                    # a section reached from now on binds to the ACTIVE version
    identity = contract_sha256(data)
    return {"controlled_executor": {"section": section, "contract_id": data["contract_id"],
                                    "contract_sha256": identity, "move_index": 0,
                                    "status": "TEACHING", "approval_version": 0}}


def pin_to_session_version(db, progress) -> bool:
    """One contract version per session and subsection.

    ``initial_state`` runs inside the (protected) engine without session context, so a progress row created for a LATER attempt would bind
    to the version that is active NOW.  Before such a row is first used, this adopts the version its session's earlier rows are bound to.
    Only a pristine row (move 0, TEACHING, no instance computed) is ever rebound; anything in progress is left alone.  Returns True if the
    row was rebound.  If earlier rows disagree with each other, nothing is changed."""
    from sqlalchemy import select
    from solo_harness.db.models import SubsectionProgress
    current = progress.instructional_state or {}
    record = current.get("controlled_executor")
    if (not isinstance(record, dict) or record.get("move_index") != 0 or record.get("status") != "TEACHING"
            or current.get("verified_instructional_instance") is not None):
        return False
    earlier = db.scalars(select(SubsectionProgress).where(
        SubsectionProgress.session_id == progress.session_id, SubsectionProgress.subsection_id == progress.subsection_id,
        SubsectionProgress.id != progress.id)).all()
    ids = {((row.instructional_state or {}).get("controlled_executor") or {}).get("contract_id") for row in earlier} - {None}
    if len(ids) != 1:
        return False
    pinned = next(iter(ids))
    if pinned == record.get("contract_id"):
        return False
    data = contract(section_of(progress), pinned)                  # raises if the pinned version is not available
    progress.instructional_state = {**current, "controlled_executor": {**record, "contract_id": pinned, "contract_sha256": contract_sha256(data)}}
    return True


def moves(progress):
    return contract(section_of(progress), bound_contract_id(progress))["subsections"][progress.subsection_id]["moves_by_pedagogy"][progress.pedagogy_id]


def active_move(compiled, progress):
    if section_of(progress) == "C1":
        return controlled_c1.active_move(compiled, progress)
    if not is_controlled(progress):
        raise ValueError("this subsection has no controlled-execution ledger")
    current = state(progress)
    # The session is checked against the contract it is BOUND to (not the one now active), so superseding a contract version never
    # strands or silently re-targets a session that is already in progress.
    try:
        bound = contract(section_of(progress), current.get("contract_id"))
    except ValueError as exc:
        raise ValueError("persisted controlled contract is not available") from exc
    if current.get("contract_id") != bound["contract_id"] or current.get("contract_sha256") != contract_sha256(bound):
        raise ValueError("persisted controlled contract differs from current section contract")
    authored = bound["subsections"][progress.subsection_id]["moves_by_pedagogy"][progress.pedagogy_id]
    if [m["id"] for m in authored] != list(progress.required_move_ids):
        raise ValueError("controlled move order differs from persisted ledger")
    index = current.get("move_index")
    if type(index) is not int or not 0 <= index < len(authored):
        raise ValueError("invalid controlled move index")
    # Preserve verified contract instructions but do not leak scripted delivery.
    move = {k: v for k, v in authored[index].items() if k != "exact_delivery"}
    if section_of(progress) == "C2":
        move["contract_id"] = bound["contract_id"]          # prompts and visuals resolve the SAME version as this move
    return move, index


def instance(subsection_id, pedagogy_id, contract_id=None):
    if subsection_id.startswith("C1."):
        return controlled_c1.c1_instance(subsection_id, pedagogy_id)
    section = subsection_id.split(".", 1)[0]
    fixed = contract(section, contract_id)["fixed_cases"][subsection_id]
    return {"instruction_only": True, "verified": True,
            "subsection_id": subsection_id, "pedagogy_id": pedagogy_id,
            "public": {"fixed_cases": fixed}, "private_oracle": {},
            "case_fingerprints": [], "instance_id": "INSTRUCTION_ONLY:UNIFIED:" +
                hashlib.sha256(json.dumps([subsection_id, pedagogy_id, fixed],
                                          sort_keys=True, ensure_ascii=False).encode()).hexdigest()}


def has_visual(move):
    """Does this move show a passive visual?  C2 moves always do (Phase 2 grid component); other sections follow their contract."""
    if move["id"].startswith("C2."):
        from solo_harness.runtime import controlled_c2_visuals
        return controlled_c2_visuals.has_visual(move["id"])
    return bool(move.get("visual"))


def visual_descriptor(move, instructional_instance, stage="complete"):
    if move["id"].startswith("C1."):
        return controlled_c1.visual_descriptor(move, instructional_instance, stage)
    if move["id"].startswith("C2."):
        # Phase 2: a data-driven 2-D grid model, computed from the parity arithmetic and checked against the contract.  It is a
        # separate model from the Tutor/Judge facts (_selected_facts), so no live prompt changes; fixed_cases is deliberately
        # empty so no answer-bearing fact is persisted with a prompt-stage visual.
        if stage not in ("prompt", "complete"):
            raise ValueError("invalid controlled visual stage")
        from solo_harness.runtime import controlled_c2_visuals as c2v
        subsection = move["id"].split("-")[0]
        contract_id = move.get("contract_id")
        authored = move.get("visual") or {}
        return {"component": authored.get("component") or c2v.COMPONENT[subsection],
                "mode": authored.get("mode") or "c2_phase2_" + move["id"].split("-", 1)[1].lower(),
                "stage": stage, "subsection_id": subsection, "fixed_cases": {},
                "c2_grid": c2v.build(move["id"], stage, contract_id)}
    if not move.get("visual"):
        return None
    if stage not in ("prompt", "complete"):
        raise ValueError("invalid controlled visual stage")
    # The template uses only server-verified data. P2 prompt-stage hides results.
    # CHANGED: even passive visuals receive ONLY facts scoped to this move.
    from solo_harness.runtime.controlled_unified_prompts import _selected_facts
    return {"component": move["visual"]["component"], "mode": move["visual"]["mode"],
            "stage": stage, "subsection_id": move["id"].split("-")[0],
            "fixed_cases": _selected_facts(move)}


def unambiguous_reply_feedback(move, learner_text, instructional_instance):
    if move["id"].startswith("C1."):
        return controlled_c1.unambiguous_reply_feedback(move, learner_text, instructional_instance)
    return None
