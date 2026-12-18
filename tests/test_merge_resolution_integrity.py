"""Regression tests for the C1/C2/C3/C4 merge resolution (integration/c1-c3 + origin/main).

They pin the four architectural incompatibilities found in the merge audit:
  1. ``project_move_visuals`` must not collapse the separate complete-visual messages of the isolated pilots.
  2. The isolated C1 pilot and the C1 conversation context are mutually exclusive.
  3. Master Console never receives the C1 conversation context (audited design decision, not an omission).
  4. Audit metadata must describe what was actually sent / shown.
"""
import asyncio
import copy
import inspect
import json
from types import SimpleNamespace as NS

import pytest
from sqlalchemy import select

from solo_harness.web import project_move_visuals


# ---------------------------------------------------------------- visual projection (pure)

def msg(seq, role="TUTOR", move=None, visual=None, **trace_extra):
    trace = dict(trace_extra)
    if move:
        trace["pilot_move_id"] = move
    if visual:
        trace["pilot_visual"] = visual
    return NS(sequence_no=seq, role=role, instructional_trace=trace)


def vis(stage, component="bit_grid", **extra):
    return {"component": component, "mode": "m", "stage": stage, **extra}


def test_legacy_c1_visuals_still_collapse_to_one_card_at_the_first_message():
    msgs = [msg(1, move="A", visual=vis("prompt")), msg(2, "LEARNER"), msg(3, move="A", visual=vis("complete"))]
    before = copy.deepcopy([m.instructional_trace for m in msgs])
    assert project_move_visuals(msgs) == {1: vis("complete")}
    assert [m.instructional_trace for m in msgs] == before          # persisted audit traces are never altered


@pytest.mark.parametrize("marker,value", [
    ("c1_isolated_pilot_version", "C1_ISOLATED_PROMPT_SEPARATION_V1"),
    ("c2_isolated_pilot_version", "C2_ISOLATED_PROMPT_SEPARATION_V1"),
    ("c3_isolated_pilot_version", "C3_ISOLATED_PROMPT_SEPARATION_V1"),
    ("c4_isolated_pilot_version", "C4_ISOLATED_PROMPT_SEPARATION_V1"),
])
def test_isolated_pilot_visuals_stay_on_their_own_messages(marker, value):
    prompt = vis("prompt", **{marker.split("_")[0] + "_isolated_pilot": True})
    complete = vis("complete", **{marker.split("_")[0] + "_isolated_pilot": True})
    msgs = [msg(1, move="A", visual=prompt, **{marker: value}), msg(2, "LEARNER"),
            msg(3, move="A", visual=complete, **{marker: value})]
    before = copy.deepcopy([m.instructional_trace for m in msgs])
    shown = project_move_visuals(msgs)
    assert shown == {1: prompt, 3: complete}                        # nothing collapsed, nothing moved
    assert shown[1]["stage"] == "prompt" and shown[3]["stage"] == "complete"
    assert [m.instructional_trace for m in msgs] == before


def test_c3_final_visual_remains_visible_via_the_guided_stage_marker():
    # The C3 pilot persists only ``c3_guided_stage`` on its Tutor trace (no c3_isolated_pilot_version key).
    msgs = [msg(1, move="M", visual=vis("prompt", "parity_grid"), c3_guided_stage="QUESTION"),
            msg(2, "LEARNER"),
            msg(3, move="M", visual=vis("complete", "parity_grid"), c3_guided_stage="FINAL", ready_for_judge=True)]
    shown = project_move_visuals(msgs)
    assert shown == {1: vis("prompt", "parity_grid"), 3: vis("complete", "parity_grid")}


def test_pilot_and_legacy_messages_in_one_conversation_are_projected_independently():
    msgs = [msg(1, move="A", visual=vis("prompt")), msg(2, move="A", visual=vis("complete")),
            msg(3, move="B", visual=vis("prompt"), c2_isolated_pilot_version="V"),
            msg(4, move="B", visual=vis("complete"), c2_isolated_pilot_version="V")]
    assert project_move_visuals(msgs) == {1: vis("complete"), 3: vis("prompt"), 4: vis("complete")}


# ---------------------------------------------------------------- engine / snapshot (sqlite harness)

def _world():
    from test_unified_c1_c4_sqlite_runtime import SCIENTIFIC, _db
    from solo_harness.runtime.engine import SessionRuntime
    from solo_harness.studies.activation import activate
    from solo_harness.studies.scientific_v051 import load_scientific_v051
    from solo_harness.studies.v051_native_compiler import compile_v051
    db = _db()
    compiled = compile_v051(load_scientific_v051(SCIENTIFIC))
    version = activate(db, compiled, make_active=True, allow_unified_candidate=True)
    return db, version, SessionRuntime(SimpleNamespace_load(compiled))


def SimpleNamespace_load(compiled):
    return NS(load=lambda *_: compiled)


def test_isolated_c1_pilot_and_conversation_context_are_mutually_exclusive():
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.runtime.controlled_c1_prompt_context import SESSION_CONFIG_KEY
    db, version, runtime = _world()
    try:
        both = runtime.create_v051_internal_test_session(
            db, version.id, unified_controlled_study=True, starting_transition_id="C1", initial_pedagogy_id="P2",
            c1_isolated_pilot=True, c1_conversation_context=True).runtime_config_snapshot
        assert both["c1_isolated_pilot_version"] == "C1_ISOLATED_PROMPT_SEPARATION_V1"
        assert SESSION_CONFIG_KEY not in both                       # context is never recorded as active
        context_only = runtime.create_v051_internal_test_session(
            db, version.id, unified_controlled_study=True, initial_pedagogy_id="P2",
            c1_conversation_context=True).runtime_config_snapshot
        assert SESSION_CONFIG_KEY in context_only and context_only["c1_isolated_pilot_version"] is None
    finally:
        _close_db(db)


