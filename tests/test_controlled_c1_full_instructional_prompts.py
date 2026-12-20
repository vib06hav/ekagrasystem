"""C1 prompt-layer checks: all 52 source moves, no provider/database required."""
from __future__ import annotations

import json
from solo_harness.runtime.controlled_c1_isolated_pilot import tutor_prompt, judge_prompt

import pytest

from solo_harness.runtime.controlled_c1_prompt_context import (
    C1PromptContractError, execution_overlay, execution_overlay_hash,
    canonical_move, science_library, selected_facts, validate_move,
)
from solo_harness.studies.controlled_c1 import contract

def test_all_52_source_moves_present_and_39_separate_overlay_entries():
    all_moves = [(sub, ped, i, m) for sub, block in contract()["subsections"].items()
                 for ped, moves in block["moves_by_pedagogy"].items() for i, m in enumerate(moves)]
    assert len(all_moves) == 52
    assert len({m["id"] for _, _, _, m in all_moves}) == 52
    assert len(execution_overlay()["moves"]) == 39
    assert len(execution_overlay_hash()) == 64
    assert [sum(m["learner_response_policy"] == "guided" for m in contract()["subsections"][s]["moves_by_pedagogy"]["P2"])
            for s in ("C1.1", "C1.2", "C1.3", "C1.4")] == [3, 2, 3, 3]


def test_science_is_locked_to_verified_examples_and_checks():
    s1, s2, s3, s4 = (science_library(s) for s in ("C1.1", "C1.2", "C1.3", "C1.4"))
    assert "position 2" in s1["changed_position"]
    assert "not a measure of numerical magnitude" in s1["count_purpose"]
    assert "position 3" in s2["changed_position"]
    assert "1 → 0" in s2["changed_position"]
    assert "not a literal transmitted letter" in s3["symbolic_p"]
    assert "not" in s3["symbolic_p"]
    assert "101101" in s4["even_sender"] and "101100" in s4["odd_sender"]
    assert "PASS" in s4["even_receive_pass"] and "FAIL" in s4["even_receive_fail"]
    assert "NOT prove" in s4["pass_meaning"]


def test_reject_wrong_move_indices_and_tampered_contracts():
    move = canonical_move("C1.2-P1-M02")
    with pytest.raises(C1PromptContractError):
        validate_move(move, 0)
    tampered = dict(move, learner_response_policy="guided")
    with pytest.raises(C1PromptContractError):
        tutor_prompt(None, {}, [], None, None, tampered, 1)


def payload(prompt, role):
    raw = prompt.split(f"[ISOLATED_C1_{role}_CONTEXT]\n", 1)[1]
    return json.loads(raw.split("\n[OUTPUT_SCHEMA]", 1)[0])


def test_initial_guided_turns_use_only_pre_reply_facts():
    for block in contract()["subsections"].values():
        for i, move in enumerate(block["moves_by_pedagogy"]["P2"]):
            if move["learner_response_policy"] != "guided":
                continue
            tutor = tutor_prompt(None, {}, [], None, None, move, i, p2_stage="QUESTION")
            judge = judge_prompt(None, {}, [], None, move, i, False, {})
            assert payload(tutor, "TUTOR")["verified_facts"] == selected_facts(move, first_guided_turn=True)
            assert payload(judge, "JUDGE")["verified_facts_for_review"] == selected_facts(move)


def test_conditional_repair_is_scoped_to_relevant_prior_exchange():
    move = canonical_move("C1.2-P2-M04")
    dialogue = [
        {"id": "1", "role": "TUTOR", "content": "Unrelated move."},
        {"id": "2", "role": "TUTOR", "content": "Which sequence can the receiver see?",
         "instructional_trace": {"pilot_move_id": "C1.2-P2-M03"}},
        {"id": "3", "role": "LEARNER", "content": "The original."},
    ]
    tutor = tutor_prompt(None, {}, dialogue, None, None, move, 3)
    judge = judge_prompt(None, {}, dialogue, None, move, 3, False, {})
    for text, role in ((tutor, "TUTOR"), (judge, "JUDGE")):
        exchange = payload(text, role)["conditional_prior_exchange"]
        assert [m["id"] for m in exchange] == ["2", "3"]
        assert "Unrelated move." not in text
