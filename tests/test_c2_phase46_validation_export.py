"""Phase 4.6 / Objective C: runtime claim-validation evidence in the research export — additive, self-versioned, and never a learner outcome."""
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

import tests.test_unified_c1_c4_sqlite_runtime as rt
from tests.test_c2_phase45_runtime_gating import BAD, _fake
import solo_harness.research_export as export
from solo_harness.db.models import AssessmentResponse, Judgment, LLMCall, Session, SubsectionProgress
from solo_harness.runtime import tutor_validation_export as tve


@pytest.fixture
def db():
    d = rt._db()
    yield d
    rt._close_db(d)


def export_of(db, monkeypatch):
    sid = db.scalar(select(Session.id))
    engine = db.get_bind()
    monkeypatch.setattr(export, "make_engine", lambda url: engine)
    return export.build_session_export("sqlite://", sid)


def test_corrected_turn_is_exported_with_original_and_correction_and_no_text(db, monkeypatch):
    monkeypatch.setattr(rt, "_ScriptedLLM", _fake("once"))
    rt._run_complete_study(db, "P1")
    doc = export_of(db, monkeypatch)
    section = doc["data"]["tutor_claim_validation"]
    assert section["schema"] == tve.SECTION_SCHEMA
    corrected = [r for r in section["calls"] if r["final_disposition"] == "DELIVERED_AFTER_CORRECTION"]
    assert corrected and all(r["counts_as_learner_outcome"] is False and r["technical_hold"] is False for r in section["calls"])
    row = corrected[0]
    assert [a["role"] for a in row["attempts"]] == ["ORIGINAL", "CORRECTION_1"] and row["correction_attempts"] == 1 and row["final_response_delivered"]
    assert any(c["verdict"] == "CONTRADICTED" and c["blocking"] for c in row["attempts"][0]["claims"])
    assert row["attempts"][0]["response_sha256"] != row["attempts"][1]["response_sha256"]
    dumped = json.dumps(section)
    assert BAD not in dumped and "request_body" not in dumped and "provider_request_id" not in dumped and "api_key" not in dumped.lower()
    clean = [r for r in section["calls"] if r["final_disposition"] == "DELIVERED_WITHOUT_CORRECTION"]
    assert clean and clean[0]["attempts"][0]["role"] == "ORIGINAL"


def test_technical_hold_is_exported_as_system_event_and_creates_no_learner_outcome(db, monkeypatch):
    monkeypatch.setattr(rt, "_ScriptedLLM", _fake("persistent"))
    with pytest.raises(AssertionError):
        rt._run_complete_study(db, "P1")
    doc = export_of(db, monkeypatch)
    holds = [r for r in doc["data"]["tutor_claim_validation"]["calls"] if r["final_disposition"] == "TECHNICAL_HOLD"]
    assert len(holds) == 1
    hold = holds[0]
    assert hold["technical_hold"] is True and hold["final_response_delivered"] is False and hold["message_id"] is None
    assert hold["counts_as_learner_outcome"] is False and hold["correction_attempts"] == 2 and hold["error_class"] == "CLAIM_VALIDATION_FAILED"
    # A hold must never look like a learner failure. The hold happens at the first C2 move, so the only learner outcomes that may exist are the
    # completed C1 section's, all recorded BEFORE the hold; nothing was judged, scored or submitted after it, and no section outcome mentions C2.
    held_call = db.scalar(select(LLMCall).where(LLMCall.error_class == "CLAIM_VALIDATION_FAILED"))
    assert all(r.submitted_at <= held_call.started_at for r in db.scalars(select(AssessmentResponse)).all())
    assert all(j.created_at <= held_call.started_at for j in db.scalars(select(Judgment)).all())
    assert not any("C2" in str(k) or "C2" in str(v) for k, v in doc["data"]["derived_transition_scientific_outcomes"].items())
    assert db.get(Session, held_call.session_id).phase not in ("PAAS_PENDING", "SECTION_COMPLETE", "TERMINAL")
    progress = db.scalars(select(SubsectionProgress).where(SubsectionProgress.status == "ACTIVE")).all()
    assert all((p.move_evidence or {}) == {} or hold["move_id"] not in (p.move_evidence or {}) for p in progress)


def test_observe_mode_is_distinguishable_from_enforced_delivery(db, monkeypatch):
    monkeypatch.setenv("EKAGRA_TUTOR_CLAIM_VALIDATION", "observe")
    monkeypatch.setattr(rt, "_ScriptedLLM", _fake("persistent"))
    rt._run_complete_study(db, "P1")
    rows = export_of(db, monkeypatch)["data"]["tutor_claim_validation"]["calls"]
    assert {r["final_disposition"] for r in rows} == {"OBSERVE_ONLY"} and {r["validation_mode"] for r in rows} == {"observe"}
    flagged = [r for r in rows if r["outcome"] == "OBSERVED_NOT_BLOCKED"]
    assert flagged and all(r["final_response_delivered"] and r["correction_attempts"] == 0 for r in flagged)


