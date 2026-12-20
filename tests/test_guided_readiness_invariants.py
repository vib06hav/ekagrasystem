"""Guided-move Judge-readiness invariants on the consolidated single-path runtime (C1-C4).

I1  a guided move reaches the Judge only after its FINAL delivery;
I2  that FINAL delivery follows a real learner reply (QUESTION with ready_for_judge=true is rejected);
I3  a Judge ADVANCE on a guided move needs a learner reply after the move's first Tutor message;
I4  at Judge application the reviewed Tutor trace must record the FINAL guided stage;
I5  a normal (non-guided) move is reviewed regardless of the Tutor flag (Judge-owned).

Drives the real runtime (reserve_tutor -> execute -> persist -> review) with a scripted client on the in-memory SQLite
harness. No provider, database server or service is involved.
"""
import asyncio
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from solo_harness.runtime import controlled_executor as executor

SHORT = "Here is one short idea."
SECTIONS = ["C1", "C2", "C3", "C4"]


class _Client:
    """Scripted Tutor outputs. Judge requests get `judge` (default HOLD) after running the optional `on_judge` hook."""

    def __init__(self, tutor_outputs, judge=None, on_judge=None):
        self.tutor = iter(tutor_outputs)
        self.judge = judge or {"decision": "HOLD", "guidance": "Scripted technical hold."}
        self.on_judge = on_judge

    def prepare(self, request):
        from solo_harness.runtime.ai import PreparedLLMRequest
        return PreparedLLMRequest(request, {}, "{}", {})

    async def send(self, prepared):
        from solo_harness.runtime.ai import RawLLMResponse
        if prepared.request.logical_role == "TUTOR":
            payload = next(self.tutor)
        else:
            if self.on_judge:
                self.on_judge()
            payload = self.judge
        return RawLLMResponse(None, 200, json.dumps(payload), {}, payload, "stop", False, {}, 1)


def _world():
    from test_unified_c1_c4_sqlite_runtime import SCIENTIFIC, _db
    from solo_harness.runtime.engine import SessionRuntime
    from solo_harness.studies.activation import activate
    from solo_harness.studies.scientific_v051 import load_scientific_v051
    from solo_harness.studies.v051_native_compiler import compile_v051
    db = _db()
    compiled = compile_v051(load_scientific_v051(SCIENTIFIC))
    version = activate(db, compiled, make_active=True, allow_unified_candidate=True)
    return db, version, SessionRuntime(SimpleNamespace(load=lambda *_: compiled))


def _start(db, version, runtime, section, pedagogy, *, guided):
    """Fresh session positioned on the first guided (or first non-guided) move of the section's first subsection."""
    from solo_harness.db.models import SubsectionProgress
    session = runtime.create_v051_internal_test_session(
        db, version.id, starting_transition_id=section, initial_pedagogy_id=pedagogy)
    progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id,
                                                           SubsectionProgress.subsection_id == f"{section}.1"))
    moves = executor.moves(progress)
    index = next(i for i, m in enumerate(moves) if (m["learner_response_policy"] == "guided") == guided)
    key = executor.state_key(progress)
    record = dict(progress.instructional_state[key])
    record["move_index"] = index
    progress.instructional_state = {**progress.instructional_state, key: record}
    db.commit()
    return session, moves[index]


def _ai(runtime, client):
    from solo_harness.runtime.ai import AIExecutionRuntime
    from test_unified_c1_c4_sqlite_runtime import _settings
    return AIExecutionRuntime(runtime, client, _settings())


def _drive(db, runtime, session, steps, **client_kwargs):
    """steps: (learner_text_or_None, tutor_output). Returns Judge calls the runtime reserved after each step."""
    from solo_harness.db.models import LLMCall
    ai = _ai(runtime, _Client([out for _, out in steps], **client_kwargs))
    seen, counts = 0, []
    for learner, _ in steps:
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id, learner_text=learner)))
        total = len(db.scalars(select(LLMCall).where(LLMCall.session_id == session.id,
                                                      LLMCall.purpose == "CONVERSATION_JUDGE")).all())
        counts.append(total - seen)
        seen = total
    return counts


def _out(ready, text=SHORT):
    return {"learner_message": text, "ready_for_judge": ready}


@pytest.mark.parametrize("section", SECTIONS)
def test_normal_moves_are_judge_owned_not_tutor_readiness_gated(section):                      # I5
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        session, move = _start(db, version, runtime, section, "P1", guided=False)
        assert move["learner_response_policy"] != "guided"
        assert _drive(db, runtime, session, [(None, _out(False))]) == [1]
    finally:
        _close_db(db)


