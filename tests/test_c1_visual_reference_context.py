import json

from solo_harness.runtime import controlled_c1_isolated_pilot as pilot
from solo_harness.studies.controlled_c1 import c1_instance, contract


def move(subsection, index):
    return contract()["subsections"][subsection]["moves_by_pedagogy"]["P2"][index]


def tutor(move, visual, ident="visual-1"):
    return {"id": ident, "role": "TUTOR", "content": "Question",
            "instructional_trace": {"pilot_move_id": move["id"], "pilot_visual": visual}}


def context(prompt, marker):
    return json.loads(prompt.split(marker + "\n", 1)[1].split("\n[OUTPUT_SCHEMA]", 1)[0])


def test_guided_visual_reference_is_available_only_after_delivery():
    item = move("C1.1", 1)
    instance = c1_instance("C1.1", "P2")
    visual = pilot.visual_descriptor(item, instance, "prompt")
    dialogue = [tutor(item, visual), {"id": "answer", "role": "LEARNER", "content": "B"}]
    opening = context(pilot.tutor_prompt(None, {}, [], None, instance, item, 1), "[ISOLATED_C1_TUTOR_CONTEXT]")
    reply = context(pilot.tutor_prompt(None, {}, dialogue, None, instance, item, 1,
                                      p2_stage="QUESTION", has_learner_reply=True), "[ISOLATED_C1_TUTOR_CONTEXT]")
    assert "learner_visible_visual_context" not in opening
    ref = reply["learner_visible_visual_context"][0]
    assert ref["phase"] == "prompt" and "Example A displays 1" in ref["visible_content"]
    assert "Example B displays 110" in ref["visible_content"]
    assert ref["tutor_message_id"] == "visual-1"


def test_legacy_visuals_and_later_phase_are_distinguishable_for_judge():
    item = move("C1.1", 1)
    instance = c1_instance("C1.1", "P2")
    prompt_visual = pilot.visual_descriptor(item, instance, "prompt")
    del prompt_visual["learner_visible_visual_context"]
    final_visual = pilot.visual_descriptor(item, instance, "complete")
    dialogue = [tutor(item, prompt_visual, "question"), {"id": "answer", "role": "LEARNER", "content": "B"},
                tutor(item, final_visual, "final")]
    judge = context(pilot.judge_prompt(None, {}, dialogue, instance, item, 1, False, {}), "[ISOLATED_C1_JUDGE_CONTEXT]")
    refs = judge["learner_visible_visual_context"]
    assert [(r["tutor_message_id"], r["phase"]) for r in refs] == [("question", "prompt"), ("final", "complete")]
    assert "Example B displays 110" in refs[0]["visible_content"]
    judge_prompt = pilot.judge_prompt(None, {}, dialogue, instance, item, 1, False, {})
    assert pilot.JUDGE_VISUAL_REFERENCE_RULE in judge_prompt
    assert "not a later completed visual" in judge_prompt


def test_explicit_prior_visual_and_post_approval_doubt():
    prior = move("C1.2", 1)
    current = move("C1.2", 2)
    instance = c1_instance("C1.2", "P2")
    earlier = tutor(prior, pilot.visual_descriptor(prior, instance, "complete"), "prior")
    dialogue = [earlier, {"id": "q", "role": "TUTOR", "content": "Question",
                          "instructional_trace": {"pilot_move_id": current["id"]}},
                {"id": "answer", "role": "LEARNER", "content": "The third one"}]
    refs = pilot.learner_visible_visual_context(dialogue, current["id"])
    assert [r["move_id"] for r in refs] == [prior["id"]]
    doubt = {"learner_message_id": "answer", "text": "What does that highlight mean?"}
    payload = context(pilot.tutor_prompt(None, {}, dialogue, None, instance, current, 2,
                                         response_mode="DOUBT", pending_doubt=doubt), "[ISOLATED_C1_TUTOR_CONTEXT]")
    assert payload["learner_visible_visual_context"][0]["tutor_message_id"] == "prior"


def test_unattached_and_other_pedagogy_visuals_are_not_provided():
    item = move("C1.1", 1)
    visual = pilot.visual_descriptor(item, c1_instance("C1.1", "P2"), "prompt")
    other = {**item, "id": "C1.1-P1-M02"}
    rows = [tutor(other, visual), {"id": "learner", "role": "LEARNER", "content": "B"}]
    assert pilot.learner_visible_visual_context(rows, item["id"]) == []