def test_sessions_without_validation_export_exactly_as_before(db, monkeypatch):
    monkeypatch.setenv("EKAGRA_TUTOR_CLAIM_VALIDATION", "off")
    monkeypatch.setattr(rt, "_ScriptedLLM", _fake("clean"))
    rt._run_complete_study(db, "P1")
    doc = export_of(db, monkeypatch)
    assert "tutor_claim_validation" not in doc["data"] and doc["export_schema_version"] == "1.5"


def test_configuration_identity_comes_from_the_session_pin_and_is_null_when_unpinned():
    pin = {"configuration_id": "D", "teaching": {"version": "V4", "contract_id": "EKAGRAAI_CONTROLLED_C2_V4", "contract_sha256": "a" * 64},
           "assessment": {"bank_version": "C2_BANK_V2", "bank_sha256": "b" * 64}, "pin_sha256": "c" * 64}
    call = SimpleNamespace(purpose="TUTOR", id="1", session_id="s", attempt_id="a", status="SUCCEEDED", error_class=None, started_at=None, completed_at=None,
                           request_payload={"audit": {"pilot_move_id": "C2.1-P1-M01", "c2_claim_validation": {"mode": "enforce", "contract_id": "X"}},
                                            "claim_validation": {"mode": "enforce", "outcome": "DELIVERED_ORIGINAL", "attempts": [], "corrections": 0}})
    pinned = tve.build_section(SimpleNamespace(runtime_config_snapshot={"research_selection": pin}), [], [call], [])
    assert pinned["configuration"] == {"pinned": True, "configuration_id": "D", "teaching_version": "V4", "contract_id": "EKAGRAAI_CONTROLLED_C2_V4",
                                       "contract_sha256": "a" * 64, "assessment_bank_version": "C2_BANK_V2", "assessment_bank_sha256": "b" * 64, "pin_sha256": "c" * 64}
    assert tve.build_section(SimpleNamespace(runtime_config_snapshot={}), [], [call], [])["configuration"]["pinned"] is False
    assert tve.build_section(SimpleNamespace(runtime_config_snapshot={}), [], [], []) is None


@pytest.mark.parametrize("mode,outcome,status,delivered,expected", [
    ("enforce", "DELIVERED_ORIGINAL", "SUCCEEDED", True, "DELIVERED_WITHOUT_CORRECTION"),
    ("enforce", "DELIVERED_CORRECTED", "SUCCEEDED", True, "DELIVERED_AFTER_CORRECTION"),
    ("enforce", "REJECTED_AFTER_CORRECTION", "TECHNICAL_HOLD", False, "TECHNICAL_HOLD"),
    ("enforce", "VALIDATOR_ERROR", "TECHNICAL_HOLD", False, "TECHNICAL_HOLD"),
    ("observe", "OBSERVED_NOT_BLOCKED", "SUCCEEDED", True, "OBSERVE_ONLY"),
    ("enforce", None, "SUCCEEDED", True, "NOT_VALIDATED"),
])
def test_disposition_table(mode, outcome, status, delivered, expected):
    assert tve.disposition_of(mode, outcome, status, delivered) == expected and expected in tve.DISPOSITIONS


def test_a_validation_hold_is_recoverable_only_by_authorised_staff_and_then_delivers(db, monkeypatch):
    import asyncio
    from solo_harness.db.models import Message
    from solo_harness.runtime.ai import AIExecutionRuntime
    from solo_harness.runtime.engine import SessionRuntime
    from solo_harness.studies.scientific_v051 import load_scientific_v051
    from solo_harness.studies.v051_native_compiler import compile_v051
    bad_cls, clean_cls = _fake("persistent"), _fake("clean")           # both built BEFORE patching: _fake subclasses whatever rt._ScriptedLLM currently is
    monkeypatch.setattr(rt, "_ScriptedLLM", bad_cls)
    with pytest.raises(AssertionError):
        rt._run_complete_study(db, "P1")
    held = db.scalar(select(LLMCall).where(LLMCall.error_class == "CLAIM_VALIDATION_FAILED"))
    compiled = compile_v051(load_scientific_v051(rt.SCIENTIFIC))
    ai = AIExecutionRuntime(SessionRuntime(SimpleNamespace(load=lambda *_: compiled)), clean_cls(), rt._settings())
    with pytest.raises(ValueError):
        ai.reserve_manual_retry(db, held.session_id)                         # a learner-facing/automatic retry must NOT bypass the hold
    call = ai.reserve_manual_retry(db, held.session_id, authorized_requeue=True)
    call_id = call.id if hasattr(call, "id") else call
    asyncio.run(ai.execute(db, call_id))
    retried = db.get(LLMCall, call_id)
    assert retried.status == "SUCCEEDED" and db.scalar(select(Message).where(Message.llm_call_id == retried.id)) is not None
    assert db.get(LLMCall, held.id).status == "TECHNICAL_HOLD"                # the original hold stays on record
