"""Authoritative fixed C2 source for the isolated pilot only."""
from __future__ import annotations
import hashlib
import json
from functools import lru_cache
from pathlib import Path

class ControlledC2Error(ValueError):
    """Pilot definition does not match the persisted scientific context."""

@lru_cache(maxsize=1)
def contract():
    data = json.loads(Path(__file__).with_name("controlled_c2_isolated_contracts.json").read_text(encoding="utf-8"))
    if data.get("contract_id") != 'EKAGRAAI_C2_PHASE1_CONTENT_BASELINE_DRAFT_V1':
        raise ControlledC2Error("unexpected controlled C2 contract version")
    return data

def contract_hash():
    return hashlib.sha256(json.dumps(contract(), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def new_c2_state():
    """Same controlled-executor ledger, pinned to the isolated scientific source."""
    from solo_harness.runtime.controlled_c2_prompt_context import execution_overlay_hash
    return {"section": "C2", "contract_id": contract()["contract_id"],
            "contract_sha256": contract_hash(), "execution_overlay_sha256": execution_overlay_hash(),
            "move_index": 0, "status": "TEACHING", "approval_version": 0}


def c2_instance(subsection_id, pedagogy_id):
    """Same verified instruction-only instance shape as the existing unified executor."""
    fixed = contract()["fixed_cases"][subsection_id]
    return {"instruction_only": True, "verified": True,
            "subsection_id": subsection_id, "pedagogy_id": pedagogy_id,
            "public": {"fixed_cases": fixed}, "private_oracle": {},
            "case_fingerprints": [], "instance_id": "INSTRUCTION_ONLY:UNIFIED:" +
            hashlib.sha256(json.dumps([subsection_id, pedagogy_id, fixed],
                                      sort_keys=True, ensure_ascii=False).encode()).hexdigest()}


def visual_descriptor(move, instructional_instance, stage="complete"):
    """Passive, phase-specific cases; no LLM-generated data or markup."""
    from solo_harness.runtime.controlled_c2_prompt_context import execution_overlay
    requested = move["visual"]
    if not requested:
        return None
    if stage not in ("prompt", "complete"):
        raise ControlledC2Error("invalid visual reveal stage")
    subsection = move["id"].split("-")[0]
    if instructional_instance.get("public", {}).get("fixed_cases") != contract()["fixed_cases"][subsection]:
        raise ControlledC2Error("C2 instance differs from approved scientific source")
    cases = execution_overlay()["visual_cases"][move["id"]][stage]
    return {"component": requested["component"], "mode": requested["mode"], "stage": stage,
            "subsection_id": subsection, **cases}
