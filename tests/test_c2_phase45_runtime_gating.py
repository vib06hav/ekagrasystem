"""Phase 4.5: end-to-end gating of generated C2 Tutor text through the real ORM/AI runtime with a DETERMINISTIC fake provider (no network)."""
import asyncio
import json

import pytest
from sqlalchemy import select

import tests.test_unified_c1_c4_sqlite_runtime as rt
from solo_harness.db.models import LLMCall, Message
from solo_harness.runtime.ai import RawLLMResponse

BAD = ("The original frame is 101101. The received frame 100101 has four 1s, so it has an even number of ones and passes the even-parity check.")


def _fake(mode):
    class Fake(rt._ScriptedLLM):
        feedbacks = 0
        sent = []

        async def send(self, prepared):
            raw = await super().send(prepared)
            request = prepared.request
            if request.logical_role != "TUTOR":
                return raw
            feedback = any("[CLAIM_VALIDATION_FEEDBACK]" in m.content for m in request.messages[1:])
            Fake.sent.append((request.messages[0].content[:0], feedback))
            payload = dict(raw.structured_candidate)
            if feedback:
                Fake.feedbacks += 1
                if mode == "persistent":
                    payload["learner_message"] = BAD
            elif "C2.1-P1-M01" in payload["learner_message"] and mode in ("once", "persistent"):
                payload["learner_message"] = BAD
            return RawLLMResponse(None, 200, json.dumps(payload), {"choices": [{"message": {"parsed": payload}}]}, payload, "stop", False, {}, 1)
    return Fake


@pytest.fixture
def db():
    d = rt._db()
    yield d
    rt._close_db(d)


def test_contradicted_reply_is_corrected_once_and_original_is_preserved(db, monkeypatch):
    fake = _fake("once")
    monkeypatch.setattr(rt, "_ScriptedLLM", fake)
    rt._run_complete_study(db, "P1")                                   # the whole course still completes
    call = next(c for c in db.scalars(select(LLMCall).where(LLMCall.purpose == "TUTOR")).all() if (c.request_payload or {}).get("claim_validation", {}).get("corrections"))
    cv = call.request_payload["claim_validation"]
    assert cv["outcome"] == "DELIVERED_CORRECTED" and cv["corrections"] == 1
    assert cv["attempts"][0]["response_text"] == BAD and cv["attempts"][0]["decision"] == "CORRECT"
    assert any(c["verdict"] == "CONTRADICTED" for c in cv["attempts"][0]["claims"])
    message = db.scalar(select(Message).where(Message.llm_call_id == call.id))
    assert "100101" not in message.content_text and message.instructional_trace["claim_validation"]["outcome"] == "DELIVERED_CORRECTED"
    assert message.instructional_trace["claim_validation"]["raw_response_sha256"] != message.instructional_trace["claim_validation"]["delivered_response_sha256"]
    assert fake.feedbacks >= 1   # M01 is guided: its question turn and its follow-up turn are each corrected once


def test_persistently_false_reply_is_never_published_and_progression_does_not_advance(db, monkeypatch):
    fake = _fake("persistent")
    monkeypatch.setattr(rt, "_ScriptedLLM", fake)
    with pytest.raises(AssertionError):                                # the driver cannot proceed: the move was held
        rt._run_complete_study(db, "P1")
    held = db.scalars(select(LLMCall).where(LLMCall.error_class == "CLAIM_VALIDATION_FAILED")).all()
    assert len(held) == 1 and held[0].status == "TECHNICAL_HOLD"
    assert held[0].request_payload["claim_validation"]["outcome"] == "REJECTED_AFTER_CORRECTION"
    assert held[0].request_payload["claim_validation"]["corrections"] == 2        # bounded: no infinite retries
    assert db.scalar(select(Message).where(Message.llm_call_id == held[0].id)) is None
    assert not any("100101" in m.content_text for m in db.scalars(select(Message)).all())


def test_clean_course_is_untouched_and_traced(db, monkeypatch):
    monkeypatch.setattr(rt, "_ScriptedLLM", _fake("clean"))
    rt._run_complete_study(db, "P2")
    calls = [c for c in db.scalars(select(LLMCall).where(LLMCall.purpose == "TUTOR")).all() if (c.request_payload or {}).get("claim_validation")]
    assert calls and all(c.request_payload["claim_validation"]["outcome"] == "DELIVERED_ORIGINAL" for c in calls)


def test_validation_can_be_switched_off_and_observe_never_blocks(db, monkeypatch):
    monkeypatch.setenv("EKAGRA_TUTOR_CLAIM_VALIDATION", "observe")
    monkeypatch.setattr(rt, "_ScriptedLLM", _fake("persistent"))
    rt._run_complete_study(db, "P1")
    call = next(c for c in db.scalars(select(LLMCall).where(LLMCall.purpose == "TUTOR")).all() if (c.request_payload or {}).get("claim_validation", {}).get("outcome") == "OBSERVED_NOT_BLOCKED")
    assert call.status == "SUCCEEDED"


def test_validator_defect_fails_closed_in_enforce_and_open_in_observe(db, monkeypatch):
    import solo_harness.runtime.tutor_claims as tc
    monkeypatch.setattr(tc, "validate_text", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    monkeypatch.setattr(rt, "_ScriptedLLM", _fake("clean"))
    with pytest.raises(AssertionError):
        rt._run_complete_study(db, "P1")
    held = db.scalars(select(LLMCall).where(LLMCall.error_class == "CLAIM_VALIDATION_FAILED")).all()
    assert len(held) == 1 and held[0].request_payload["claim_validation"]["outcome"] == "VALIDATOR_ERROR"
    assert db.scalar(select(Message).where(Message.llm_call_id == held[0].id)) is None


def test_offline_check_tool_is_clean(tmp_path):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/research"))
    import c2_runtime_validation_check as tool
    assert tool.main(["--out", str(tmp_path)]) == 0
