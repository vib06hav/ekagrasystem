"""Regression tests for the selective C3->C1 technical transfer.

Covers: transcript ordering, manual-retry ordering, naive-timestamp elapsed time, the C1 manual retry of a Tutor reply to
a learner answer, the (default-off) Tutor word-cap mechanism with its failure classes, and the additive export tables.
Real ORM runtime on the SQLite harness with a scripted LLM; no provider call, no migration, no external database.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).parent))

import test_c1_conversation_context as base  # noqa: E402
import test_c1_conversational_continuity as cont  # noqa: E402
from solo_harness.db.models import LLMCall, Message, Session  # noqa: E402
from solo_harness.runtime import tutor_word_cap  # noqa: E402
from solo_harness.runtime.ai import ProviderError  # noqa: E402
from solo_harness.web import ParticipantApplication  # noqa: E402


class ScriptedFailLLM(cont.TranscriptLLM):
    """TranscriptLLM that can fail the next Tutor call and can serve a queue of raw Tutor outputs (for rewrites)."""

    def __init__(self):
        super().__init__()
        self.fail_next_tutor = False
        self.raw_queue = []
        self.sent_systems = []

    async def send(self, prepared):
        if prepared.request.logical_role == "TUTOR":
            self.sent_systems.append([m.content for m in prepared.request.messages])
            if self.fail_next_tutor:
                self.fail_next_tutor = False
                raise ProviderError("PROVIDER_REJECTED", "scripted non-retryable failure", False)
            if self.raw_queue:
                text, ready = self.raw_queue.pop(0)
                return self._raw({"learner_message": text, "ready_for_judge": ready})
        return await super().send(prepared)


def make_room(db, ped="P2", on=True):
    room = cont.Room(db, ped, on)
    llm = ScriptedFailLLM()
    room.llm = llm
    room.ai.client = llm
    return room, llm


def to_waiting_question(room):
    """P2 C1.1: M01 taught and continued, M02 asked (AWAITING_LEARNER)."""
    room.script(cont.filler("C1.1-P2-M01"), ("Which has several bits: 1 or 110?", False))
    room.say(); room.next()
    room.say()
    assert room.status() == "AWAITING_LEARNER"


def last_call(db, purpose="TUTOR"):
    db.expire_all()
    return db.scalars(select(LLMCall).where(LLMCall.purpose == purpose).order_by(LLMCall.started_at.desc())).first()


# ------------------------------------------------------------------------------------------------ retry of a reply
def test_manual_retry_of_a_tutor_call_that_failed_on_a_learner_answer_reuses_the_saved_answer():
    db = base._db()
    try:
        room, llm = make_room(db)
        to_waiting_question(room)
        llm.fail_next_tutor = True
        llm.who = room.who
        call_id = room.ai.reserve_tutor(db, room.sid, learner_text="Example A")
        asyncio.run(room.ai.execute(db, call_id))
        failed = db.get(LLMCall, call_id)
        assert (failed.status, failed.error_class) == ("FAILED", "TECHNICAL_FAILURE")     # unchanged C1 classification
        learner_rows = db.scalars(select(Message).where(Message.role == "LEARNER")).all()
        assert [m.content_text for m in learner_rows] == ["Example A"]                      # the answer was saved once

        room.script(("Not quite: A has one bit, so the answer is B, which holds several.", True))
        retry_id = room.ai.reserve_manual_retry(db, room.sid, commit=True)                  # previously: ValueError
        asyncio.run(room.ai.execute(db, retry_id))
        retry = db.get(LLMCall, retry_id)
        assert retry.status == "SUCCEEDED" and retry.request_payload["retry_of"] == str(call_id)
        payload = cont.payload(retry.request_payload["messages"][0]["content"])
        assert [m["content"] for m in payload["current_move_dialogue_only"]][-1] == "Example A"
        assert db.scalars(select(Message).where(Message.role == "LEARNER")).all().__len__() == 1   # not duplicated
    finally:
        base._close_db(db)


def test_manual_retry_of_a_failed_opening_tutor_call_is_unchanged():
    db = base._db()
    try:
        room, llm = make_room(db, "P1")
        llm.fail_next_tutor = True
        llm.who = room.who
        call_id = room.ai.reserve_tutor(db, room.sid)
        asyncio.run(room.ai.execute(db, call_id))
        assert db.get(LLMCall, call_id).status == "FAILED"
        room.script(cont.filler("C1.1-P1-M01"))
        retry_id = room.ai.reserve_manual_retry(db, room.sid, commit=True)
        asyncio.run(room.ai.execute(db, retry_id))
        assert db.get(LLMCall, retry_id).status == "SUCCEEDED"
        assert db.scalars(select(Message).where(Message.role == "LEARNER")).first() is None
    finally:
        base._close_db(db)


def _judge_that_fails_to_apply_once(room, llm):
    """Tutor ready -> Judge reserved in the Tutor's own finalize transaction -> its saved response fails to apply locally."""
    real, state = room.runtime.apply_v051_conversation_judge, {"n": 0}

    def flaky(*args, **kwargs):
        state["n"] += 1
        if state["n"] == 1:
            raise RuntimeError("simulated local application failure")
        return real(*args, **kwargs)
    room.runtime.apply_v051_conversation_judge = flaky
    llm.who = room.who
    room.script(cont.filler("C1.1-P1-M01"))
    asyncio.run(room.ai.execute(room.db, room.ai.reserve_tutor(room.db, room.sid, commit=True)))