def test_context_exclusion_does_not_disable_other_pilots():
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.runtime.controlled_c1_prompt_context import SESSION_CONFIG_KEY
    db, version, runtime = _world()
    try:
        snap = runtime.create_v051_internal_test_session(
            db, version.id, unified_controlled_study=True, initial_pedagogy_id="P2",
            c1_isolated_pilot=True, c2_isolated_pilot=True, c3_isolated_pilot=True, c4_isolated_pilot=True,
            c1_conversation_context=True).runtime_config_snapshot
        assert snap["c1_isolated_pilot_version"] and snap["c2_isolated_pilot_version"]
        assert snap["c3_isolated_pilot_version"] and snap["c4_isolated_pilot_version"]
        assert SESSION_CONFIG_KEY not in snap
    finally:
        _close_db(db)


def test_engine_signature_is_the_union_of_both_branches():
    from solo_harness.runtime.engine import SessionRuntime
    params = inspect.signature(SessionRuntime.create_v051_internal_test_session).parameters
    for name in ("starting_transition_id", "direct_assessment", "c1_conversation_context", "c1_isolated_pilot",
                 "c2_isolated_pilot", "c3_isolated_pilot", "c4_isolated_pilot"):
        assert name in params, name


def test_master_console_never_passes_c1_conversation_context():
    """Audited decision: Master Console C1 sessions run without conversation context (not an accidental omission)."""
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.runtime.controlled_c1_prompt_context import SESSION_CONFIG_KEY
    from solo_harness.runtime.master_console import create_master_session
    assert "c1_conversation_context" not in inspect.signature(create_master_session).parameters
    db, version, runtime = _world()
    try:
        created = create_master_session(db, runtime, version.id, section="C1", pedagogy="P2", mode="teaching")
        assert SESSION_CONFIG_KEY not in created.runtime_config_snapshot
    finally:
        _close_db(db)


# ---------------------------------------------------------------- audit consistency (full pilot lifecycle)

class _Client:
    def __init__(self, payloads):
        self.responses = iter(payloads)

    def prepare(self, request):
        from solo_harness.runtime.ai import PreparedLLMRequest
        return PreparedLLMRequest(request, {}, "{}", {})

    async def send(self, prepared):
        from solo_harness.runtime.ai import RawLLMResponse
        payload = next(self.responses)
        return RawLLMResponse(None, 200, json.dumps(payload), {}, payload, "stop", False, {}, 1)


def test_isolated_c1_audit_has_no_context_revision_and_visuals_match_what_was_shown():
    from test_unified_c1_c4_sqlite_runtime import _close_db, _settings
    from solo_harness.db.models import LLMCall, Message, SubsectionProgress
    from solo_harness.runtime.ai import AIExecutionRuntime
    db, version, runtime = _world()
    try:
        session = runtime.create_v051_internal_test_session(
            db, version.id, unified_controlled_study=True, starting_transition_id="C1", initial_pedagogy_id="P2",
            c1_isolated_pilot=True, c1_conversation_context=True)
        progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id,
                                                               SubsectionProgress.subsection_id == "C1.1"))
        controlled = dict(progress.instructional_state["controlled_c11"])
        controlled["move_index"] = 1
        progress.instructional_state = {**progress.instructional_state, "controlled_c11": controlled}
        db.commit()
        client = _Client([
            {"learner_message": "Which has several bits: 1 or 110?", "ready_for_judge": False},
            {"learner_message": "Count the individual symbols.", "ready_for_judge": False},
            {"learner_message": "Look at both examples.", "ready_for_judge": False},
            {"learner_message": "One is one bit; 110 contains three bits.", "ready_for_judge": True},
            {"decision": "ADVANCE", "guidance": "Complete."},
        ])
        ai = AIExecutionRuntime(runtime, client, _settings())
        for learner in (None, "I do not know", "Still unsure", "Tell me"):
            asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id, learner_text=learner)))
        # Audit: the pilot is recorded, a conversation-context revision is NOT (none was sent).
        tutor_calls = db.scalars(select(LLMCall).where(LLMCall.purpose == "TUTOR")).all()
        assert tutor_calls
        for call in tutor_calls:
            audit = call.request_payload["audit"]
            assert audit["c1_isolated_pilot_version"] == "C1_ISOLATED_PROMPT_SEPARATION_V1"
            assert "c1_conversation_context_revision" not in audit
        # Shown: the prompt and complete visuals sit on two different persisted messages and both are rendered.
        rows = db.scalars(select(Message).where(Message.attempt_id == session.current_attempt_id,
                                                Message.role == "TUTOR").order_by(Message.sequence_no)).all()
        carriers = [m for m in rows if "pilot_visual" in m.instructional_trace]
        assert [m.instructional_trace["pilot_visual"]["stage"] for m in carriers] == ["prompt", "complete"]
        shown = project_move_visuals(rows)
        assert sorted(shown) == [m.sequence_no for m in carriers]
        for m in carriers:
            assert shown[m.sequence_no] is m.instructional_trace["pilot_visual"]
        db.refresh(progress)
        recorded = progress.instructional_state["controlled_c11"].get("c1_guided", {}).get("complete_visual_message_id")
        if recorded is not None:                                    # the pilot's own record points at the second carrier
            assert str(recorded) == str(carriers[1].id)
    finally:
        _close_db(db)
