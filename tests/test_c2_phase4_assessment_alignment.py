"""C2 Phase 4: assessment alignment findings, pinned.  The assessment bank is UNCHANGED (approval gate): these tests record what the bank covers and
what it reuses, verify the PROPOSED replacement items mathematically, and check that the existing subjective rubric separates the score levels.
They never modify the bank, the scoring rules or the progression logic."""
import hashlib
import json
import runpy
from pathlib import Path

import pytest

from solo_harness.runtime import parity_grid as pg
from solo_harness.runtime.controlled_executor import contract

ROOT = Path(__file__).resolve().parents[1]
BANK_FILE = ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json"
BANK = json.loads(BANK_FILE.read_text())
V2, V3 = "EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3"
EVIDENCE = ROOT / "docs/audits/c2/phase4/evidence"


def test_the_active_c2_bank_is_unchanged_pending_approval():
    assert hashlib.sha256(BANK_FILE.read_bytes()).hexdigest() == "43c737592c17ba97a3d3263e0449345d8e66fbe2677b938e3adc4aeed792f7c4"
    assert BANK["blueprint"]["questions_per_set"] == {"mcq": 3, "subjective": 1}
    assert BANK["scoring"]["existing_v05_scoring_gate_reference"]["mcq_correct_minimum"] == 2
    assert BANK["scoring"]["existing_v05_scoring_gate_reference"]["subjective_points_minimum"] == 1
    assert BANK["scoring"]["subjective"]["possible_points"] == [0, 1, 2, None]


# Objectives (V3 legend) and the assessment items that actually evidence them (judgement recorded in C2_ASSESSMENT_ALIGNMENT_REPORT.md).
ASSESSED = {"C2.1.O02": {"MCQ1"}, "C2.2.O06": {"MCQ2"}, "C2.3.O02": {"MCQ2"}, "C2.4.O01": {"MCQ3", "SUB1"}, "C2.4.O02": {"MCQ3", "SUB1"},
            "C2.4.O04": {"SUB1"}, "C2.4.O05": {"SUB1"}}


def test_coverage_matrix_is_pinned_23_objectives_7_assessed_16_not():
    legend = {ref for cell in contract("C2", V3)["subsections"].values() for ref in cell["content_reference_legend"]}
    assert len(legend) == 23 and set(ASSESSED) <= legend
    unassessed = legend - set(ASSESSED)
    assert len(unassessed) == 16
    # the skills the learner is taught and asked to perform in P2 but never assessed
    assert {"C2.2.O03", "C2.2.O04", "C2.2.O05", "C2.3.O03", "C2.3.O04"} <= unassessed


def test_every_objective_is_taught_before_it_is_assessed_and_practised_in_p2():
    for sub, cell in contract("C2", V3)["subsections"].items():
        for ref in cell["content_reference_legend"]:
            for ped in ("P1", "P2", "P3"):
                assert any(ref in m["required_content_refs"] for m in cell["moves_by_pedagogy"][ped]), (ref, ped)      # all pedagogies teach every objective


def _mcq(sid, qid):
    return next(q for q in BANK["sets"][sid]["public"]["mcqs"] if q["id"] == qid)


def test_every_keyed_mcq2_answer_is_the_recomputed_failed_pair():
    for sid in "ABC":
        q = _mcq(sid, "MCQ2")
        chk = pg.check(pg.parse_grid(q["grid"]))
        pair = {f"R{i + 1}" for i in chk["failed_rows"]} | {f"C{j + 1}" for j in chk["failed_cols"]}
        key = next(p["correct_option_id"] for p in BANK["sets"][sid]["private"]["mcqs"] if p["id"] == "MCQ2")
        keyed = next(o["text"] for o in q["options"] if o["id"] == key)
        assert set(keyed.replace(" and ", " ").split()) == pair and len(pair) == 2