def test_retry_targets_the_operation_the_participant_sees_including_a_received_unapplied_judge_response():
    """Regression for an ordering defect: a Judge is reserved in the same transaction that completes its Tutor, so its started_at
    (transaction start) can precede that Tutor's completed_at. Ordering retry by completion made the Tutor win, so the saved
    Judge response became unrecoverable ("no recoverable operation") while the participant was shown a Retry card."""
    db = base._db()
    try:
        room, llm = make_room(db, "P1")
        _judge_that_fails_to_apply_once(room, llm)
        db.expire_all()
        tutor = db.scalars(select(LLMCall).where(LLMCall.purpose == "TUTOR")).one()
        judge = db.scalars(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE")).one()
        assert (judge.status, judge.error_class, judge.completed_at) == ("RECEIVED", "APPLICATION_FAILURE", None)
        # Reproduce the PostgreSQL timestamps (SQLite only has 1-second resolution): Judge starts BEFORE the Tutor completes.
        t0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        tutor.started_at, tutor.completed_at = t0, t0 + timedelta(milliseconds=48)
        judge.started_at = t0 + timedelta(milliseconds=33)
        db.commit()
        view = _app(db, room).view(room.sid)
        assert view["retryable"] is True and view["pending"] is False         # the participant is offered Retry for the Judge call
        calls_before = len(db.scalars(select(LLMCall)).all())
        assert room.ai.reserve_manual_retry(db, room.sid, commit=True) == judge.id      # ... and Retry acts on that same call
        assert len(db.scalars(select(LLMCall)).all()) == calls_before         # re-applies the saved response: no new provider call
        asyncio.run(room.ai._finalize_received(db, judge.id))
        db.expire_all()
        assert db.get(LLMCall, judge.id).status == "SUCCEEDED" and room.status() == "APPROVED_AWAITING_NEXT"
    finally:
        base._close_db(db)


def test_retry_ordering_breaks_exact_start_ties_towards_the_unfinished_call():
    db = base._db()
    try:
        room, llm = make_room(db, "P1")
        _judge_that_fails_to_apply_once(room, llm)
        db.expire_all()
        t0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        for call in db.scalars(select(LLMCall)).all():                          # identical start instants
            call.started_at = t0
        db.scalars(select(LLMCall).where(LLMCall.purpose == "TUTOR")).one().completed_at = t0 + timedelta(milliseconds=50)
        db.commit()
        judge = db.scalars(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE")).one()
        assert room.ai.reserve_manual_retry(db, room.sid, commit=True) == judge.id
    finally:
        base._close_db(db)


@pytest.mark.skipif(not os.environ.get("EKAGRA_STAGE3_DATABASE_URL"),
                    reason="set EKAGRA_STAGE3_DATABASE_URL (disposable, migrated PostgreSQL) for the PostgreSQL run")
def test_retry_of_an_unapplied_judge_response_on_postgresql_real_timestamps():
    import test_controlled_c11_pilot_contract as pilot
    from solo_harness.db.engine import make_session_factory
    from solo_harness.runtime.ai import AIExecutionRuntime
    with make_session_factory(os.environ["EKAGRA_STAGE3_DATABASE_URL"])() as db:
        runtime, sid = pilot._controlled_runtime(db, "P1")
        ai = AIExecutionRuntime(runtime, pilot._ControlledPilotClient(), pilot._pilot_settings())
        real, state = runtime.apply_v051_conversation_judge, {"n": 0}

        def flaky(*args, **kwargs):
            state["n"] += 1
            if state["n"] == 1:
                raise RuntimeError("simulated local application failure")
            return real(*args, **kwargs)
        runtime.apply_v051_conversation_judge = flaky
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, sid, commit=True)))
        db.expire_all()
        judge = db.scalars(select(LLMCall).where(LLMCall.session_id == sid, LLMCall.purpose == "CONVERSATION_JUDGE")).one()
        assert (judge.status, judge.error_class) == ("RECEIVED", "APPLICATION_FAILURE")
        # The participant is shown a Retry card for this call, and Retry acts on that very call (it used to be refused).
        view = _app(db, SimpleNamespace(ai=ai)).view(sid)
        assert view["retryable"] is True and view["pending"] is False
        assert ai.reserve_manual_retry(db, sid, commit=True) == judge.id


