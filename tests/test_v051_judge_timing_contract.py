"""Tutor readiness is advisory. Approval and progression belong to the runtime."""
from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, V051TutorOutput


def test_wire_schemas_do_not_give_the_models_progression_controls():
    assert set(V051TutorOutput.model_fields) == {"learner_message", "ready_for_judge"}
    assert set(ConversationJudgeOutput.model_fields) == {"decision", "guidance"}
    assert not V051TutorOutput(learner_message="Question?").ready_for_judge