def test_documented_reuse_of_teaching_examples_in_the_bank():
    """Pinned facts (C2-011): Set A repeats teaching cases; under V3 the new C2.3 example pair is a distractor in Set C."""
    assert "positions 2 and 5" in _mcq("A", "MCQ1")["stem"]                                       # the C2.1 two-flip teaching case
    assert "R1C1" in _mcq("A", "MCQ3")["stem"] and "R1C2" in _mcq("A", "MCQ3")["stem"]            # the C2.4 same-row teaching case
    keyed_a = next(o["text"] for o in _mcq("A", "MCQ2")["options"]
                   if o["id"] == next(p["correct_option_id"] for p in BANK["sets"]["A"]["private"]["mcqs"] if p["id"] == "MCQ2"))
    assert keyed_a == "R1 and C2"                                                                  # equals the C2.2 example's failed pair (R1, C2)
    assert contract("C2", V3)["fixed_cases"]["C2.3"]["receiver_corruption"]["failed_groups"] == ["R2", "C3"]
    assert "R2 and C3" in [o["text"] for o in _mcq("C", "MCQ2")["options"]]                         # V3's C2.3 pair is a distractor in Set C
    assert "R2 and C3" not in [o["text"] for o in _mcq("A", "MCQ2")["options"]]


def test_the_subjective_rubric_separates_the_score_levels_and_guards_the_known_misconceptions():
    for sid in "ABC":
        rubric = BANK["sets"][sid]["private"]["subjective_resolved"]["contract"]
        assert set(rubric["score_anchor"]) == {"0", "1", "2"}
        assert "at least two of the three patterns" in rubric["score_anchor"]["1"]                  # partial credit
        assert "all three patterns" in rubric["score_anchor"]["2"] and "does not guarantee unique localization" in rubric["score_anchor"]["2"]
        assert rubric["legitimate_alternative_explanations"]                                         # equivalent wording is accepted
        joined = " ".join(rubric["material_invalidators"]).lower()
        assert "misses every two-bit error" in joined and "automatically guarantees both flipped positions" in joined    # conceptual errors
        assert any("passing affected" in b.lower() for b in rubric["full_credit_blockers"])           # a check-outcome (arithmetic/labeling) slip blocks full credit
        assert "not an incorrect" in rubric["judge_instruction"].lower() or "null" in rubric["judge_instruction"].lower()


# ----------------------------------------------------------------------------- the PROPOSED items (not wired in): mathematical verification
@pytest.fixture(scope="module")
def proposal():
    import contextlib, io
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        runpy.run_path(str(EVIDENCE / "propose_assessment_items.py"))
    return json.loads(buffer.getvalue())


def test_proposed_construction_and_localization_items_are_mathematically_correct_and_not_teaching_reuse(proposal):
    assert set(proposal) == {"A", "B", "C"}
    bottoms = set()
    for sid, item in proposal.items():
        data = pg.parse_grid(item["data_grid"])
        full = pg.encode(data)
        assert pg.format_grid(full) == item["complete_grid"] and pg.check(full)["valid"]
        options = item["construction"]
        assert options["correct"] == " / ".join(item["complete_grid"]) and len(set(options.values())) == 4
        assert sum(pg.check(pg.parse_grid(v.split(" / ")))["valid"] for v in options.values()) == 1          # exactly one valid grid among the options
        assert item["data_grid"] != ["101", "010"] and item["complete_grid"][-1] != "1111"                    # not the C2.2 teaching grid
        bottoms.add(item["complete_grid"][-1])
        received = pg.parse_grid(item["received_grid"])
        cell = pg.locate_single(received)
        assert pg.label(cell) == item["flipped_cell"] and pg.correct(received, cell) == full
        assert item["flipped_cell"] not in {"R1C2", "R2C3"}                                                   # neither C2.2's nor C2.3's example cell
        assert len(set(item["localization"].values())) == 4 and item["localization"]["correct"] == f"The flipped cell is {item['flipped_cell']}; reverse that bit."
        assert not {"R1C2", "R2C3"} & set(__import__("re").findall(r"R\dC\d", " ".join(item["localization"].values())))   # no distractor is a teaching cell
    assert len(bottoms) == 3