# ------------------------------------------------------------------------------------------------ participant view
def _app(db, room):
    application = ParticipantApplication.__new__(ParticipantApplication)
    application.settings = SimpleNamespace(
        require_active_capture=False, llm_request_timeout_seconds=10, llm_stale_grace_seconds=10,
        enable_f1_v04_development=False, enable_v051_internal_testing=False, enable_controlled_c11_pilot=False,
        app_environment="test", f1_v04_development_enabled=False, required_capture_streams="none")
    application.execution = room.ai
    application.factory = lambda: contextlib.nullcontext(db)
    return application


def _timeline_messages(view):
    return [item for item in view["timeline"] if item.get("kind") == "message"]


def test_participant_transcript_follows_sequence_no_even_when_timestamps_are_skewed():
    db = base._db()
    try:
        room, llm = make_room(db, "P1")
        room.script(cont.filler("C1.1-P1-M01"), cont.filler("C1.1-P1-M02"))
        room.say(); room.next(); room.say()
        rows = db.scalars(select(Message).order_by(Message.sequence_no)).all()
        assert len(rows) >= 2
        base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for index, row in enumerate(rows):                 # clock skew: later messages carry EARLIER timestamps
            row.created_at = base_time - timedelta(minutes=index)
        db.commit()
        view = _app(db, room).view(room.sid)
        assert [m["sequence_no"] for m in _timeline_messages(view)] == sorted(m.sequence_no for m in rows)
    finally:
        base._close_db(db)


def test_elapsed_time_tolerates_naive_stored_timestamps():
    db = base._db()
    try:
        room, llm = make_room(db, "P1")
        session = db.get(Session, room.sid)
        session.started_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=90)   # naive, as SQLite returns
        db.commit()
        view = _app(db, room).view(room.sid)
        assert 85 <= view["elapsed_seconds"] <= 200
    finally:
        base._close_db(db)


# ------------------------------------------------------------------------------------------------ word-cap mechanism
def test_word_cap_helpers_ship_no_limits_and_validate_configuration():
    assert tutor_word_cap.snapshot_entry(False, {"*": 50}) == {}
    assert tutor_word_cap.snapshot_entry(True, {}) == {}
    assert tutor_word_cap.snapshot_entry(True, None) == {}
    entry = tutor_word_cap.snapshot_entry(True, {"*": 40, "C1.1-P1-M01": 25})
    assert tutor_word_cap.cap_for_move(entry, "C1.1-P1-M01") == 25
    assert tutor_word_cap.cap_for_move(entry, "C1.1-P1-M02") == 40
    assert tutor_word_cap.cap_for_move({}, "C1.1-P1-M01") is None
    for bad in ({"x": 0}, {"x": -3}, {"x": "5"}, {"x": True}):
        with pytest.raises(ValueError):
            tutor_word_cap.snapshot_entry(True, bad)
    assert tutor_word_cap.word_count("Don't count  two-part words twice, 110!") == 6


def test_settings_default_to_no_word_caps():
    from solo_harness.config import Settings
    fields = Settings.model_fields
    assert fields["enable_c1_tutor_word_caps"].default is False
    assert fields["c1_tutor_word_caps"].default_factory() == {}


