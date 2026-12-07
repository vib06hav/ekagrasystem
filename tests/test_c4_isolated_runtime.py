import asyncio
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from solo_harness.db.models import LLMCall, Message, SubsectionProgress
from solo_harness.runtime import controlled_executor as controlled
from solo_harness.runtime.ai import AIExecutionRuntime, PreparedLLMRequest, RawLLMResponse
from solo_harness.runtime.engine import SessionRuntime
from solo_harness.studies.activation import activate
from solo_harness.studies.controlled_c4 import c4_instance, contract, contract_hash
from solo_harness.studies.scientific_v051 import load_scientific_v051
from solo_harness.studies.v051_native_compiler import compile_v051
from test_unified_c1_c4_sqlite_runtime import SCIENTIFIC, _close_db, _db, _settings


class Client:
    def __init__(self, responses):
        self.responses = iter(responses)

    def prepare(self, request):
        return PreparedLLMRequest(request, {}, "{}", {})

    async def send(self, prepared):
        payload = next(self.responses)
        return RawLLMResponse(None, 200, json.dumps(payload), {}, payload, "stop", False, {}, 1)


def test_pinned_c4_source_rejects_overlay_mismatch_and_legacy_instance():
    from solo_harness.runtime.controlled_c4_isolated_pilot import visual_descriptor
    from solo_harness.studies.controlled_c4 import ControlledC4Error
    state = controlled.initial_state("C4.3", unified=True, c4_isolated=True)
    progress = SimpleNamespace(subsection_id="C4.3", pedagogy_id="P2", instructional_state=state,
                               required_move_ids=[m["id"] for m in contract()["subsections"]["C4.3"]["moves_by_pedagogy"]["P2"]])
    move, _ = controlled.active_move(None, progress)
    assert controlled.contract_hash(progress) == contract_hash()
    assert c4_instance("C4.3", "P2")["public"]["fixed_cases"] != controlled.instance("C4.3", "P2")["public"]["fixed_cases"]
    with pytest.raises(ControlledC4Error):
        visual_descriptor(move, controlled.instance("C4.3", "P2"), "prompt")
    progress.instructional_state["controlled_executor"]["execution_overlay_sha256"] = "incorrect"
    with pytest.raises(ValueError):
        controlled.active_move(None, progress)


def test_guided_lifecycle_visuals_doubt_and_explicit_next():
    responses = [
        {"learner_message": "What does the grid show?", "ready_for_judge": False},
        {"learner_message": "Consider each row.", "ready_for_judge": False},
        {"learner_message": "Compare the checking bits.", "ready_for_judge": False},
        {"learner_message": "The checks cover rows and columns.", "ready_for_judge": True},
        {"decision": "ADVANCE", "guidance": "Complete."},
        {"learner_message": "Each check covers a group.", "ready_for_judge": True},
        {"decision": "ADVANCE", "guidance": "Doubt answered."},
    ]
    db = _db()
    try:
        compiled = compile_v051(load_scientific_v051(SCIENTIFIC))
        version = activate(db, compiled, make_active=True, allow_unified_candidate=True)
        runtime = SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
        session = runtime.create_v051_internal_test_session(db, version.id, unified_controlled_study=True,
                    starting_transition_id="C4", initial_pedagogy_id="P2", c4_isolated_pilot=True)
        progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id,
                                                               SubsectionProgress.subsection_id == "C4.1"))
        ai = AIExecutionRuntime(runtime, Client(responses), _settings())
        for learner in (None, "I do not know", "Still unsure", "Tell me"):
            asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id, learner_text=learner)))
        db.refresh(progress)
        state = progress.instructional_state["controlled_executor"]
        assert state["status"] == "APPROVED_AWAITING_NEXT" and state["move_index"] == 0
        assert state["contract_sha256"] == contract_hash()
        assert progress.instructional_state["verified_instructional_instance"] == c4_instance("C4.1", "P2")
        rows = db.scalars(select(Message).where(Message.attempt_id == session.current_attempt_id,
                                                Message.role == "TUTOR").order_by(Message.sequence_no)).all()
        assert [m.instructional_trace["c4_guided_stage"] for m in rows] == ["QUESTION", "HINT_1", "HINT_2", "FINAL"]
        assert [m.instructional_trace["pilot_visual"]["stage"] for m in rows if "pilot_visual" in m.instructional_trace] == ["prompt", "complete"]
        calls = db.scalars(select(LLMCall).where(LLMCall.purpose == "TUTOR").order_by(LLMCall.started_at)).all()
        assert str(rows[0].id) in calls[1].compiled_prompt_text
        assert "learner_visible_visual_context" in calls[1].compiled_prompt_text
        assert str(rows[3].id) not in calls[1].compiled_prompt_text
        judge = db.scalar(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE"))
        assert judge.request_payload["audit"]["c4_execution_overlay_sha256"] == state["execution_overlay_sha256"]
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id, learner_text="What does that mean?")))
        db.refresh(progress)
        state = progress.instructional_state["controlled_executor"]
        assert state["status"] == "APPROVED_AWAITING_NEXT" and state["move_index"] == 0
        assert runtime.continue_controlled_c11_move(db, session.id, state["approval_version"])["id"] == "C4.1-P2-M02"
    finally:
        _close_db(db)


