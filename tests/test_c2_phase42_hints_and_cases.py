"""C2 Phase 4.2 (contract V4, a CANDIDATE that is not active): final hint wording (Workstream A) and the C2-029 cross-move audit (Workstream B).
Deterministic, local, no provider."""
import json
import re
import sys
from pathlib import Path

import pytest

from solo_harness.runtime.controlled_executor import contract
from solo_harness.runtime.controlled_unified_prompts import _selected_facts, judge_prompt, tutor_prompt
from solo_harness.runtime.controlled_executor import instance

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/research"))
import audit_c2_cross_move_facts as audit  # noqa: E402

V3, V4 = "EKAGRAAI_CONTROLLED_C2_V3", "EKAGRAAI_CONTROLLED_C2_V4"
RAW = {v: {m["id"]: m for cell in contract("C2", v)["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t} for v in (V3, V4)}
LADDERS = {i: m["hint_ladder"] for i, m in RAW[V4].items() if "hint_ladder" in m}
LEVELS = [(i, lv) for i, ladder in LADDERS.items() for lv in ladder["levels"]]

APPROVED = {("C2.4-P2-M01", 1): "Think back to how changing one bit affects the overall parity. What happens when more than one bit changes?",
            ("C2.4-P2-M05", 2): "Compare the different arrangements that produced the same failed groups. What does that tell you about the information available to the receiver?"}
OLD = ("Recall the C2.1 rule: how many flips made the single overall check fail?",
       "Now, for each case, ask whether the failed groups alone would let you name the two changed cells.")


# ============================================================================================================================ Workstream A
def test_the_two_approved_hints_are_present_exactly_and_the_old_wording_is_gone():
    for (move_id, level), text in APPROVED.items():
        found = next(lv for lv in LADDERS[move_id]["levels"] if lv["level"] == level)
        assert found["text"] == text and found["source"] == "derived"
    raw = (ROOT / "src/solo_harness/studies/controlled_c2_contracts_v4.json").read_text(encoding="utf-8")
    assert not any(old in raw for old in OLD)


def test_44_levels_over_20_p2_moves_with_the_phase4_shape():
    assert len(LADDERS) == 20 and all("-P2-" in i for i in LADDERS) and len(LEVELS) == 44
    three = {i for i, ladder in LADDERS.items() if len(ladder["levels"]) == 3}
    assert three == {"C2.1-P2-M02", "C2.1-P2-M03", "C2.2-P2-M05", "C2.3-P2-M02"}
    assert all(len(ladder["levels"]) in (2, 3) for ladder in LADDERS.values())


def test_the_ten_authored_hints_are_unchanged_and_verbatim_from_v3():
    authored = [(i, lv) for i, lv in LEVELS if lv["source"] == "authored"]
    assert len(authored) == 10 and len(LEVELS) - len(authored) == 34
    for move_id, level in authored:
        assert f"“{level['text']}”" in RAW[V3][move_id]["exact_delivery"], move_id


def test_p1_p3_and_the_older_contracts_have_no_hint_ladder():
    assert not [i for i in RAW[V4] if "hint_ladder" in RAW[V4][i] and "-P2-" not in i]
    assert not [i for v in (V3,) for i in RAW[v] if "hint_ladder" in RAW[v][i]]


def test_levels_are_numbered_graded_distinct_and_never_the_withheld_or_fallback_text():
    order = {"orientation": 0, "reasoning": 1, "structured": 2}
    for move_id, ladder in LADDERS.items():
        levels = ladder["levels"]
        assert [lv["level"] for lv in levels] == list(range(1, len(levels) + 1)), move_id
        assert [order[lv["kind"]] for lv in levels] == sorted(order[lv["kind"]] for lv in levels), move_id
        texts = [lv["text"] for lv in levels]
        assert len(set(texts)) == len(texts) or move_id in ("C2.4-P2-M03",), move_id
        withheld = (ladder.get("withheld_authored_hint") or {}).get("text")
        assert withheld not in texts
        fallback = RAW[V4][move_id]["exact_delivery"].split("Fallback:")[-1]
        assert all(t not in fallback for t in texts), move_id


def test_no_hint_level_contains_an_answer_bearing_coordinate_or_bit_string():
    for move_id, lv in LEVELS:
        assert not re.search(r"\bR\dC\d\b|\b[01]{4,}\b", lv["text"]), (move_id, lv["level"])


def test_a_final_hint_is_a_question_or_an_instruction_not_a_conclusion():
    conclusion = re.compile(r"\b(the answer is|therefore|so the (check|receiver)|this means that|which means)\b", re.I)
    for move_id, ladder in LADDERS.items():
        assert not conclusion.search(ladder["levels"][-1]["text"]), move_id


def test_the_two_revised_hints_ask_about_the_concept_and_do_not_state_the_withheld_conclusions():
    m01 = APPROVED[("C2.4-P2-M01", 1)].lower()
    assert "pass" not in m01 and "even number" not in m01 and "fail" not in m01             # does not say what two flips do to the check
    m05 = APPROVED[("C2.4-P2-M05", 2)].lower()
    assert "cannot" not in m05 and "not enough" not in m05 and "ambigu" not in m05 and "unique" not in m05    # does not state the limitation
    # M05 L2 refers to a demonstration that V4 really contains before M05 in the same pedagogy (M04 / P3-M03), so the hint is answerable.
    assert "same four failed groups" in RAW[V4]["C2.4-P2-M04"]["exact_delivery"]


def test_the_ladder_does_not_change_the_response_opportunities_or_the_move_count():
    assert len(RAW[V4]) == len(RAW[V3]) == 60
    for move_id in RAW[V4]:
        a, b = RAW[V3][move_id], RAW[V4][move_id]
        assert a["learner_response_policy"] == b["learner_response_policy"], move_id


# ============================================================================================================================ Workstream B
@pytest.fixture(scope="module")
def rows_v4():
    return audit.audit(V4)


def test_audit_covers_all_60_moves_and_finds_no_foreign_evidence_in_v4(rows_v4):
    assert len(rows_v4) == 60
    assert [r["move"] for r in rows_v4 if r["foreign_in_facts"] or r["foreign_in_prompts"]] == []


def test_the_audit_is_able_to_find_the_defect_it_closes_v3_still_has_it():
    bad = {r["move"] for r in audit.audit(V3) if r["foreign_in_facts"] or r["foreign_in_prompts"]}
    assert "C2.3-P2-M02" in bad                      # the C2.3 defect found in Phase 4.2, pinned as V3 behaviour (V3 is immutable)
    assert {"C2.1-P1-M02", "C2.1-P3-M02"} <= bad    # and the Phase 4.1 ones


def mv(move_id, version=V4):
    return {**{k: x for k, x in RAW[version][move_id].items() if k != "exact_delivery"}, "contract_id": version}


def test_c2_3_p2_m02_no_longer_carries_the_changed_cell_that_m03_asks_for():
    facts = _selected_facts(mv("C2.3-P2-M02"))
    assert set(facts["receiver_corruption"]) == {"received_grid", "failed_groups", "all_other_groups"}
    assert "R2C3" not in json.dumps(facts) and facts["receiver_corruption"]["failed_groups"] == ["R2", "C3"]
    v3 = _selected_facts(mv("C2.3-P2-M02", V3))
    assert v3["receiver_corruption"]["changed_position"] == "R2C3"                          # V3 unchanged (pinned)


def test_the_judge_and_tutor_of_c2_3_p2_m02_still_have_the_ground_truth_and_not_the_cell():
    for replied in (False, True):
        dialogue = [{"id": "t", "role": "TUTOR", "content": "q", "instructional_trace": {"pilot_move_id": "C2.3-P2-M02", "pilot_response_mode": "MOVE"}}]
        if replied:
            dialogue.append({"id": "l", "role": "LEARNER", "content": "x", "instructional_trace": None})
        tutor = str(tutor_prompt(None, {}, dialogue, None, instance("C2.3", "P2", V4), mv("C2.3-P2-M02"), 1))
        judge = str(judge_prompt(None, {}, dialogue, instance("C2.3", "P2", V4), mv("C2.3-P2-M02"), 1, False, {}))
        for text in (tutor, judge):
            assert "R2C3" not in text and "0_to_1" not in text
        assert "failed_groups" in judge                                                      # the Judge keeps what it needs to grade M02
        assert ("failed_groups" in tutor) == replied                                         # the Tutor gets it only after the reply (existing stage rule)


def test_the_fix_is_scoped_to_one_move_in_v4_and_changes_no_other_move_in_c2_2_or_c2_3():
    for move_id in RAW[V4]:
        if move_id.startswith(("C2.2", "C2.3")) and move_id != "C2.3-P2-M02" and not (move_id.startswith("C2.3") and move_id.endswith("M01")) and move_id not in ("C2.3-P1-M04", "C2.3-P3-M04"):   # M01: Phase 4.3 O-3; M04: Phase 4.4 O-1
            assert _selected_facts(mv(move_id)) == _selected_facts(mv(move_id, V3)), move_id
    for move_id in RAW[V4]:                                                                   # V3 is never touched by the new policy
        assert "exact_case_selection" not in (contract("C2", V3).get("prompt_policy") or {})


P3_FACT_KEYS = {
    "C2.2-P3-M01": {"data_grid", "position_roles"}, "C2.2-P3-M02": {"data_grid", "row_parity_bits"}, "C2.2-P3-M03": {"column_parity_bits", "data_grid"},
    "C2.2-P3-M04": {"complete_transmitted_grid", "complete_rows", "complete_columns", "corner_parity_bit"},
    "C2.2-P3-M05": {"complete_transmitted_grid", "receiver_corruption", "position_roles"},
    # Phase 4.4 O-1: M01 also gets the received grid + changed cell it displays; M04 also gets the cell it reverses
    "C2.3-P3-M01": {"initial_grid", "condition", "receiver_corruption"}, "C2.3-P3-M02": {"receiver_corruption", "initial_grid"},
    "C2.3-P3-M03": {"receiver_corruption", "localized_position", "condition"}, "C2.3-P3-M04": {"correction", "corrected_grid", "condition", "localized_position"},
    "C2.3-P3-M05": {"scope", "condition", "localized_position"},
}


@pytest.mark.parametrize("move_id", sorted(P3_FACT_KEYS))
def test_c2_2_and_c2_3_p3_facts_are_exactly_the_audited_set(move_id):
    assert set(_selected_facts(mv(move_id))) == P3_FACT_KEYS[move_id]


def test_c2_2_p3_m01_does_not_carry_the_answer_grid_and_m02_does_not_preview_columns():
    assert "complete_transmitted_grid" not in _selected_facts(mv("C2.2-P3-M01")) and "column_parity_bits" not in _selected_facts(mv("C2.2-P3-M02"))
    assert "corner_parity_bit" not in _selected_facts(mv("C2.2-P3-M03"))


def test_p3_is_non_interactive_in_every_version_and_has_no_question_or_hint():
    for version in (V3, V4):
        for move_id, move in RAW[version].items():
            if "-P3-" in move_id:
                assert move["learner_response_policy"] == "compare" and "hint_ladder" not in move, move_id
                assert not re.search(r"\bAsk\b", move["exact_delivery"]) and "?" not in move["exact_delivery"].replace("“", ""), move_id
