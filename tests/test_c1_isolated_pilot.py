import asyncio
import json
from types import SimpleNamespace

import pytest
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from sqlalchemy import select

from solo_harness.runtime import controlled_c1_isolated_pilot as pilot
from solo_harness.studies.controlled_c1 import c1_instance, contract


def test_all_approved_moves_build_scoped_prompts_and_visuals():
    template = Environment(loader=FileSystemLoader("src/solo_harness/templates"),
                           undefined=StrictUndefined).get_template("partials/session/controlled_c11_visual.html")
    seen = set()
    for subsection, block in contract()["subsections"].items():
        for pedagogy, moves in block["moves_by_pedagogy"].items():
            instance = c1_instance(subsection, pedagogy)
            for index, move in enumerate(moves):
                seen.add(move["id"])
                tutor = pilot.tutor_prompt(None, {}, [], None, instance, move, index)
                judge = pilot.judge_prompt(None, {}, [], instance, move, index, False, {})
                assert "exact_delivery" not in tutor and "exact_delivery" not in judge
                payload = json.loads(tutor.split("[ISOLATED_C1_TUTOR_CONTEXT]\n")[1].split("\n[OUTPUT_SCHEMA]")[0])
                assert payload["active_move"]["response_policy"] == move["learner_response_policy"]
                assert bool(payload["active_move"]["stage"]) == (move["learner_response_policy"] == "guided")
                for stage in ("prompt", "complete"):
                    visual = pilot.visual_descriptor(move, instance, stage)
                    if visual:
                        assert 'data-controlled-c1-visual' in template.render(item={"visual": visual})
    assert len(seen) == len(pilot.overlay()) == 52


def test_guided_sequence_and_override_are_pilot_scoped():
    assert pilot.guided_delivery_stage("QUESTION", 0, False, False) == "QUESTION"
    assert pilot.guided_delivery_stage("QUESTION", 0, True, False) == "HINT_1"
    assert pilot.guided_delivery_stage("HINT_1", 1, True, False) == "HINT_2"
    assert pilot.guided_delivery_stage("HINT_2", 2, True, True) == "FINAL"
    with pytest.raises(pilot.C1GuidedFinalInconsistent):
        pilot.guided_delivery_stage("HINT_2", 2, True, False)
    moves = contract()["subsections"]["C1.4"]["moves_by_pedagogy"]["P3"]
    instance = c1_instance("C1.4", "P3")
    assert pilot.visual_descriptor(moves[0], instance, "complete") is None
    assert pilot.visual_descriptor(moves[1], instance, "complete")["mode"] == "sender_both"


def test_all_guided_prompts_use_adaptive_hint_policy_only_when_available():  # CHANGED
    for section in contract()["subsections"].values():
        for moves in section["moves_by_pedagogy"].values():
            for index, move in enumerate(moves):
                if move["learner_response_policy"] != "guided":
                    continue
                for stage, count, reply, expected in (("QUESTION", 0, False, None),
                                                      ("QUESTION", 0, True, "hint_1"),
                                                      ("HINT_1", 1, True, "hint_2"),
                                                      ("HINT_2", 2, True, None)):
                    text = pilot.tutor_prompt(None, {}, [], None, None, move, index, p2_stage=stage,
                                              p2_hint_count=count, has_learner_reply=reply)
                    data = json.loads(text.split("[ISOLATED_C1_TUTOR_CONTEXT]\n")[1].split("\n[OUTPUT_SCHEMA]")[0])
                    assert "authored_hint_if_needed" not in data["active_move"]  # CHANGED
                    assert (pilot.P2_ADAPTIVE_TUTOR_RULES in text) == bool(expected)  # CHANGED
                    assert (pilot.P2_TUTOR_RULES in text) == (not expected)  # CHANGED
                    if count == 2:
                        assert data["active_move"]["final_explanation_required"]


def test_c1_rewrite_rejects_readiness_change():
    from solo_harness.runtime.ai import (AIExecutionRuntime, C1WordRewriteInconsistent,
        CanonicalMessage, LLMRequest, PreparedLLMRequest, RawLLMResponse)
    import uuid
    class Client:
        def prepare(self, request):
            return PreparedLLMRequest(request, {}, "{}", {})
        async def send(self, prepared):
            value = {"learner_message": "Short answer.", "ready_for_judge": True}
            return RawLLMResponse(None, 200, json.dumps(value), {}, value, "stop", False, {}, 1)
    request = LLMRequest("TUTOR", uuid.uuid4(), uuid.uuid4(), 0, "p", "m",
                         (CanonicalMessage(role="system", content="test"),), "s", "1", {}, {}, 10, {})
    first = {"learner_message": "word " * 50, "ready_for_judge": False}
    raw = RawLLMResponse(None, 200, json.dumps(first), {}, first, "stop", False, {}, 1)
    audit = {"c1_isolated_pilot_version": pilot.PILOT_VERSION, "pilot_response_mode": "MOVE",
             "subsection_id": "C1.1", "pedagogy_id": "P2", "pilot_move_index": 1,
             "c1_guided_stage": "QUESTION", "c1_guided_hint_count": 0, "c1_guided_has_learner_reply": True}
    with pytest.raises(C1WordRewriteInconsistent):
        asyncio.run(AIExecutionRuntime(None, Client(), None)._enforce_c1_word_cap(request, raw, audit))


