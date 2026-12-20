"""Canonical contracts and move ledgers for the four teaching sections."""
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


def implementation(section):
    from . import controlled_c1_isolated_pilot, controlled_c2_isolated_pilot
    from . import controlled_c3_pilot_prompts, controlled_c4_isolated_pilot
    modules = {"C1": controlled_c1_isolated_pilot, "C2": controlled_c2_isolated_pilot,
               "C3": controlled_c3_pilot_prompts, "C4": controlled_c4_isolated_pilot}
    if section not in modules:
        raise ValueError(f"unknown teaching section: {section}")
    return modules[section]


def validate_audit(progress, audit):
    section = section_of(progress)
    versions = {key: value for key, value in audit.items() if key.endswith("_isolated_pilot_version")}
    if versions != {f"{section.lower()}_isolated_pilot_version": implementation(section).PILOT_VERSION}:
        raise ValueError("missing or incompatible teaching version")
    check_c3_overlay_pin(progress)
    # C1-C4 share one rule: the audit carries exactly the overlay hash pinned in the section state. A C3 session
    # created before pinning has no pin and no audit stamp (None == None) and is accepted unchanged.
    if audit.get(f"{section.lower()}_execution_overlay_sha256") != state(progress).get("execution_overlay_sha256"):
        raise ValueError("stale execution overlay")


def check_c3_overlay_pin(progress):
    """Fail closed when a C3 pin is present but incomplete, malformed or differs from the loaded overlay.

    A C3 state with neither pin key is a historical (pre-pinning) session and is accepted. Any other shape is judged
    against the overlay identity and canonical SHA-256 of the overlay currently loaded.
    """
    if section_of(progress) != "C3":
        return
    record = state(progress)
    if not isinstance(record, dict) or not ({"execution_overlay_id", "execution_overlay_sha256"} & set(record)):
        return
    from solo_harness.runtime.controlled_c3_pilot_prompts import OVERLAY_ID, overlay_hash
    if ("execution_overlay_id" not in record or "execution_overlay_sha256" not in record
            or record["execution_overlay_id"] != OVERLAY_ID
            or not isinstance(record["execution_overlay_sha256"], str)
            or record["execution_overlay_sha256"] != overlay_hash()):
        raise ValueError("persisted C3 overlay pin differs from the current overlay")


@lru_cache(maxsize=4)
def contract(section):
    if section == "C1":
        return controlled_c1.contract()
    if section == "C2":
        from solo_harness.studies.controlled_c2 import contract as c2_contract
        return c2_contract()
    if section == "C4":
        from solo_harness.studies.controlled_c4 import contract as c4_contract
        return c4_contract()
    if section != "C3":
        raise ValueError(f"unsupported controlled section: {section}")
    path = Path(__file__).parent.parent / "studies" / f"controlled_{section.lower()}_contracts.json"
    result = json.loads(path.read_text(encoding="utf-8"))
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


def contract_hash(progress=None):
    if progress is None or section_of(progress) == "C1":
        return controlled_c1.contract_hash()
    payload = json.dumps(contract(section_of(progress)), sort_keys=True,
                         ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def is_controlled(progress):
    if progress is None or not isinstance(progress.instructional_state, dict):
        return False
    if section_of(progress) == "C1":
        return controlled_c1.is_controlled_c1(progress)
    record = state(progress)
    return isinstance(record, dict) and record.get("section") == section_of(progress)


def progress_contract(progress):
    section = section_of(progress)
    if section in ("C2", "C4"):
        expected = initial_state(progress.subsection_id)["controlled_executor"]
        if any(state(progress).get(key) != expected[key]
               for key in ("contract_id", "contract_sha256", "execution_overlay_sha256")):
            raise ValueError(f"persisted {section} contract or overlay differs from current source")
    check_c3_overlay_pin(progress)
    return contract(section)


def initial_state(subsection_id):
    section = subsection_id.split(".", 1)[0]
    if section == "C1":
        return {"controlled_c11": controlled_c1.new_c1_state()}
    if section == "C2":
        from solo_harness.studies.controlled_c2 import new_c2_state
        return {"controlled_executor": new_c2_state()}
    if section == "C4":
        from solo_harness.studies.controlled_c4 import new_c4_state
        return {"controlled_executor": new_c4_state()}
    data = contract(section)
    identity = hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False,
                                         separators=(",", ":")).encode()).hexdigest()
    created = {"section": section, "contract_id": data["contract_id"],
               "contract_sha256": identity, "move_index": 0,
               "status": "TEACHING", "approval_version": 0}
    if section == "C3":
        # New sessions pin the reviewed overlay. The shared audit code stamps and checks the same key as C1/C2/C4.
        from solo_harness.runtime.controlled_c3_pilot_prompts import OVERLAY_ID, overlay_hash
        created.update({"execution_overlay_id": OVERLAY_ID, "execution_overlay_sha256": overlay_hash()})
    return {"controlled_executor": created}


def moves(progress):
    return progress_contract(progress)["subsections"][progress.subsection_id]["moves_by_pedagogy"][progress.pedagogy_id]


def active_move(compiled, progress):
    if section_of(progress) == "C1":
        return controlled_c1.active_move(compiled, progress)
    if not is_controlled(progress):
        raise ValueError("this subsection has no controlled-execution ledger")
    current = state(progress)
    if (current.get("contract_id") != progress_contract(progress)["contract_id"]
            or current.get("contract_sha256") != contract_hash(progress)):
        raise ValueError("persisted controlled contract differs from current section contract")
    authored = moves(progress)
    if [m["id"] for m in authored] != list(progress.required_move_ids):
        raise ValueError("controlled move order differs from persisted ledger")
    index = current.get("move_index")
    if type(index) is not int or not 0 <= index < len(authored):
        raise ValueError("invalid controlled move index")
    # Preserve verified contract instructions but do not leak scripted delivery.
    move = {k: v for k, v in authored[index].items() if k != "exact_delivery"}
    return move, index


def instance(subsection_id, pedagogy_id):
    if subsection_id.startswith("C1."):
        return controlled_c1.c1_instance(subsection_id, pedagogy_id)
    if subsection_id.startswith("C2."):
        from solo_harness.studies.controlled_c2 import c2_instance
        return c2_instance(subsection_id, pedagogy_id)
    if subsection_id.startswith("C4."):
        from solo_harness.studies.controlled_c4 import c4_instance
        return c4_instance(subsection_id, pedagogy_id)
    section = subsection_id.split(".", 1)[0]
    fixed = contract(section)["fixed_cases"][subsection_id]
    return {"instruction_only": True, "verified": True,
            "subsection_id": subsection_id, "pedagogy_id": pedagogy_id,
            "public": {"fixed_cases": fixed}, "private_oracle": {},
            "case_fingerprints": [], "instance_id": "INSTRUCTION_ONLY:UNIFIED:" +
                hashlib.sha256(json.dumps([subsection_id, pedagogy_id, fixed],
                                          sort_keys=True, ensure_ascii=False).encode()).hexdigest()}


def visual_descriptor(move, instructional_instance, stage="complete"):
    section = move["id"].split(".")[0]
    if section != "C3":
        return implementation(section).visual_descriptor(move, instructional_instance, stage)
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
