"""Additive research-export section for runtime Tutor claim validation (Phase 4.6).

Pure read-only transformation of rows the exporter already loads.  Properties (all tested):
  * ABSENT when a session has no validated Tutor call -> the data of every historical export is byte-identical (data_sha256 unchanged);
  * one row per Tutor call, never per learner turn; every row says ``counts_as_learner_outcome: false`` — validation holds and corrections are
    technical events of the system, never learner mistakes, failed assessments or SOLO evidence;
  * carries the session-pinned configuration identity, the move, the mode, outcome, evidence digests and the claim categories/verdicts;
  * carries NO prompt text, NO provider request ids, NO headers/credentials and NO response text — only SHA-256 digests of responses (the texts are
    already available, where the owner chooses to export them, in the existing ``messages`` / ``llm_calls`` sections).
"""
from __future__ import annotations

from typing import Any

SECTION_SCHEMA = "ekagra.tutor_claim_validation_export.v1"

DISPOSITIONS = ("DELIVERED_WITHOUT_CORRECTION", "DELIVERED_AFTER_CORRECTION", "TECHNICAL_HOLD", "OBSERVE_ONLY", "NOT_VALIDATED")
HOLD_OUTCOMES = {"REJECTED_AFTER_CORRECTION", "REJECTED_READY_FLAG_CHANGED"}


def _iso(value) -> str | None:
    return value.isoformat() if value is not None else None


def disposition_of(mode: str | None, outcome: str | None, call_status: str | None, delivered: bool) -> str:
    if outcome is None:
        return "NOT_VALIDATED"
    if mode == "observe":
        return "OBSERVE_ONLY"
    if outcome in HOLD_OUTCOMES or (outcome == "VALIDATOR_ERROR" and not delivered) or call_status == "TECHNICAL_HOLD":
        return "TECHNICAL_HOLD"
    if outcome == "DELIVERED_CORRECTED":
        return "DELIVERED_AFTER_CORRECTION"
    return "DELIVERED_WITHOUT_CORRECTION"


def _attempts(record: dict) -> list[dict]:
    out = []
    for item in record.get("attempts") or []:
        out.append({"attempt_index": item.get("attempt"), "role": "ORIGINAL" if item.get("attempt") == 0 else f"CORRECTION_{item.get('attempt')}",
                    "response_sha256": item.get("response_sha256"), "decision": item.get("decision"), "stage": item.get("stage"),
                    "evidence_sha256": item.get("evidence_sha256"), "verdict_summary": item.get("summary"),
                    "claims": [{"category": c.get("category"), "attribute": c.get("attribute"), "verdict": c.get("verdict"),
                                "critical": c.get("critical"), "blocking": c.get("id") in (item.get("blocking_claim_ids") or [])}
                               for c in item.get("claims") or []]})
    return out


def build_section(session, attempts, llm_calls, messages) -> dict[str, Any] | None:
    """Return the section, or None when no Tutor call of the session went through claim validation."""
    pin = ((getattr(session, "runtime_config_snapshot", None) or {}).get("research_selection") or {})
    identity = {"pinned": bool(pin), "configuration_id": pin.get("configuration_id"),
                "teaching_version": (pin.get("teaching") or {}).get("version"), "contract_id": (pin.get("teaching") or {}).get("contract_id"),
                "contract_sha256": (pin.get("teaching") or {}).get("contract_sha256"),
                "assessment_bank_version": (pin.get("assessment") or {}).get("bank_version"),
                "assessment_bank_sha256": (pin.get("assessment") or {}).get("bank_sha256"), "pin_sha256": pin.get("pin_sha256")}
    by_call = {m.llm_call_id: m for m in messages if getattr(m, "llm_call_id", None)}
    rows = []
    for call in llm_calls:
        payload = call.request_payload or {}
        audit = payload.get("audit") or {}
        cfg = audit.get("c2_claim_validation")
        if call.purpose != "TUTOR" or not cfg:
            continue
        record = payload.get("claim_validation") or {}
        message = by_call.get(call.id)
        delivered = message is not None
        outcome = record.get("outcome")
        mode = record.get("mode") or cfg.get("mode")
        rows.append({
            "session_id": str(call.session_id), "attempt_id": str(call.attempt_id) if call.attempt_id else None, "llm_call_id": str(call.id),
            "message_id": str(message.id) if message else None, "move_id": audit.get("pilot_move_id"),
            "response_mode": audit.get("pilot_response_mode"), "contract_id_used": cfg.get("contract_id"),
            "pilot_contract_sha256": audit.get("pilot_contract_sha256"),
            "validation_mode": mode, "validator_version": record.get("validator_version") or cfg.get("validator"),
            "outcome": outcome, "final_disposition": disposition_of(mode, outcome, call.status, delivered),
            "technical_hold": call.status == "TECHNICAL_HOLD" and call.error_class == "CLAIM_VALIDATION_FAILED",
            "final_response_delivered": delivered, "delivered_attempt_index": record.get("delivered_attempt"),
            "correction_attempts": record.get("corrections", 0), "call_status": call.status, "error_class": call.error_class,
            "started_at": _iso(call.started_at), "completed_at": _iso(call.completed_at),
            "validation_ms": record.get("validation_ms"), "attempts": _attempts(record),
            "counts_as_learner_outcome": False,
        })
    if not rows:
        return None
    rows.sort(key=lambda r: (r["started_at"] or "", r["llm_call_id"]))
    return {"schema": SECTION_SCHEMA, "configuration": identity, "calls": rows,
            "notes": ["Rows describe the SYSTEM's handling of Tutor text. They are never learner outcomes.",
                      "Response texts are not repeated here; compare response_sha256 with the digests in messages/llm_calls.",
                      "A section absent from an export means no Tutor call of that session was claim-validated."]}
