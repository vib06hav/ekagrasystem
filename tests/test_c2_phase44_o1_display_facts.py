"""Phase 4.4 (O-1): values a P3/P1 move DISPLAYS that the Tutor could not otherwise know are now in its V4 facts; V2/V3 and everything else unchanged."""
import json
import sys
from pathlib import Path

import pytest

from solo_harness.runtime.controlled_executor import contract
from solo_harness.runtime.controlled_unified_prompts import _selected_facts

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/research"))
import audit_c2_cross_move_facts as foreign  # noqa: E402

V3, V4 = "EKAGRAAI_CONTROLLED_C2_V3", "EKAGRAAI_CONTROLLED_C2_V4"
RAW = {v: {m["id"]: m for c in contract("C2", v)["subsections"].values() for t in c["moves_by_pedagogy"].values() for m in t} for v in (V3, V4)}


def mv(i, v=V4):
    return {**{k: x for k, x in RAW[v][i].items() if k != "exact_delivery"}, "contract_id": v}


def test_p3_m01_gives_the_tutor_the_received_grid_and_the_changed_cell_it_displays():
    facts = _selected_facts(mv("C2.3-P3-M01"))
    assert facts["receiver_corruption"] == {"received_grid": ["1010", "0111", "1111"], "changed_position": "R2C3", "change": "0_to_1"}
    assert "failed_groups" not in json.dumps(facts)                                  # M02's content is not previewed
    assert "R2C3" in RAW[V4]["C2.3-P3-M01"]["exact_delivery"] and "0111" in RAW[V4]["C2.3-P3-M01"]["exact_delivery"]     # the move itself shows both


@pytest.mark.parametrize("move", ["C2.3-P1-M04", "C2.3-P3-M04"])
def test_m04_tells_the_tutor_which_cell_is_reversed(move):
    facts = _selected_facts(mv(move))
    assert facts["localized_position"] == "R2C3" and facts["correction"] == "reverse_received_value_1_to_0"


def test_p2_m01_and_p1_m01_are_not_given_the_changed_cell():
    for move in ("C2.3-P1-M01", "C2.3-P2-M01"):
        assert "receiver_corruption" not in _selected_facts(mv(move)) and "R2C3" not in json.dumps(_selected_facts(mv(move)))


def test_p2_m04_is_unchanged_its_question_already_carries_the_cell():
    assert _selected_facts(mv("C2.3-P2-M04")) == _selected_facts(mv("C2.3-P2-M04", V3))


def test_v3_is_untouched_by_the_policy():
    for move in ("C2.3-P3-M01", "C2.3-P1-M04", "C2.3-P3-M04"):
        assert "localized_position" not in _selected_facts(mv(move, V3)) or move.endswith("M05")
    assert "receiver_corruption" not in _selected_facts(mv("C2.3-P3-M01", V3))
    assert "display_facts" not in (contract("C2", V3).get("prompt_policy") or {}) and contract("C2", V4)["prompt_policy"]["display_facts"] is True


def test_the_new_facts_are_not_premature_for_their_pedagogy():
    assert [r["move"] for r in foreign.audit(V4) if r["foreign_in_facts"] or r["foreign_in_prompts"]] == []


def test_p3_stays_non_interactive_after_the_correction():
    for move_id, move in RAW[V4].items():
        if "-P3-" in move_id:
            assert move["learner_response_policy"] == "compare" and "hint_ladder" not in move and "?" not in move["exact_delivery"]