def _capped_room(db, caps):
    room, llm = make_room(db, "P1")
    snapshot = dict(db.get(Session, room.sid).runtime_config_snapshot or {})
    db.get(Session, room.sid).runtime_config_snapshot = {**snapshot, **tutor_word_cap.snapshot_entry(True, caps)}
    db.commit()
    return room, llm


def test_flag_off_session_is_byte_for_byte_unaffected():
    db = base._db()
    try:
        room, llm = make_room(db, "P1")
        room.script(cont.filler("C1.1-P1-M01"))
        room.say()
        call = last_call(db)
        assert "c1_tutor_word_cap" not in call.request_payload["audit"]
        assert "tutor_word_limit_rewrites" not in call.request_payload
        assert len(llm.sent_systems[-1]) == 1                    # no rewrite instruction was ever added
    finally:
        base._close_db(db)


def test_over_limit_reply_is_rewritten_before_it_becomes_visible():
    db = base._db()
    try:
        room, llm = _capped_room(db, {"*": 12})
        llm.who = room.who
        llm.raw_queue = [("This opening reply is far longer than twelve words because it keeps on explaining one idea after another.", True),
                         ("A short opening that fits.", True)]
        call_id = room.ai.reserve_tutor(db, room.sid)
        asyncio.run(room.ai.execute(db, call_id))
        call = db.get(LLMCall, call_id)
        assert call.status == "SUCCEEDED" and call.request_payload["audit"]["c1_tutor_word_cap"] == 12
        audit = call.request_payload["tutor_word_limit_rewrites"]
        assert [a["accepted"] for a in audit] == [False, True]
        visible = db.scalars(select(Message).where(Message.role == "TUTOR")).all()
        assert [m.content_text for m in visible] == ["A short opening that fits."]
        assert any("LENGTH REWRITE REQUIRED" in c for c in llm.sent_systems[-1])
    finally:
        base._close_db(db)


def test_reply_within_limit_is_untouched():
    db = base._db()
    try:
        room, llm = _capped_room(db, {"*": 60})
        llm.who = room.who
        llm.raw_queue = [("A short opening that fits.", True)]
        call_id = room.ai.reserve_tutor(db, room.sid)
        asyncio.run(room.ai.execute(db, call_id))
        call = db.get(LLMCall, call_id)
        assert call.status == "SUCCEEDED" and [a["accepted"] for a in call.request_payload["tutor_word_limit_rewrites"]] == [True]
        assert len(llm.sent_systems) == 1
    finally:
        base._close_db(db)


def test_exhausted_rewrites_hold_the_call_and_publish_nothing():
    db = base._db()
    try:
        room, llm = _capped_room(db, {"*": 5})
        llm.who = room.who
        long_text = "This reply keeps being much longer than the very small limit configured for this test."
        llm.raw_queue = [(long_text, True)] * 3
        call_id = room.ai.reserve_tutor(db, room.sid)
        asyncio.run(room.ai.execute(db, call_id))
        call = db.get(LLMCall, call_id)
        assert (call.status, call.error_class) == ("TECHNICAL_HOLD", "WORD_LIMIT_EXHAUSTED")
        assert len(call.request_payload["tutor_word_limit_rewrites"]) == 3
        assert db.scalars(select(Message).where(Message.role == "TUTOR")).first() is None
    finally:
        base._close_db(db)


def test_rewrite_that_changes_the_ready_decision_is_rejected():
    db = base._db()
    try:
        room, llm = _capped_room(db, {"*": 6})
        llm.who = room.who
        llm.raw_queue = [("This is a considerably longer opening than six words allow.", False), ("Short now.", True)]
        call_id = room.ai.reserve_tutor(db, room.sid)
        asyncio.run(room.ai.execute(db, call_id))
        call = db.get(LLMCall, call_id)
        assert (call.status, call.error_class) == ("INVALID_OUTPUT", "WORD_REWRITE_READY_FLAG_INCONSISTENT")
        assert db.scalars(select(Message).where(Message.role == "TUTOR")).first() is None
    finally:
        base._close_db(db)