def test_guided_sqlite_lifecycle_preserves_question_and_final_visuals():
    from test_unified_c1_c4_sqlite_runtime import SCIENTIFIC, _close_db, _db, _settings
    from solo_harness.db.models import LLMCall, Message, SubsectionProgress
    from solo_harness.runtime.ai import AIExecutionRuntime, PreparedLLMRequest, RawLLMResponse
    from solo_harness.runtime.engine import SessionRuntime
    from solo_harness.studies.activation import activate
    from solo_harness.studies.scientific_v051 import load_scientific_v051
    from solo_harness.studies.v051_native_compiler import compile_v051

    class Client:
        def __init__(self):
            self.responses = iter([
                {"learner_message": "Which has several bits: 1 or 110?", "ready_for_judge": False},
                {"learner_message": "Count the individual symbols.", "ready_for_judge": False},
                {"learner_message": "Look at both examples.", "ready_for_judge": False},
                {"learner_message": "One is one bit; 110 contains three bits.", "ready_for_judge": True},
                {"decision": "ADVANCE", "guidance": "Complete."},
                {"learner_message": "Each symbol is one bit.", "ready_for_judge": True},
                {"decision": "ADVANCE", "guidance": "Doubt answered."},
            ])

        def prepare(self, request):
            return PreparedLLMRequest(request, {}, "{}", {})

        async def send(self, prepared):
            payload = next(self.responses)
            return RawLLMResponse(None, 200, json.dumps(payload), {}, payload, "stop", False, {}, 1)

    db = _db()
    try:
        compiled = compile_v051(load_scientific_v051(SCIENTIFIC))
        version = activate(db, compiled, make_active=True, allow_unified_candidate=True)
        runtime = SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
        session = runtime.create_v051_internal_test_session(db, version.id, unified_controlled_study=True,
                  starting_transition_id="C1", initial_pedagogy_id="P2", c1_isolated_pilot=True)
        progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id,
                                                               SubsectionProgress.subsection_id == "C1.1"))
        controlled = dict(progress.instructional_state["controlled_c11"])
        controlled["move_index"] = 1
        progress.instructional_state = {**progress.instructional_state, "controlled_c11": controlled}
        db.commit()
        ai = AIExecutionRuntime(runtime, Client(), _settings())
        for learner in (None, "I do not know", "Still unsure", "Tell me"):
            call = ai.reserve_tutor(db, session.id, learner_text=learner)
            asyncio.run(ai.execute(db, call))
        db.refresh(progress)
        assert progress.instructional_state["controlled_c11"]["status"] == "APPROVED_AWAITING_NEXT"
        rows = db.scalars(select(Message).where(Message.attempt_id == session.current_attempt_id,
                                                Message.role == "TUTOR").order_by(Message.sequence_no)).all()
        assert [m.instructional_trace["c1_guided_stage"] for m in rows] == ["QUESTION", "HINT_1", "HINT_2", "FINAL"]
        assert [m.instructional_trace["pilot_visual"]["stage"] for m in rows if "pilot_visual" in m.instructional_trace] == ["prompt", "complete"]
        assert db.scalar(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE")) is not None
        call = ai.reserve_tutor(db, session.id, learner_text="Why is each symbol a bit?")
        asyncio.run(ai.execute(db, call))
        db.refresh(progress)
        state = progress.instructional_state["controlled_c11"]
        assert state["status"] == "APPROVED_AWAITING_NEXT" and state["move_index"] == 1
        rows = db.scalars(select(Message).where(Message.attempt_id == session.current_attempt_id,
                                                Message.role == "TUTOR").order_by(Message.sequence_no)).all()
        assert "pilot_visual" not in rows[-1].instructional_trace
        assert runtime.continue_controlled_c11_move(db, session.id, state["approval_version"])["id"] == "C1.1-P2-M03"
    finally:
        _close_db(db)
