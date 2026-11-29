import json

from solo_harness.runtime import controlled_c1_isolated_pilot as pilot
from solo_harness.studies.controlled_c1 import c1_instance, contract


def payload(prompt, marker):
    return json.loads(prompt.split(marker + "\n", 1)[1].split("\n[OUTPUT_SCHEMA]", 1)[0])


def test_all_guided_moves_preserve_combined_goal_with_adaptive_hints():  # CHANGED
    count = 0
    for subsection, block in contract()["subsections"].items():
        for pedagogy, moves in block["moves_by_pedagogy"].items():
            instance = c1_instance(subsection, pedagogy)
            for index, move in enumerate(moves):
                if move["learner_response_policy"] != "guided":
                    continue
                count += 1
                approved = pilot.overlay()[move["id"]]
                opening = pilot.tutor_prompt(None, {}, [], None, instance, move, index)
                active = payload(opening, "[ISOLATED_C1_TUTOR_CONTEXT]")["active_move"]
                assert pilot.P2_TUTOR_RULES in opening
                assert pilot.P2_TUTOR_DECISION_CHECK in opening
                assert active["tutor_goal"] == approved["tutor_goal"]
                assert "learner_response_sufficiency" not in active
                assert "authored_hint_if_needed" not in active

                reply = pilot.tutor_prompt(None, {}, [], None, instance, move, index,
                                           p2_stage="QUESTION", has_learner_reply=True)
                active = payload(reply, "[ISOLATED_C1_TUTOR_CONTEXT]")["active_move"]
                assert active["tutor_goal"] == approved["tutor_goal"]
                assert "authored_hint_if_needed" not in active  # CHANGED
                assert pilot.P2_ADAPTIVE_TUTOR_RULES in reply  # CHANGED
                assert pilot.P2_TUTOR_RULES not in reply  # CHANGED

                final = pilot.tutor_prompt(None, {}, [], None, instance, move, index,
                                           p2_stage="HINT_2", p2_hint_count=2, has_learner_reply=True)
                active = payload(final, "[ISOLATED_C1_TUTOR_CONTEXT]")["active_move"]
                assert active["final_explanation_required"]
                assert "authored_hint_if_needed" not in active

                judge = pilot.judge_prompt(None, {}, [], instance, move, index, False, {})
                requirements = payload(judge, "[ISOLATED_C1_JUDGE_CONTEXT]")["requirements"]
                assert requirements["approved_tutor_goal"] == approved["tutor_goal"]
                assert pilot.P2_JUDGE_SEQUENCE_CHECK in judge
                assert "approved_hints" not in requirements  # CHANGED
                assert "For each hint, identify the correct components" in judge  # CHANGED
    assert count == 11


# CHANGED: Exercise isolation across all pedagogies, direct/conditional moves and doubts.
def test_adaptive_policy_is_scoped_to_guided_move_and_review():
    for subsection, block in contract()["subsections"].items():
        for pedagogy, moves in block["moves_by_pedagogy"].items():
            instance = c1_instance(subsection, pedagogy)
            for index, move in enumerate(moves):
                guided = pedagogy == "P2" and move["learner_response_policy"] == "guided"
                visual = pilot.visual_descriptor(move, instance, "prompt" if guided else "complete")
                trace = {"pilot_move_id": move["id"]}
                if visual:
                    trace["pilot_visual"] = visual
                dialogue = [{"id": "q", "role": "TUTOR", "content": "Teaching", "instructional_trace": trace},
                            {"id": "a", "role": "LEARNER", "content": "Not sure"}]
                tutor_args = (None, {}, dialogue, None, instance, move, index)
                judge_args = (None, {}, dialogue, instance, move, index, False, {})
                ordinary = pilot.tutor_prompt(*tutor_args, p2_stage="QUESTION", has_learner_reply=True)
                assert (pilot.P2_ADAPTIVE_TUTOR_RULES in ordinary) == guided
                assert "authored_hint_if_needed" not in payload(ordinary, "[ISOLATED_C1_TUTOR_CONTEXT]")["active_move"]
                judge = pilot.judge_prompt(*judge_args)
                assert ("For each hint, identify the correct components" in judge) == guided
                assert ("approved_hints" not in payload(judge, "[ISOLATED_C1_JUDGE_CONTEXT]")["requirements"]) == guided
                doubt = {"text": "Not sure", "learner_message_id": "a"}
                doubt_tutor = pilot.tutor_prompt(*tutor_args, response_mode="DOUBT", pending_doubt=doubt,
                                                 p2_stage="HINT_1", p2_hint_count=1, has_learner_reply=True)
                doubt_judge = pilot.judge_prompt(*judge_args, review_mode="DOUBT_REVIEW", pending_doubt=doubt)
                assert pilot.P2_ADAPTIVE_TUTOR_RULES not in doubt_tutor
                assert pilot.P2_TUTOR_RULES not in doubt_tutor
                assert "For each hint, identify the correct components" not in doubt_judge
                item = pilot.overlay()[move["id"]]
                assert payload(doubt_judge, "[ISOLATED_C1_JUDGE_CONTEXT]")["requirements"]["approved_hints"] == (
                    [item["hint_1"], item["hint_2"]] if guided else [])