def test_failed_final_retries_saved_reply_and_judge_repair_has_no_extra_visual():
    db = _db()
    try:
        compiled = compile_v051(load_scientific_v051(SCIENTIFIC))
        version = activate(db, compiled, make_active=True, allow_unified_candidate=True)
        runtime = SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
        session = runtime.create_v051_internal_test_session(db, version.id, unified_controlled_study=True,
                    starting_transition_id="C4", initial_pedagogy_id="P2", c4_isolated_pilot=True)
        progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id,
                                                               SubsectionProgress.subsection_id == "C4.1"))
        ai = AIExecutionRuntime(runtime, Client([
            {"learner_message": "What do you see?", "ready_for_judge": False},
            {"learner_message": "Look at the rows.", "ready_for_judge": False},
            {"learner_message": "Now look at columns.", "ready_for_judge": False},
            {"learner_message": "Compare both.", "ready_for_judge": False},
            {"learner_message": "Rows and columns form checks.", "ready_for_judge": True},
            {"decision": "CONTINUE", "guidance": "Clarify the explanation."},
            {"learner_message": "Each row and column has a check.", "ready_for_judge": True},
            {"decision": "ADVANCE", "guidance": "Complete."},
        ]), _settings())
        for learner in (None, "Unsure", "Still unsure", "Tell me"):
            asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id, learner_text=learner)))
        failed = db.scalar(select(LLMCall).where(LLMCall.error_class == "C4_FINAL_READY_FLAG_INCONSISTENT"))
        assert failed and failed.status == "INVALID_OUTPUT"
        assert progress.instructional_state["controlled_executor"]["c4_guided"]["hint_count"] == 2
        asyncio.run(ai.execute(db, ai.reserve_manual_retry(db, session.id)))
        db.refresh(progress)
        assert progress.instructional_state["controlled_executor"]["status"] == "APPROVED_AWAITING_NEXT"
        rows = db.scalars(select(Message).where(Message.attempt_id == session.current_attempt_id,
                                                Message.role == "TUTOR").order_by(Message.sequence_no)).all()
        assert [row.instructional_trace["c4_guided_stage"] for row in rows] == ["QUESTION", "HINT_1", "HINT_2", "FINAL", "FINAL"]
        assert [row.instructional_trace["pilot_visual"]["stage"] for row in rows if "pilot_visual" in row.instructional_trace] == ["prompt", "complete"]
    finally:
        _close_db(db)


def test_word_rewrite_cannot_change_guided_decision():
    import uuid
    from solo_harness.runtime.ai import CanonicalMessage, C4WordRewriteInconsistent, LLMRequest
    first = {"learner_message": "word " * 100, "ready_for_judge": False}
    raw = RawLLMResponse(None, 200, json.dumps(first), {}, first, "stop", False, {}, 1)
    request = LLMRequest("TUTOR", uuid.uuid4(), uuid.uuid4(), 0, "p", "m",
                         (CanonicalMessage(role="system", content="test"),), "s", "1", {}, {}, 10, {})
    audit = {"c4_isolated_pilot_version": "C4_ISOLATED_PROMPT_SEPARATION_V1", "pilot_response_mode": "MOVE",
             "subsection_id": "C4.1", "pedagogy_id": "P2", "pilot_move_index": 0,
             "c4_guided_stage": "QUESTION", "c4_guided_hint_count": 0, "c4_guided_has_learner_reply": True}
    client = Client([{"learner_message": "Short.", "ready_for_judge": True}])
    with pytest.raises(C4WordRewriteInconsistent):
        asyncio.run(AIExecutionRuntime(None, client, None)._enforce_c4_word_cap(request, raw, audit))