def test_session_creation_stamps_caps_only_when_supplied():
    db = base._db()
    try:
        compiled, version = base._world(db)
        runtime, _ = base._stack(compiled, ScriptedFailLLM(), False)
        plain = runtime.create_v051_internal_test_session(db, version.id, unified_controlled_study=True, initial_pedagogy_id="P1")
        capped = runtime.create_v051_internal_test_session(db, version.id, unified_controlled_study=True, initial_pedagogy_id="P1",
                                                           c1_tutor_word_caps={"*": 70})
        assert tutor_word_cap.SESSION_CONFIG_KEY not in plain.runtime_config_snapshot
        assert capped.runtime_config_snapshot[tutor_word_cap.SESSION_CONFIG_KEY] == {"*": 70}
    finally:
        base._close_db(db)


# ------------------------------------------------------------------------------------------------ export
def test_session_export_contains_progress_and_judge_decisions_and_is_versioned(monkeypatch):
    import solo_harness.research_export as export
    db = base._db()
    try:
        room, llm = make_room(db, "P1")
        room.script(cont.filler("C1.1-P1-M01"))
        room.say()
        engine = db.get_bind()
        # Serve the in-memory harness DB through the exporter without touching any real database; monkeypatch restores it.
        monkeypatch.setattr(export, "make_engine", lambda url: engine)
        document = export.build_session_export("sqlite://", room.sid)
        assert document["export_schema_version"] == "1.6"
        data = document["data"]
        assert len(data["subsection_progress"]) >= 1 and data["subsection_progress"][0]["subsection_id"] == "C1.1"
        assert isinstance(data["conversation_judge_decisions"], list)
        assert all(row["session_id"] == str(room.sid) for row in data["conversation_judge_decisions"])
        for key in ("messages", "llm_calls", "attempts", "protocol_events", "session"):      # nothing existing was dropped
            assert key in data
    finally:
        base._close_db(db)


def test_export_test_leaves_make_engine_restored():
    """Runs after the export test (file order): the module-level function must be the original, not a leftover lambda."""
    import solo_harness.research_export as export
    from solo_harness.db.engine import make_engine
    assert export.make_engine is make_engine


def test_export_keeps_every_key_the_dossier_consumer_reads(monkeypatch):
    """Schema 1.5/1.6 is additive: every top-level data key tools/research/build_network_parity_review_dossier.py requires still exists.

    (The tool itself needs python-docx and a completed C1-C4 session, so its keys are checked rather than the tool executed.)"""
    import re
    import solo_harness.research_export as export
    source = (Path(__file__).parent.parent / "tools/research/build_network_parity_review_dossier.py").read_text(encoding="utf-8")
    required = set(re.findall(r'data\["(\w+)"\]', source))
    assert {"attempts", "messages", "llm_calls", "session"} <= required          # the regex really found the consumer's keys
    db = base._db()
    try:
        room, llm = make_room(db, "P1")
        room.script(cont.filler("C1.1-P1-M01"))
        room.say()
        engine = db.get_bind()
        monkeypatch.setattr(export, "make_engine", lambda url: engine)
        document = export.build_session_export("sqlite://", room.sid)
        assert required <= set(document["data"]), sorted(required - set(document["data"]))
        for key in ("export_schema_version", "data_sha256", "data"):               # top-level keys the consumer prints
            assert key in document
        json.dumps(document, default=str)                                            # serialisable, as write_session_export needs
    finally:
        base._close_db(db)


# ------------------------------------------------------------------------------------------------ retry: more cases
def _learner_texts(db):
    return [m.content_text for m in db.scalars(select(Message).where(Message.role == "LEARNER").order_by(Message.sequence_no)).all()]


def _fail_then_retry(room, llm, db, text):
    llm.fail_next_tutor = True
    llm.who = room.who
    call_id = room.ai.reserve_tutor(db, room.sid, learner_text=text)
    asyncio.run(room.ai.execute(db, call_id))
    failed = db.get(LLMCall, call_id)
    assert (failed.status, failed.error_class) == ("FAILED", "TECHNICAL_FAILURE")
    return failed, room.ai.reserve_manual_retry(db, room.sid, commit=True)


def _p2_to_m03_question(room):
    room.script(cont.filler("C1.1-P2-M01"), ("Which has several bits: 1 or 110?", False),
                ("1 is a single bit; 110 holds three bits in order, so B has several.", True),
                ("What are the three bits of the sequence?", False))
    room.say(); room.next(); room.say(); room.say("Example A"); room.next(); room.say()
    assert room.status() == "AWAITING_LEARNER" and room.index() == 2


