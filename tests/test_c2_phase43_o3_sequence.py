"""C2 Phase 4.3 (O-3): C2.3-M01 must not give the Tutor or Judge the row/column INTERSECTION method (taught at M03).  V4 only."""
import hashlib
import sys
from pathlib import Path

import pytest

from solo_harness.runtime.controlled_executor import contract
from solo_harness.runtime.controlled_unified_prompts import _selected_facts

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/research"))
import audit_c2_cross_move_facts as audit  # noqa: E402

V3, V4 = "EKAGRAAI_CONTROLLED_C2_V3", "EKAGRAAI_CONTROLLED_C2_V4"
RAW = {v: {m["id"]: m for c in contract("C2", v)["subsections"].values() for t in c["moves_by_pedagogy"].values() for m in t} for v in (V3, V4)}
ASSUMPTION = "Exactly one transmitted cell has flipped."
FULL = "Exactly one transmitted cell has flipped; failed row/column intersection identifies it only under this assumption."


def mv(move_id, version=V4):
    return {**{k: x for k, x in RAW[version][move_id].items() if k != "exact_delivery"}, "contract_id": version}


@pytest.mark.parametrize("ped", ["P1", "P2", "P3"])
def test_m01_facts_keep_the_assumption_and_drop_the_method_in_v4(ped):
    facts = _selected_facts(mv(f"C2.3-{ped}-M01"))
    assert facts["condition"] == ASSUMPTION and set(facts) == ({"initial_grid", "condition", "receiver_corruption"} if ped == "P3" else {"initial_grid", "condition"})
    assert "intersect" not in str(facts).lower()                  # (P3 also receives the displayed received grid + changed cell: Phase 4.4 O-1)


@pytest.mark.parametrize("ped", ["P1", "P2", "P3"])
@pytest.mark.parametrize("move", ["M03", "M04", "M05"])
def test_the_full_condition_still_reaches_m03_to_m05(ped, move):
    facts = _selected_facts(mv(f"C2.3-{ped}-{move}"))
    assert facts["condition"] == FULL
    if move == "M03":
        assert "localized_position" in facts                          # M03 introduces the method and its answer


@pytest.mark.parametrize("ped", ["P1", "P2", "P3"])
def test_v3_is_unchanged_and_still_has_the_early_method(ped):
    assert _selected_facts(mv(f"C2.3-{ped}-M01", V3))["condition"] == FULL
    assert "exactly_one_flip_assumption" not in contract("C2", V3)["fixed_cases"]["C2.3"]
    assert "sequenced_condition" not in (contract("C2", V3).get("prompt_policy") or {})


@pytest.mark.parametrize("ped", ["P1", "P2", "P3"])
@pytest.mark.parametrize("move", ["M01", "M02"])
def test_no_tutor_or_judge_prompt_before_m03_mentions_the_intersection_method(ped, move):
    for replied in (False, True):
        _, tutor, judge = audit.prompts(V4, RAW[V4][f"C2.3-{ped}-{move}"], replied)
        for text in (tutor, judge):
            lowered = text.lower()
            assert "intersect" not in lowered, (ped, move, replied)
            assert "r2c3" not in lowered or ped != "P2" or move != "M02", (ped, move, replied)


def test_only_the_condition_changed_in_c2_3_facts_between_v3_and_v4():
    for move_id in RAW[V4]:
        if not move_id.startswith("C2.3"):
            continue
        a, b = _selected_facts(mv(move_id, V3)), _selected_facts(mv(move_id, V4))
        diff = {k for k in set(a) | set(b) if a.get(k) != b.get(k)}
        if move_id == "C2.3-P3-M01":
            assert diff == {"condition", "receiver_corruption"}, move_id          # Phase 4.4 O-1
        elif move_id in ("C2.3-P1-M04", "C2.3-P3-M04"):
            assert diff == {"localized_position"}, move_id                         # Phase 4.4 O-1
        elif move_id.endswith("M01"):
            assert diff == {"condition"}, move_id
        elif move_id == "C2.3-P2-M02":
            assert diff == {"receiver_corruption"}, move_id          # Phase 4.2 fix, unchanged
        else:
            assert not diff, move_id


def test_the_authored_sequence_and_structure_are_unchanged():
    assert len(RAW[V4]) == len(RAW[V3]) == 60
    for move_id in RAW[V4]:
        if move_id.startswith("C2.3"):
            a, b = RAW[V3][move_id], RAW[V4][move_id]
            assert a["learner_response_policy"] == b["learner_response_policy"]
            assert a["required_content_refs"] == b["required_content_refs"]
    for ped in ("P1", "P2", "P3"):
        assert "intersect" not in RAW[V4][f"C2.3-{ped}-M01"]["exact_delivery"].lower()
        assert "intersect" not in RAW[V4][f"C2.3-{ped}-M02"]["exact_delivery"].lower()
    assert "intersect" in RAW[V4]["C2.3-P1-M03"]["exact_delivery"].lower() and "intersect" in RAW[V4]["C2.3-P3-M03"]["exact_delivery"].lower()


def test_the_audit_still_finds_no_foreign_evidence_in_v4():
    assert [r["move"] for r in audit.audit(V4) if r["foreign_in_facts"] or r["foreign_in_prompts"]] == []


def test_v2_and_v3_files_are_byte_identical():
    studies = ROOT / "src/solo_harness/studies"
    assert hashlib.sha256((studies / "controlled_c2_contracts.json").read_bytes()).hexdigest() == "c174aee42768504036fe3e027754c32d82ace14e03b6032a284eae02293068dd"
    assert hashlib.sha256((studies / "controlled_c2_contracts_v3.json").read_bytes()).hexdigest() == "e16748d69f0f441e5a376a51b10b49086bf20d58761b283314d093644ef3c384"


def test_the_check_can_detect_the_defect_v3_m01_prompts_do_mention_the_method():
    for ped in ("P1", "P2", "P3"):
        _, tutor, judge = audit.prompts(V3, RAW[V3][f"C2.3-{ped}-M01"], False)
        assert "intersect" in tutor.lower() and "intersect" in judge.lower()