@pytest.mark.parametrize("subsection,expected_visuals", [("C4.1", []), ("C4.2", ["complete"])])
def test_text_only_opening_and_final_visual_delivery(subsection, expected_visuals):
    db = _db()
    try:
        compiled = compile_v051(load_scientific_v051(SCIENTIFIC))
        version = activate(db, compiled, make_active=True, allow_unified_candidate=True)
        runtime = SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
        session = runtime.create_v051_internal_test_session(db, version.id, unified_controlled_study=True,
                    starting_transition_id="C4", initial_pedagogy_id="P2", c4_isolated_pilot=True)
        rows = db.scalars(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id).order_by(SubsectionProgress.order_in_attempt)).all()
        for item in rows:
            item.status = "ACTIVE" if item.subsection_id == subsection else "COMPLETED" if item.subsection_id < subsection else "PENDING"
        progress = next(item for item in rows if item.subsection_id == subsection)
        progress.instructional_state = {**progress.instructional_state, "controlled_executor": {**controlled.state(progress), "move_index": 4}}
        db.commit()
        ai = AIExecutionRuntime(runtime, Client([
            {"learner_message": "What follows from the checks?", "ready_for_judge": False},
            {"learner_message": "The checks identify the relevant positions.", "ready_for_judge": True},
            {"decision": "ADVANCE", "guidance": "Complete."},
        ]), _settings())
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id)))
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id, learner_text="I am unsure")))
        messages = db.scalars(select(Message).where(Message.attempt_id == session.current_attempt_id,
                              Message.role == "TUTOR").order_by(Message.sequence_no)).all()
        assert [m.instructional_trace["pilot_visual"]["stage"] for m in messages if "pilot_visual" in m.instructional_trace] == expected_visuals
    finally:
        _close_db(db)


@pytest.mark.parametrize("pedagogy", ["P1", "P2", "P3"])
def test_complete_c4_through_paas_and_fixed_assessment(pedagogy):
    import uuid
    from solo_harness.db.models import AssessmentInstance, Session, V04Evaluation
    from solo_harness.runtime.assessment_persistence import submit_f1_response
    from test_unified_c1_c4_sqlite_runtime import _ScriptedLLM

    class FullClient(_ScriptedLLM):
        async def send(self, prepared):
            request = prepared.request
            if request.logical_role != "TUTOR":
                return await super().send(prepared)
            text = request.messages[0].content
            context = json.loads(text.split("[ISOLATED_C4_TUTOR_CONTEXT]\n", 1)[1].split("\n[OUTPUT_SCHEMA]", 1)[0])
            active = context["active_move"]
            ready = active["response_policy"] != "guided" or active.get("learner_reply_pending_evaluation", False)
            value = {"learner_message": "Consider the stated checking relationship.", "ready_for_judge": ready}
            return RawLLMResponse(None, 200, json.dumps(value), {}, value, "stop", False, {}, 1)

    db = _db()
    try:
        compiled = compile_v051(load_scientific_v051(SCIENTIFIC))
        version = activate(db, compiled, make_active=True, allow_unified_candidate=True)
        runtime = SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
        session = runtime.create_v051_internal_test_session(db, version.id, unified_controlled_study=True,
                    starting_transition_id="C4", initial_pedagogy_id=pedagogy, c4_isolated_pilot=True)
        ai = AIExecutionRuntime(runtime, FullClient(), _settings())
        for subsection, block in contract()["subsections"].items():
            for index, move in enumerate(block["moves_by_pedagogy"][pedagogy]):
                asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id)))
                progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id,
                                    SubsectionProgress.subsection_id == subsection))
                if move["learner_response_policy"] == "guided":
                    assert controlled.state(progress)["status"] == "AWAITING_LEARNER"
                    asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id, learner_text="I am unsure")))
                    db.refresh(progress)
                assert controlled.state(progress)["status"] == "APPROVED_AWAITING_NEXT", move["id"]
                assert controlled.state(progress)["move_index"] == index
                runtime.continue_controlled_c11_move(db, session.id, controlled.state(progress)["approval_version"])
        assert db.get(Session, session.id).phase == "PAAS_PENDING"
        build = ai.reserve_paas_assessment(db, session.id, 5, commit=True)
        asyncio.run(ai.execute(db, build))
        assessment = db.scalar(select(AssessmentInstance).where(AssessmentInstance.attempt_id == session.current_attempt_id))
        assert assessment.status == "ACTIVE"
        assert assessment.frozen_metadata_snapshot["generation_method"] == "verified_authored_fixed_no_writer_reviewer"
        answers = {item["id"]: next(p["correct_option_id"] for p in assessment.frozen_private_snapshot["mcqs"] if p["id"] == item["id"]) for item in assessment.frozen_public_snapshot["mcqs"]}
        response = submit_f1_response(db, runtime, session.id, answers, "Checking groups reveal a mismatch.", uuid.uuid4())
        db.commit()
        asyncio.run(ai.execute(db, ai.reserve_f1_judge(db, session.id, response)))
        assert db.scalar(select(V04Evaluation).where(V04Evaluation.assessment_response_id == response.id))
        assert db.get(Session, session.id).phase == "SECTION_COMPLETE"
    finally:
        _close_db(db)