def test_manual_retry_in_doubt_mode_reuses_the_saved_doubt_once():
    db = base._db()
    try:
        room, llm = make_room(db, "P1")
        room.script(cont.filler("C1.1-P1-M01")); room.say()
        assert room.status() == "APPROVED_AWAITING_NEXT"
        failed, retry_id = _fail_then_retry(room, llm, db, "why do we count the ones?")
        assert room.status() == "RESPONDING_TO_DOUBT"                       # the doubt state survived the failure
        room.script(("Because parity later depends on how many 1s there are.", False))
        asyncio.run(room.ai.execute(db, retry_id))
        retry = db.get(LLMCall, retry_id)
        payload = cont.payload(retry.request_payload["messages"][0]["content"])
        assert retry.status == "SUCCEEDED" and payload["response_mode"] == "DOUBT"
        assert payload["pending_post_approval_doubt"]["text"] == "why do we count the ones?"
        assert _learner_texts(db) == ["why do we count the ones?"]           # saved once, never duplicated
    finally:
        base._close_db(db)


@pytest.mark.parametrize("answer,matches", [("101", False), ("110", True)])
def test_retry_after_incorrect_or_correct_answer_keeps_fact_check_and_still_reaches_the_judge(answer, matches):
    db = base._db()
    try:
        room, llm = make_room(db, "P2")
        _p2_to_m03_question(room)
        judges_before = len(db.scalars(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE")).all())
        failed, retry_id = _fail_then_retry(room, llm, db, answer)
        original_fact = cont.payload(failed.request_payload["messages"][0]["content"])["verified_learner_reply_fact_check"]
        room.script(("Compare the order of the three bits with the sequence shown.", True))
        asyncio.run(room.ai.execute(db, retry_id))
        retry = db.get(LLMCall, retry_id)
        fact = cont.payload(retry.request_payload["messages"][0]["content"])["verified_learner_reply_fact_check"]
        assert fact == original_fact and fact["matches"] is matches and fact["submitted"] == answer
        assert _learner_texts(db) == ["Example A", answer]                   # no duplicate of the retried answer
        db.expire_all()
        judges = db.scalars(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE").order_by(LLMCall.started_at)).all()
        assert len(judges) == judges_before + 1 and judges[-1].status == "SUCCEEDED"   # Judge review still follows the retry
    finally:
        base._close_db(db)


# ------------------------------------------------------------------------------------------------ cap: more cases
def test_doubt_replies_are_exempt_from_the_word_cap():
    db = base._db()
    try:
        room, llm = _capped_room(db, {"*": 8})
        llm.who = room.who
        llm.raw_queue = [("Short opening here.", True)]
        asyncio.run(room.ai.execute(db, room.ai.reserve_tutor(db, room.sid)))
        assert room.status() == "APPROVED_AWAITING_NEXT"
        long_doubt = "A deliberately long doubt reply of far more than eight words because the learner asked for a full explanation."
        llm.raw_queue = [(long_doubt, False)]
        call_id = room.ai.reserve_tutor(db, room.sid, learner_text="why?")
        asyncio.run(room.ai.execute(db, call_id))
        call = db.get(LLMCall, call_id)
        assert call.status == "SUCCEEDED" and call.request_payload["audit"]["pilot_response_mode"] == "DOUBT"
        assert "c1_tutor_word_cap" not in call.request_payload["audit"] and "tutor_word_limit_rewrites" not in call.request_payload
        assert long_doubt in [m.content_text for m in db.scalars(select(Message).where(Message.role == "TUTOR")).all()]
    finally:
        base._close_db(db)


def _malformed_tutor(llm):
    original = llm.send

    async def send(prepared):
        if prepared.request.logical_role == "TUTOR":
            return llm._raw({"unexpected": True})                # valid JSON, not the Tutor schema
        return await original(prepared)
    llm.send = send


@pytest.mark.parametrize("caps", [None, {"*": 5}], ids=["cap-off", "cap-on"])
def test_malformed_tutor_output_gets_the_same_classification_with_the_cap_on_or_off(caps):
    db = base._db()
    try:
        if caps:
            room, llm = _capped_room(db, caps)
        else:
            room, llm = make_room(db, "P1")
        _malformed_tutor(llm)
        llm.who = room.who
        call_id = room.ai.reserve_tutor(db, room.sid)
        asyncio.run(room.ai.execute(db, call_id))
        call = db.get(LLMCall, call_id)
        assert (call.status, call.error_class) == ("INVALID_OUTPUT", "VALIDATION_FAILURE")
        assert db.scalars(select(Message).where(Message.role == "TUTOR")).first() is None        # never published
        assert "tutor_word_limit_rewrites" not in call.request_payload                           # nothing to audit: not parseable
    finally:
        base._close_db(db)


def test_unparseable_rewrite_is_rejected_by_the_normal_validation_path_and_never_published():
    db = base._db()
    try:
        room, llm = _capped_room(db, {"*": 5})
        llm.who = room.who
        llm.raw_queue = [("This opening is a lot longer than five words allow.", True)]
        original = llm.send
        state = {"n": 0}

        async def send(prepared):
            if prepared.request.logical_role == "TUTOR":
                state["n"] += 1
                if state["n"] == 2:                               # the rewrite comes back malformed
                    return llm._raw({"unexpected": True})
            return await original(prepared)
        llm.send = send
        call_id = room.ai.reserve_tutor(db, room.sid)
        asyncio.run(room.ai.execute(db, call_id))
        call = db.get(LLMCall, call_id)
        assert (call.status, call.error_class) == ("INVALID_OUTPUT", "VALIDATION_FAILURE")
        assert [a.get("unparseable", False) for a in call.request_payload["tutor_word_limit_rewrites"]] == [False, True]
        assert db.scalars(select(Message).where(Message.role == "TUTOR")).first() is None
    finally:
        base._close_db(db)


def test_cap_feature_flag_isolation_across_sessions():
    """A capped session never leaks its cap into a plain session, and vice versa."""
    db = base._db()
    try:
        compiled, version = base._world(db)
        runtime, _ = base._stack(compiled, ScriptedFailLLM(), False)
        capped = runtime.create_v051_internal_test_session(db, version.id, unified_controlled_study=True,
                                                           initial_pedagogy_id="P1", c1_tutor_word_caps={"*": 3})
        plain = runtime.create_v051_internal_test_session(db, version.id, unified_controlled_study=True, initial_pedagogy_id="P1")
        llm = ScriptedFailLLM()
        ai = base._stack(compiled, llm, False)[1]
        llm.who = "x"
        llm.raw_queue = [("Short.", True), ("This reply is much longer than three words, and nothing may cap it.", True)]
        for session in (capped, plain):
            asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id)))
        calls = {c.session_id: c for c in db.scalars(select(LLMCall).where(LLMCall.purpose == "TUTOR")).all()}
        assert calls[capped.id].request_payload["audit"]["c1_tutor_word_cap"] == 3
        assert "c1_tutor_word_cap" not in calls[plain.id].request_payload["audit"]
        assert calls[plain.id].status == "SUCCEEDED" and "tutor_word_limit_rewrites" not in calls[plain.id].request_payload
    finally:
        base._close_db(db)


