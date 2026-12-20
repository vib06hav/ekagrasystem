"""Regression: the legacy (non-pilot) C1 guided-move Judge-review gate, and the isolated pilots that must not share it.

A legacy guided C1 move reaches the Conversation Judge only when the Tutor flagged ``ready_for_judge`` AND a real learner
reply followed the Tutor's first message for that move. The tests drive the real runtime (reserve_tutor -> execute ->
persist -> review decision) with a scripted client on the in-memory SQLite harness and count the Judge calls that the
runtime itself reserved. No provider, database server or service is involved.
"""
import asyncio
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from solo_harness.runtime import controlled_executor as executor

SHORT = "Here is one short idea."


class _Client:
    """Scripted Tutor outputs; every Judge request is answered HOLD so a review never triggers follow-up Tutor calls."""

    def __init__(self, tutor_outputs):
        self.tutor = iter(tutor_outputs)

    def prepare(self, request):
        from solo_harness.runtime.ai import PreparedLLMRequest
        return PreparedLLMRequest(request, {}, "{}", {})

    async def send(self, prepared):
        from solo_harness.runtime.ai import RawLLMResponse
        payload = (next(self.tutor) if prepared.request.logical_role == "TUTOR"
                   else {"decision": "HOLD", "guidance": "Scripted technical hold."})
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


def _start(db, version, runtime, section, pedagogy, *, guided, **flags):
    """Create a fresh session positioned on the first guided move (or the first move) of the section's first subsection."""
    from solo_harness.db.models import SubsectionProgress
    session = runtime.create_v051_internal_test_session(
        db, version.id, unified_controlled_study=True, starting_transition_id=section,
        initial_pedagogy_id=pedagogy, **flags)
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


def _drive(db, runtime, session, steps):
    """steps: (learner_text_or_None, tutor_output); returns the Judge calls the runtime reserved after each step."""
    from solo_harness.db.models import LLMCall
    from solo_harness.runtime.ai import AIExecutionRuntime
    from test_unified_c1_c4_sqlite_runtime import _settings
    ai = AIExecutionRuntime(runtime, _Client([out for _, out in steps]), _settings())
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


# ------------------------------------------------------------------------- legacy C1 (no pilot): the gate
# Revisions: None = flag-off V3.2 prompt; the three context revisions must not change the gate.
def _revisions():
    from solo_harness.runtime.controlled_c1_prompt_context import (
        CONVERSATION_CONTEXT_REVISION, CONVERSATION_CONTEXT_REVISION_V2, CONVERSATION_CONTEXT_REVISION_V3)
    return [None, CONVERSATION_CONTEXT_REVISION, CONVERSATION_CONTEXT_REVISION_V2, CONVERSATION_CONTEXT_REVISION_V3]


@pytest.mark.parametrize("revision", _revisions(), ids=["no-context", "V1", "V2", "V3"])
@pytest.mark.parametrize("name,steps,expected", [
    ("not ready + learner reply -> no review", [(None, _out(False)), ("I think so", _out(False))], [0, 0]),
    ("ready + no learner reply -> no review", [(None, _out(True))], [0]),
    ("ready + real learner reply -> review", [(None, _out(False)), ("I think so", _out(True))], [0, 1]),
    ("premature ready, then not-ready reply -> no review", [(None, _out(True)), ("I think so", _out(False))], [0, 0]),
    ("premature ready, then ready reply -> review only on the reply", [(None, _out(True)), ("I think so", _out(True))], [0, 1]),
], ids=lambda v: v if isinstance(v, str) else None)
def test_legacy_guided_c1_review_requires_tutor_readiness_and_a_real_learner_reply(name, steps, expected, revision):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall
    from solo_harness.runtime.controlled_c1_prompt_context import SESSION_CONFIG_KEY
    db, version, runtime = _world()
    try:
        session, move = _start(db, version, runtime, "C1", "P2", guided=True)
        assert move["learner_response_policy"] == "guided"
        if revision:                                        # a session created under that context revision
            session.runtime_config_snapshot = {**session.runtime_config_snapshot, SESSION_CONFIG_KEY: revision}
            db.commit()
        assert _drive(db, runtime, session, steps) == expected, name
        # The prompt path is audited as it really was: the legacy path carries no isolated version, and a context
        # revision is stamped only for a session that actually carries one.
        for call in db.scalars(select(LLMCall).where(LLMCall.purpose == "TUTOR")).all():
            audit = call.request_payload["audit"]
            assert not any(audit.get(f"c{n}_isolated_pilot_version") for n in (1, 2, 3, 4))
            assert audit.get("c1_conversation_context_revision") == revision
    finally:
        _close_db(db)


def test_legacy_non_guided_c1_move_is_not_blocked_by_the_learner_reply_rule():
    """The extra learner-reply requirement is specific to GUIDED moves: a model/explain move keeps readiness-only review."""
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        session, move = _start(db, version, runtime, "C1", "P1", guided=False)
        assert move["learner_response_policy"] != "guided"
        assert _drive(db, runtime, session, [(None, _out(True))]) == [1]
    finally:
        _close_db(db)


# ------------------------------------------------------------------- isolated pilots: not under the legacy gate
PILOTS = [("C1", {"c1_isolated_pilot": True}), ("C2", {"c2_isolated_pilot": True}),
          ("C3", {"c3_isolated_pilot": True}), ("C4", {"c4_isolated_pilot": True})]


@pytest.mark.parametrize("section,flags", PILOTS, ids=[p[0] for p in PILOTS])
def test_isolated_pilot_normal_moves_are_judge_owned_not_tutor_readiness_gated(section, flags):
    """A pilot's non-guided move is reviewed even when the Tutor did not flag readiness (legacy would not review)."""
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        session, move = _start(db, version, runtime, section, "P1", guided=False, **flags)
        assert _drive(db, runtime, session, [(None, _out(False))]) == [1]
    finally:
        _close_db(db)
    db, version, runtime = _world()
    try:                                                    # contrast: the same input without the pilot is not reviewed
        session, move = _start(db, version, runtime, section, "P1", guided=False)
        assert _drive(db, runtime, session, [(None, _out(False))]) == [0]
    finally:
        _close_db(db)


@pytest.mark.parametrize("section,flags", PILOTS, ids=[p[0] for p in PILOTS])
def test_isolated_pilot_guided_moves_keep_their_own_stage_rules(section, flags):
    """Pilot guided moves review at FINAL only: no review on the question, none on a hint, review when FINAL is reached."""
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall
    db, version, runtime = _world()
    try:
        session, move = _start(db, version, runtime, section, "P2", guided=True, **flags)
        # question (no reply) -> hint (reply, not ready) -> final (reply, ready)
        counts = _drive(db, runtime, session, [(None, _out(False)), ("not sure", _out(False)), ("a try", _out(True))])
        assert counts == [0, 0, 1]
        for call in db.scalars(select(LLMCall).where(LLMCall.purpose == "TUTOR")).all():
            assert call.request_payload["audit"][f"c{section[1]}_isolated_pilot_version"]
    finally:
        _close_db(db)