@pytest.mark.parametrize("section", SECTIONS)
def test_guided_moves_are_reviewed_at_final_only(section):                                      # I1
    """question (no reply) -> hint (reply, not ready) -> final (reply, ready): the Judge is reserved only at FINAL."""
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall, Message
    db, version, runtime = _world()
    try:
        session, move = _start(db, version, runtime, section, "P2", guided=True)
        assert move["learner_response_policy"] == "guided"
        assert _drive(db, runtime, session, [(None, _out(False)), ("not sure", _out(False)), ("a try", _out(True))]) == [0, 0, 1]
        prefix = section.lower()
        stages = [m.instructional_trace[f"{prefix}_guided_stage"]
                  for m in db.scalars(select(Message).where(Message.role == "TUTOR").order_by(Message.sequence_no)).all()]
        assert stages == ["QUESTION", "HINT_1", "FINAL"]
        for call in db.scalars(select(LLMCall).where(LLMCall.purpose == "TUTOR")).all():
            assert call.request_payload["audit"][f"{prefix}_isolated_pilot_version"]
    finally:
        _close_db(db)


@pytest.mark.parametrize("section", SECTIONS)
def test_question_stage_cannot_declare_readiness(section):                                      # I2
    """A premature ready_for_judge on the opening question is rejected: nothing is persisted and no Judge is reserved."""
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import Message
    db, version, runtime = _world()
    try:
        session, _ = _start(db, version, runtime, section, "P2", guided=True)
        assert _drive(db, runtime, session, [(None, _out(True))]) == [0]
        assert db.scalar(select(Message).where(Message.role == "TUTOR")) is None
    finally:
        _close_db(db)


def _reach_final_with_hook(section, on_judge_factory, judge):
    from solo_harness.db.models import LLMCall
    db, version, runtime = _world()
    session, move = _start(db, version, runtime, section, "P2", guided=True)
    steps = [(None, _out(False)), ("not sure", _out(False)), ("a try", _out(True))]
    counts = _drive(db, runtime, session, steps, judge=judge, on_judge=on_judge_factory(db))
    judge_call = db.scalar(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE"))
    return db, session, counts, judge_call


@pytest.mark.parametrize("section", SECTIONS)
def test_judge_application_rejects_a_guided_review_whose_tutor_trace_is_not_final(section):    # I4
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import Message
    prefix = section.lower()

    def factory(db):
        def corrupt():                                    # the reviewed turn is later found to be a non-FINAL stage
            message = db.scalars(select(Message).where(Message.role == "TUTOR").order_by(Message.sequence_no.desc())).first()
            message.instructional_trace = {**message.instructional_trace, f"{prefix}_guided_stage": "HINT_2"}
            db.flush()
        return corrupt
    db, session, counts, judge = _reach_final_with_hook(section, factory, {"decision": "ADVANCE", "guidance": "Done."})
    try:
        assert counts == [0, 0, 1]
        assert judge.status == "INVALID_OUTPUT" and "FINAL guided delivery" in judge.error_message
        from solo_harness.db.models import SubsectionProgress
        progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id,
                                                               SubsectionProgress.subsection_id == f"{section}.1"))
        assert executor.state(progress)["status"] != "APPROVED_AWAITING_NEXT"
        assert not (progress.move_evidence or {})
    finally:
        _close_db(db)


@pytest.mark.parametrize("section", SECTIONS)
def test_judge_application_accepts_a_genuine_final_guided_review(section):                     # I1 + I4 positive control
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, session, counts, judge = _reach_final_with_hook(
        section, lambda db: (lambda: None), {"decision": "ADVANCE", "guidance": "Done."})
    try:
        assert counts == [0, 0, 1] and judge.status == "SUCCEEDED"
        from solo_harness.db.models import SubsectionProgress
        progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id,
                                                               SubsectionProgress.subsection_id == f"{section}.1"))
        assert executor.state(progress)["status"] == "APPROVED_AWAITING_NEXT"
    finally:
        _close_db(db)


@pytest.mark.parametrize("section", SECTIONS)
def test_judge_advance_on_a_guided_move_needs_a_learner_reply_after_the_first_tutor_message(section):   # I3
    """Upstream's learner-reply check is preserved: with the learner replies removed, ADVANCE is refused."""
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import Message

    def factory(db):
        def drop_replies():
            for row in db.scalars(select(Message).where(Message.role == "LEARNER")).all():
                row.role = "SYSTEM_NOTE_REMOVED"
            db.flush()
        return drop_replies
    db, session, counts, judge = _reach_final_with_hook(section, factory, {"decision": "ADVANCE", "guidance": "Done."})
    try:
        assert judge.status == "INVALID_OUTPUT" and judge.status != "SUCCEEDED"
    finally:
        _close_db(db)