# ------------------------------------------------------------------------------------------------ settings validation
_PG = "postgresql+psycopg://u:p@localhost/d"


def _settings(**kwargs):
    from solo_harness.config import Settings
    return Settings(_env_file=None, database_url=_PG, study_dir="/tmp", **kwargs)


def test_settings_accept_positive_integer_caps_with_move_ids_and_wildcard():
    settings = _settings(enable_c1_tutor_word_caps=True, c1_tutor_word_caps={"*": 40, "C1.1-P1-M01": 25})
    assert settings.c1_tutor_word_caps == {"*": 40, "C1.1-P1-M01": 25} and settings.enable_c1_tutor_word_caps is True


def test_settings_default_off_and_empty():
    settings = _settings()
    assert settings.enable_c1_tutor_word_caps is False and settings.c1_tutor_word_caps == {}


@pytest.mark.parametrize("bad", [{"*": 0}, {"*": -1}, {"*": "5"}, {"*": 5.0}, {"*": True}, {"*": None}, {"": 5}, {"  ": 5},
                                 {"C1.1-P1-M01": 10, "*": 0}, [5], "50", 7])
def test_settings_reject_invalid_cap_configuration_at_initialisation(bad):
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        _settings(enable_c1_tutor_word_caps=True, c1_tutor_word_caps=bad)


