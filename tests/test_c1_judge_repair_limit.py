"""C1 Judge repair limit: the sixth consecutive CONTINUE pauses the subsection for staff review instead of publishing a seventh
unreviewed Tutor message and silently returning to TEACHING.

Real ORM runtime with a scripted LLM (SQLite harness) plus one PostgreSQL-gated run on a disposable migrated database.
No provider call, no migration. C2-C4 are covered by the gate predicate (the harness can only start a session at C1).
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).parent))

import test_c1_conversation_context as base  # noqa: E402
import test_c1_conversational_continuity as cont  # noqa: E402
import test_c1_selective_transfer as T  # noqa: E402
from solo_harness.db.models import Attempt, LLMCall, Message, ProtocolEvent, Session, SubsectionProgress  # noqa: E402
from solo_harness.runtime.ai import RawLLMResponse, _MAX_AUTONOMOUS_REVIEWS, _c1_repair_limit_reached  # noqa: E402

OPENING = "A complete teaching explanation of the first move, written for the learner in ordinary words."


class JudgeScriptLLM(T.ScriptedFailLLM):
    """Tutor always answers ready_for_judge=True; the Conversation Judge plays a scripted list of decisions (default ADVANCE)."""

    def __init__(self, decisions):
        super().__init__()
        self.decisions = list(decisions)
        self.judge_calls = 0
        self.tutor_calls = 0

    async def send(self, prepared):
        role = prepared.request.logical_role
        if role == "TUTOR":
            self.tutor_calls += 1
            self.raw_queue = [(OPENING + f" (reply {self.tutor_calls})", True)]
        if role == "CONVERSATION_JUDGE":
            self.judge_calls += 1
            decision = self.decisions.pop(0) if self.decisions else "ADVANCE"
            payload = {"decision": decision, "guidance": f"Please add the missing relationship (round {self.judge_calls})."}
            return RawLLMResponse(None, 200, json.dumps(payload), {"choices": [{"message": {"parsed": payload}}]},
                                  payload, "stop", False, {}, 1)
        return await super().send(prepared)


def make(db, decisions, ped="P1"):
    room = cont.Room(db, ped, True)
    llm = JudgeScriptLLM(decisions)
    room.llm, room.ai.client, llm.who = llm, llm, room.who
    return room, llm


def run_first_tutor_turn(db, room):
    call_id = room.ai.reserve_tutor(db, room.sid, commit=True)
    asyncio.run(room.ai.execute(db, call_id))
    db.expire_all()


def progress(db, sid):
    return db.scalars(select(SubsectionProgress).where(SubsectionProgress.session_id == sid)
                      .order_by(SubsectionProgress.order_in_attempt)).first()


def exception_events(db, sid):
    return [e for e in db.scalars(select(ProtocolEvent).where(ProtocolEvent.session_id == sid)).all()
            if e.event_type == "V051_SUBSECTION_DELIVERY_EXCEPTION"]


def tutor_messages(db):
    return db.scalars(select(Message).where(Message.role == "TUTOR").order_by(Message.sequence_no)).all()


# ----------------------------------------------------------------------------------------------- gate predicate
MOVE, DOUBT_MODE = "MOVE_REVIEW", "DOUBT_REVIEW"


@pytest.mark.parametrize("action,pilot,reviewed,subsection,mode,expected", [
    ("CONTINUE", True, _MAX_AUTONOMOUS_REVIEWS, "C1.1", MOVE, True),
    ("CONTINUE", True, _MAX_AUTONOMOUS_REVIEWS + 3, "C1.4", MOVE, True),
    ("CONTINUE", True, _MAX_AUTONOMOUS_REVIEWS - 1, "C1.1", MOVE, False),      # fifth consecutive CONTINUE: no hold
    ("CONTINUE", True, _MAX_AUTONOMOUS_REVIEWS, "C1.1", DOUBT_MODE, False),    # doubt reviews never pause (the move is already credited)
    ("CONTINUE", True, _MAX_AUTONOMOUS_REVIEWS + 3, "C1.2", DOUBT_MODE, False),
    ("CONTINUE", True, _MAX_AUTONOMOUS_REVIEWS, "C1.1", None, False),          # unknown/missing mode can never trigger the pause
    ("CONTINUE", True, _MAX_AUTONOMOUS_REVIEWS, "C1.1", "SOMETHING_ELSE", False),
    ("ADVANCE", True, _MAX_AUTONOMOUS_REVIEWS, "C1.1", MOVE, False),           # a successful Judge path is untouched
    ("HOLD", True, _MAX_AUTONOMOUS_REVIEWS, "C1.1", MOVE, False),              # HOLD already has its own handling
    ("CONTINUE", False, _MAX_AUTONOMOUS_REVIEWS, "C1.1", MOVE, False),         # non-controlled flows unchanged
    ("CONTINUE", True, _MAX_AUTONOMOUS_REVIEWS, "C2.1", MOVE, False),          # C2-C4 keep their existing behaviour
    ("CONTINUE", True, _MAX_AUTONOMOUS_REVIEWS, "C3.2", MOVE, False),
    ("CONTINUE", True, _MAX_AUTONOMOUS_REVIEWS, "C4.3", MOVE, False),
    ("CONTINUE", True, _MAX_AUTONOMOUS_REVIEWS, None, MOVE, False),
])
def test_repair_limit_gate_is_c1_controlled_move_review_continue_at_the_limit_only(action, pilot, reviewed, subsection, mode, expected):
    audit = {"subsection_id": subsection, "pilot_review_mode": mode}
    assert _c1_repair_limit_reached(action, pilot, reviewed, audit) is expected


# ----------------------------------------------------------------------------------------------- behaviour (SQLite)
def test_five_consecutive_continues_do_not_trigger_the_hold():
    db = base._db()
    try:
        room, llm = make(db, ["CONTINUE"] * 5 + ["ADVANCE"])
        run_first_tutor_turn(db, room)
        assert exception_events(db, room.sid) == []
        assert progress(db, room.sid).status == "ACTIVE" and progress(db, room.sid).delivery_exception is None
        assert (llm.judge_calls, llm.tutor_calls) == (6, 6)
        assert room.status() == "APPROVED_AWAITING_NEXT"             # the sixth review approved the move normally
    finally:
        base._close_db(db)


def test_sixth_consecutive_continue_records_exactly_one_exception_and_stops_the_tutor():
    db = base._db()
    try:
        room, llm = make(db, ["CONTINUE"] * 10)
        run_first_tutor_turn(db, room)
        events = exception_events(db, room.sid)
        assert len(events) == 1
        p = progress(db, room.sid)
        assert p.status == "DELIVERY_EXCEPTION"                       # explicit staff-review state, not silently TEACHING
        detail = p.delivery_exception
        assert detail["reason"] == "JUDGE_REPAIR_LIMIT_EXHAUSTED"
        assert detail["consecutive_continue_decisions"] == detail["limit"] == _MAX_AUTONOMOUS_REVIEWS
        assert detail["move_id"] == "C1.1-P1-M01" and detail["conversation_judge_call_id"]
        assert detail["judge_guidance"].startswith("Please add the missing relationship")
        assert events[0].payload["detail"]["reason"] == "JUDGE_REPAIR_LIMIT_EXHAUSTED"       # visible in the protocol ledger
        # Six Tutor turns and six Judge reviews. Previously: a seventh, unreviewed Tutor message.
        assert (llm.tutor_calls, llm.judge_calls) == (6, 6)
        assert len(tutor_messages(db)) == 6
        judge_rows = db.scalars(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE")).all()
        assert len(judge_rows) == 6 and all(r.status == "SUCCEEDED" for r in judge_rows)
        # Nothing completed, nothing advanced, no C2.
        session = db.get(Session, room.sid)
        assert session.phase == "INTERVENTION_ACTIVE" and session.current_transition_id.startswith("C1")
        assert [a.transition_id for a in db.scalars(select(Attempt).where(Attempt.session_id == room.sid)).all()] == [session.current_transition_id]
        assert p.status != "COMPLETED" and not (p.move_evidence or {})      # the unapproved move earned no credit
    finally:
        base._close_db(db)


def test_after_the_hold_no_further_tutor_turn_can_be_generated_and_nothing_is_overwritten():
    db = base._db()
    try:
        room, llm = make(db, ["CONTINUE"] * 10)
        run_first_tutor_turn(db, room)
        transcript = [(m.sequence_no, m.role, m.content_text) for m in db.scalars(select(Message).order_by(Message.sequence_no)).all()]
        with pytest.raises(ValueError):
            room.ai.reserve_tutor(db, room.sid, learner_text="please help", commit=True)   # active subsection is gone
        db.rollback()                                                                       # as the web route does on rejection
        with pytest.raises(ValueError):
            room.ai.reserve_manual_retry(db, room.sid, commit=True)                          # nothing recoverable to retry
        db.expire_all()
        assert [(m.sequence_no, m.role, m.content_text) for m in db.scalars(select(Message).order_by(Message.sequence_no)).all()] == transcript
        assert progress(db, room.sid).status == "DELIVERY_EXCEPTION"
        assert llm.tutor_calls == 6
    finally:
        base._close_db(db)


def test_reprocessing_never_creates_a_second_exception():
    db = base._db()
    try:
        room, llm = make(db, ["CONTINUE"] * 10)
        run_first_tutor_turn(db, room)
        last_judge = db.scalars(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE")
                                .order_by(LLMCall.started_at.desc())).first()
        out = SimpleNamespace(guidance="again")
        session = db.get(Session, room.sid)
        assert room.ai._pause_after_repair_limit(db, session, last_judge.request_payload["audit"], last_judge, out, 6) is False
        asyncio.run(room.ai._finalize_received(db, last_judge.id))          # already SUCCEEDED -> a no-op
        db.expire_all()
        assert len(exception_events(db, room.sid)) == 1
        assert progress(db, room.sid).delivery_exception["reason"] == "JUDGE_REPAIR_LIMIT_EXHAUSTED"
    finally:
        base._close_db(db)


@pytest.mark.parametrize("decisions,tutor_msgs", [(["ADVANCE"], 1), (["CONTINUE", "ADVANCE"], 2)])
def test_existing_successful_judge_paths_are_unchanged(decisions, tutor_msgs):
    db = base._db()
    try:
        room, llm = make(db, decisions)
        run_first_tutor_turn(db, room)
        assert room.status() == "APPROVED_AWAITING_NEXT"
        assert exception_events(db, room.sid) == [] and len(tutor_messages(db)) == tutor_msgs
        assert set(progress(db, room.sid).move_evidence) == {"C1.1-P1-M01"}
    finally:
        base._close_db(db)


def test_tutor_and_judge_remain_separate_roles_in_the_paused_session():
    db = base._db()
    try:
        room, llm = make(db, ["CONTINUE"] * 10)
        run_first_tutor_turn(db, room)
        calls = db.scalars(select(LLMCall).order_by(LLMCall.started_at)).all()
        assert [c.purpose for c in calls] == ["TUTOR", "CONVERSATION_JUDGE"] * 6          # strict alternation, Judge never writes
        assert {m.role for m in db.scalars(select(Message)).all()} == {"TUTOR"}           # only the Tutor ever produced messages
    finally:
        base._close_db(db)


def test_participant_sees_a_clear_paused_state_with_the_transcript_and_no_internals():
    db = base._db()
    try:
        room, llm = make(db, ["CONTINUE"] * 10)
        run_first_tutor_turn(db, room)
        view = T._app(db, room).view(room.sid)
        assert view["delivery_exception"] is True and view["retryable"] is False
        html = T._render(view)
        assert "Teaching is paused" in html and "study staff review" in html and "data-delivery-exception" in html
        assert "data-conversation" in html and html.count("A complete teaching explanation") >= 6   # whole transcript still visible
        assert "learner-text" not in html and "/session/actions/retry" not in html          # no composer, no retry control
        import re
        visible = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))                          # what the learner can actually read
        for hidden in ("JUDGE_REPAIR_LIMIT", "REPAIR", "CONTINUE", "Judge", "exception", "Traceback", "guidance"):
            assert hidden not in visible, hidden
    finally:
        base._close_db(db)


# ----------------------------------------------------------------------------------------------- doubt reviews (NOT paused)
DOUBT = "why do we count the ones?"


def doubt_room(db, decisions):
    """Move 1 is approved by the Judge, then the learner asks a doubt whose reviews follow `decisions`."""
    room, llm = make(db, ["ADVANCE"] + list(decisions))
    run_first_tutor_turn(db, room)
    assert room.status() == "APPROVED_AWAITING_NEXT"
    asyncio.run(room.ai.execute(db, room.ai.reserve_tutor(db, room.sid, learner_text=DOUBT, commit=True)))
    db.expire_all()
    return room, llm


def test_doubt_review_six_continues_do_not_pause_and_stay_bounded_with_strict_alternation():
    db = base._db()
    try:
        room, llm = doubt_room(db, ["CONTINUE"] * 10)
        p = progress(db, room.sid)
        # No new exception: the subsection stays ACTIVE and the already-approved move keeps its credit.
        assert exception_events(db, room.sid) == [] and p.status == "ACTIVE" and p.delivery_exception is None
        assert set(p.move_evidence) == {"C1.1-P1-M01"}
        assert room.status() == "RESPONDING_TO_DOUBT"                                       # the doubt interaction is still open
        # Existing bounded behaviour: six doubt reviews, then the seventh doubt reply is published without a further review.
        assert (llm.tutor_calls, llm.judge_calls) == (8, 7)
        purposes = [c.purpose for c in db.scalars(select(LLMCall).order_by(LLMCall.started_at)).all()]
        assert purposes == ["TUTOR", "CONVERSATION_JUDGE"] * 7 + ["TUTOR"]                   # strict alternation, never two in a row
        rows = db.scalars(select(Message).order_by(Message.sequence_no)).all()
        assert [m.content_text for m in rows if m.role == "LEARNER"] == [DOUBT]
        assert sum(1 for m in rows if m.role == "TUTOR" and (m.instructional_trace or {}).get("pilot_response_mode") == "DOUBT") == 7
        # What the learner sees: not paused, composer available.
        view = T._app(db, room).view(room.sid)
        html = T._render(view)
        assert view["delivery_exception"] is False and "Teaching is paused" not in html and "learner-text" in html
    finally:
        base._close_db(db)


def test_after_six_doubt_continues_the_learner_can_keep_talking_and_a_later_advance_approves_normally():
    db = base._db()
    try:
        room, llm = doubt_room(db, ["CONTINUE"] * 6 + ["ADVANCE"])        # the 7th Judge review (after a new learner turn) approves
        credited = set(progress(db, room.sid).move_evidence)
        assert exception_events(db, room.sid) == [] and room.status() == "RESPONDING_TO_DOUBT"
        # The learner continues the same doubt interaction (the original C1 flow): a new turn resets the repair counter.
        asyncio.run(room.ai.execute(db, room.ai.reserve_tutor(db, room.sid, learner_text="but why does it matter?", commit=True)))
        db.expire_all()
        assert room.status() == "APPROVED_AWAITING_NEXT" and exception_events(db, room.sid) == []
        assert set(progress(db, room.sid).move_evidence) == credited == {"C1.1-P1-M01"}      # credit neither lost nor added
        assert [m.content_text for m in db.scalars(select(Message).where(Message.role == "LEARNER").order_by(Message.sequence_no)).all()] \
            == [DOUBT, "but why does it matter?"]
        purposes = [c.purpose for c in db.scalars(select(LLMCall).order_by(LLMCall.started_at)).all()]
        # Role separation holds across the whole session: a Judge only ever reviews the Tutor call right before it, and Judges are
        # never adjacent. (Two Tutor calls may touch only across a new learner turn, after the unreviewed final doubt reply.)
        assert all(purposes[i - 1] == "TUTOR" for i, name in enumerate(purposes) if name == "CONVERSATION_JUDGE")
        assert purposes[0] == "TUTOR" and "CONVERSATION_JUDGE" not in [a for a, b in zip(purposes, purposes[1:]) if a == b]
        # ... and the learner can still move on: Next is available and advances to the following move.
        room.next()
        assert room.index() == 1                                                                # advanced to C1.1-P1-M02
    finally:
        base._close_db(db)


def test_doubt_review_below_the_limit_is_unchanged():
    db = base._db()
    try:
        room, llm = doubt_room(db, ["CONTINUE"] * 5 + ["ADVANCE"])
        assert exception_events(db, room.sid) == [] and progress(db, room.sid).status == "ACTIVE"
        assert room.status() == "APPROVED_AWAITING_NEXT" and (llm.tutor_calls, llm.judge_calls) == (7, 7)
    finally:
        base._close_db(db)


# ----------------------------------------------------------------------------------------------- PostgreSQL
@pytest.mark.skipif(not os.environ.get("EKAGRA_STAGE3_DATABASE_URL"),
                    reason="set EKAGRA_STAGE3_DATABASE_URL (disposable, migrated PostgreSQL) for the PostgreSQL run")
def test_repair_limit_hold_on_postgresql():
    import test_controlled_c11_pilot_contract as pilot
    from solo_harness.db.engine import make_session_factory
    from solo_harness.runtime.ai import AIExecutionRuntime

    class Client(pilot._ControlledPilotClient):
        def __init__(self):
            self.judge_calls = self.tutor_calls = 0

        async def send(self, prepared):
            role = prepared.request.logical_role
            self.tutor_calls += role == "TUTOR"
            if role == "CONVERSATION_JUDGE":
                self.judge_calls += 1
                payload = {"decision": "CONTINUE", "guidance": "Please add the missing relationship."}
                return RawLLMResponse(None, 200, json.dumps(payload), {"choices": [{"message": {"parsed": payload}}]},
                                      payload, "stop", False, {}, 1)
            return await super().send(prepared)

    with make_session_factory(os.environ["EKAGRA_STAGE3_DATABASE_URL"])() as db:
        runtime, sid = pilot._controlled_runtime(db, "P1")
        client = Client()
        ai = AIExecutionRuntime(runtime, client, pilot._pilot_settings())
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, sid, commit=True)))
        db.expire_all()
        p = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == sid,
                                                       SubsectionProgress.subsection_id == "C1.1"))
        assert p.status == "DELIVERY_EXCEPTION" and p.delivery_exception["reason"] == "JUDGE_REPAIR_LIMIT_EXHAUSTED"
        assert (client.tutor_calls, client.judge_calls) == (6, 6)
        events = [e for e in db.scalars(select(ProtocolEvent).where(ProtocolEvent.session_id == sid)).all()
                  if e.event_type == "V051_SUBSECTION_DELIVERY_EXCEPTION"]
        assert len(events) == 1
        assert len(db.scalars(select(Message).where(Message.role == "TUTOR", Message.attempt_id == p.attempt_id)).all()) == 6
        with pytest.raises(ValueError):
            ai.reserve_tutor(db, sid, learner_text="more please", commit=True)
        assert db.get(Session, sid).phase == "INTERVENTION_ACTIVE"


@pytest.mark.skipif(not os.environ.get("EKAGRA_STAGE3_DATABASE_URL"),
                    reason="set EKAGRA_STAGE3_DATABASE_URL (disposable, migrated PostgreSQL) for the PostgreSQL run")
def test_doubt_review_is_not_paused_and_the_learner_can_continue_on_postgresql():
    import test_controlled_c11_pilot_contract as pilot
    from solo_harness.db.engine import make_session_factory
    from solo_harness.runtime.ai import AIExecutionRuntime
    from solo_harness.runtime.controlled_executor import state as controlled_state

    class Client(pilot._ControlledPilotClient):
        def __init__(self):
            self.decisions, self.judge_calls, self.tutor_calls = ["ADVANCE"] + ["CONTINUE"] * 6, 0, 0   # then ADVANCE (default)

        async def send(self, prepared):
            role = prepared.request.logical_role
            self.tutor_calls += role == "TUTOR"
            if role == "CONVERSATION_JUDGE":
                self.judge_calls += 1
                payload = {"decision": self.decisions.pop(0) if self.decisions else "ADVANCE", "guidance": "Please add the missing relationship."}
                return RawLLMResponse(None, 200, json.dumps(payload), {"choices": [{"message": {"parsed": payload}}]},
                                      payload, "stop", False, {}, 1)
            return await super().send(prepared)

    with make_session_factory(os.environ["EKAGRA_STAGE3_DATABASE_URL"])() as db:
        runtime, sid = pilot._controlled_runtime(db, "P1")
        client = Client()
        ai = AIExecutionRuntime(runtime, client, pilot._pilot_settings())

        def c11():
            db.expire_all()
            return db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == sid, SubsectionProgress.subsection_id == "C1.1"))

        asyncio.run(ai.execute(db, ai.reserve_tutor(db, sid, commit=True)))                       # move 1 approved
        assert controlled_state(c11())["status"] == "APPROVED_AWAITING_NEXT"
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, sid, learner_text=DOUBT, commit=True)))   # six CONTINUEs on the doubt
        p = c11()
        events = [e for e in db.scalars(select(ProtocolEvent).where(ProtocolEvent.session_id == sid)).all()
                  if e.event_type == "V051_SUBSECTION_DELIVERY_EXCEPTION"]
        assert events == [] and p.status == "ACTIVE" and controlled_state(p)["status"] == "RESPONDING_TO_DOUBT"
        assert (client.tutor_calls, client.judge_calls) == (8, 7)
        assert set(p.move_evidence) == {"C1.1-P1-M01"}
        # The learner keeps talking; the next review (default ADVANCE) approves the doubt answer normally.
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, sid, learner_text="but why does it matter?", commit=True)))
        p = c11()
        assert controlled_state(p)["status"] == "APPROVED_AWAITING_NEXT" and p.status == "ACTIVE" and set(p.move_evidence) == {"C1.1-P1-M01"}
