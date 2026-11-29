"""Offline coverage for C3's authored visual reference context."""
import json

from solo_harness.runtime import controlled_executor as executor
from solo_harness.runtime import controlled_c3_pilot_prompts as pilot


def moves():
    return [m for sub in executor.contract("C3")["subsections"].values()
            for group in sub["moves_by_pedagogy"].values() for m in group]


def attached(move, phase, message_id):
    subsection, pedagogy, _ = move["id"].split("-")
    visual = executor.visual_descriptor(move, executor.instance(subsection, pedagogy), phase)
    return {"id": message_id, "role": "TUTOR", "content": "Teaching",
            "instructional_trace": {"pilot_move_id": move["id"], "pilot_visual": visual}}


def payload(prompt, role):
    return json.loads(prompt.split(f"[ISOLATED_C3_{role}_CONTEXT]\n", 1)[1].split("\n[OUTPUT_SCHEMA]", 1)[0])


def test_all_c3_visual_phases_and_prompt_scope():
    count = 0
    for move in moves():
        mid = move["id"]
        guided = move["learner_response_policy"] == "guided"
        index = int(mid[-2:]) - 1
        phases = (["prompt", "complete"] if guided else ["complete"]) if move["visual"] else []
        assert set(pilot._overlay()[mid].get("learner_visible_visual_context", {})) == set(phases)
        count += len(phases)
        initial = pilot.tutor_prompt(None, {}, [], None, None, move, index)
        assert "learner_visible_visual_context" not in payload(initial, "TUTOR")
        if not phases:
            continue
        first = attached(move, phases[0], "first")
        learner = {"id": "reply", "role": "LEARNER", "content": "Can you explain this?"}
        dialog = [first, learner]
        refs = pilot.learner_visible_visual_context(dialog, mid)
        assert refs == [{"tutor_message_id": "first", "move_id": mid, "phase": phases[0],
                         "visible_content": pilot._overlay()[mid]["learner_visible_visual_context"][phases[0]]}]
        if guided:
            reply = pilot.tutor_prompt(None, {}, dialog, None, None, move, index,
                                       p2_stage="QUESTION", has_learner_reply=True)
            assert payload(reply, "TUTOR")["learner_visible_visual_context"] == refs
            dialog.append(attached(move, "complete", "final"))
        review = pilot.judge_prompt(None, {}, dialog, None, move, index, False, {})
        jctx = payload(review, "JUDGE")
        if guided:
            assert [r["phase"] for r in jctx["learner_visible_visual_context"]] == phases
            assert "Use only visuals shown before the relevant reply" in review
        else:
            assert "learner_visible_visual_context" not in jctx
        doubt = {"text": "Explain the figure", "learner_message_id": "reply"}
        answer = pilot.tutor_prompt(None, {}, dialog, None, None, move, index,
                                    response_mode="DOUBT", pending_doubt=doubt)
        assert payload(answer, "TUTOR")["learner_visible_visual_context"]
        review = pilot.judge_prompt(None, {}, dialog, None, move, index, False, {},
                                    review_mode="DOUBT_REVIEW", pending_doubt=doubt)
        assert payload(review, "JUDGE")["learner_visible_visual_context"]
    assert count == 36


def test_concealed_visuals_do_not_include_hidden_panels_or_histories():
    refs = pilot._overlay()
    prompt = lambda mid: refs[mid]["learner_visible_visual_context"]["prompt"]
    assert "Highlighted row 1, column 2" in prompt("C3.1-P2-M01")
    assert "Highlighted row 3, column 4" not in prompt("C3.1-P2-M01")
    for mid in ("C3.1-P2-M02", "C3.1-P2-M03", "C3.1-P2-M04"):
        assert "Displayed results:" not in prompt(mid)
    assert "The corner checking bit changes" not in prompt("C3.1-P2-M02")
    assert "Two changes in different rows and columns" not in prompt("C3.1-P2-M04")
    assert "Example 2" not in prompt("C3.2-P2-M02")
    assert "Column 1: FAIL; Column 2: FAIL" in prompt("C3.2-P2-M02")
    for mid in ("C3.2-P2-M03", "C3.2-P2-M04", "C3.2-P2-M05"):
        assert "Possible starting grid" not in prompt(mid)
        assert "Outlined" not in prompt(mid)
        assert "exactly one error" not in prompt(mid)


def test_reference_requires_actual_attachment_and_stays_within_subsection_and_pedagogy():
    by_id = {m["id"]: m for m in moves()}
    prior = attached(by_id["C3.1-P2-M04"], "complete", "prior")
    other_pedagogy = attached(by_id["C3.1-P1-M04"], "complete", "other")
    other_subsection = attached(by_id["C3.2-P2-M04"], "complete", "other2")
    unrendered = {"id": "none", "role": "TUTOR", "content": "Teaching",
                  "instructional_trace": {"pilot_move_id": "C3.1-P2-M05"}}
    dialog = [prior, other_pedagogy, other_subsection, unrendered]
    assert pilot.learner_visible_visual_context(dialog, "C3.1-P2-M05") == []
    refs = pilot.learner_visible_visual_context(dialog, "C3.1-P2-M05", for_doubt=True)
    assert [r["tutor_message_id"] for r in refs] == ["prior"]
    invalid = attached(by_id["C3.1-P2-M04"], "complete", "bad")
    invalid["instructional_trace"]["pilot_visual"]["mode"] = "wrong"
    assert pilot.learner_visible_visual_context([invalid], "C3.1-P2-M04") == []