def test_invalid_cap_in_the_environment_fails_when_settings_are_built_not_at_join(monkeypatch):
    from pydantic import ValidationError
    from solo_harness.config import Settings
    monkeypatch.setenv("DATABASE_URL", _PG)
    monkeypatch.setenv("STUDY_DIR", "/tmp")
    monkeypatch.setenv("ENABLE_C1_TUTOR_WORD_CAPS", "true")
    monkeypatch.setenv("C1_TUTOR_WORD_CAPS", '{"*": 0}')
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
    monkeypatch.setenv("C1_TUTOR_WORD_CAPS", '{"*": 60, "C1.1-P1-M02": 30}')
    assert Settings(_env_file=None).c1_tutor_word_caps == {"*": 60, "C1.1-P1-M02": 30}


# ------------------------------------------------------------------------------------------------ UI states
def _render(view):
    """Render exactly as the app does (its own Jinja environment, filters and autoescape)."""
    from solo_harness.web import templates
    return templates.env.get_template("partials/session_main.html").render(view=view, new_key="test", settings=None)


def test_invalid_output_renders_the_retry_state_and_technical_hold_renders_the_staff_review_state():
    db = base._db()
    try:
        # INVALID_OUTPUT (malformed Tutor output) -> participant may retry.
        room, llm = _capped_room(db, {"*": 5})
        _malformed_tutor(llm)
        llm.who = room.who
        asyncio.run(room.ai.execute(db, room.ai.reserve_tutor(db, room.sid)))
        view = _app(db, room).view(room.sid)
        assert view["retryable"] is True and view["technical_hold"] is False
        html = _render(view)
        assert "data-generation-error" in html and 'hx-post="/session/actions/retry"' in html and "data-technical-hold" not in html
    finally:
        base._close_db(db)
    db = base._db()
    try:
        # WORD_LIMIT_EXHAUSTED (TECHNICAL_HOLD) -> staff review, no participant retry control.
        room, llm = _capped_room(db, {"*": 5})
        llm.who = room.who
        llm.raw_queue = [("This reply keeps being much longer than the very small configured limit.", True)] * 3
        asyncio.run(room.ai.execute(db, room.ai.reserve_tutor(db, room.sid)))
        call = last_call(db)
        assert (call.status, call.error_class) == ("TECHNICAL_HOLD", "WORD_LIMIT_EXHAUSTED")
        view = _app(db, room).view(room.sid)
        assert view["technical_hold"] is True and view["retryable"] is False
        html = _render(view)
        assert "data-technical-hold" in html and "Study staff must resolve" in html
        assert "data-generation-error" not in html and "/session/actions/retry" not in html
        # Teaching-stage hold: the conversation stays visible and the copy never claims an assessment exists.
        assert 'data-hold-stage="teaching"' in html and "data-conversation" in html
        assert "Your conversation and your responses so far are saved." in html
        assert "assessment" not in html.split("data-technical-hold", 1)[1].lower()
        for internal in ("WORD_LIMIT_EXHAUSTED", "TECHNICAL_HOLD", "Traceback", "provider", "llm_call"):
            assert internal not in html, internal
    finally:
        base._close_db(db)


@pytest.mark.parametrize("phase,expected,forbidden", [
    ("ASSESSMENT_GENERATING", "Your progress is saved.", "assessment responses"),
    ("ASSESSMENT_AWAITING_EVALUATION", "Your assessment responses remain saved.", "conversation"),
])
def test_assessment_stage_technical_hold_wording_and_no_retry_control(phase, expected, forbidden):
    """Assessment-stage holds: the saved-work claim matches what exists, the transcript is not shown, and there is no retry."""
    from test_v051_frontend import _view
    html = _render(_view(phase=phase, technical_hold=True, attempt_status=phase))
    card = html.split("data-technical-hold", 1)[1].split("</div>", 1)[0]
    assert 'data-hold-stage="assessment"' in html and expected in card and forbidden not in card
    assert "Study staff must resolve this technical issue" in card
    assert "/session/actions/retry" not in html and "data-generation-error" not in html and "data-conversation" not in html
