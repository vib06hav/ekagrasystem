"""C2 Phase 4.1: the CANDIDATE versioned assessment bank (Option A).  The active bank is untouched and the candidate is inactive; these tests prove
the candidate's mathematics, parallelism, coverage and inertness.  No scoring, pass-rule or progression code is touched."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from solo_harness.runtime import parity_grid as pg
from solo_harness.runtime.fixed_assessment import FixedAssessmentError, validate_fixed_bank

ROOT = Path(__file__).resolve().parents[1]
ACTIVE_FILE = ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json"
CAND_FILE = ROOT / "src/solo_harness/studies/c2_assessment_bank_v2_candidate.json"
ACTIVE, CAND = json.loads(ACTIVE_FILE.read_text()), json.loads(CAND_FILE.read_text())
SETS = "ABC"
TEACH_ROWS = ["101", "010"]


def mcq(bank, sid, qid, side="public"):
    return next(q for q in bank["sets"][sid][side]["mcqs"] if q["id"] == qid)


def keyed_text(bank, sid, qid):
    key = mcq(bank, sid, qid, "private")["correct_option_id"]
    return next(o["text"] for o in mcq(bank, sid, qid)["options"] if o["id"] == key)


# ------------------------------------------------------------------------------------------------------------------------ inertness
def test_the_active_bank_is_byte_identical_and_the_candidate_is_reproducible():
    assert hashlib.sha256(ACTIVE_FILE.read_bytes()).hexdigest() == "43c737592c17ba97a3d3263e0449345d8e66fbe2677b938e3adc4aeed792f7c4"
    assert subprocess.run([sys.executable, str(ROOT / "tools/research/build_c2_assessment_bank_v2.py"), "--check"],
                          env={"PYTHONPATH": str(ROOT / "src"), "PATH": ""}, capture_output=True).returncode == 0
    assert CAND["supersedes"]["sha256"] == hashlib.sha256(ACTIVE_FILE.read_bytes()).hexdigest()


def test_the_candidate_cannot_be_loaded_by_the_current_validator_so_it_cannot_be_activated_by_accident():
    assert CAND["status"].startswith("CANDIDATE__INACTIVE") and CAND["schema_version"] != ACTIVE["schema_version"]
    with pytest.raises(FixedAssessmentError):
        validate_fixed_bank(CAND, "C2")
    validate_fixed_bank(ACTIVE, "C2")                                                           # the active bank still validates
    # Phase 4.2 supersedes the Phase 4.1 "nothing references it" guard: the runtime may reference the file in exactly ONE place, the pinned
    # candidate registry of fixed_assessment.py (explicit opt-in loading).  Nothing else may mention it, so nothing can select it by accident.
    referrers = sorted(p.name for p in (ROOT / "src/solo_harness").rglob("*.py") if "c2_assessment_bank_v2" in p.read_text())
    assert referrers == ["fixed_assessment.py"]


def test_set_ids_and_bank_version_are_distinct_from_the_active_bank():
    assert {CAND["sets"][s]["set_id"] for s in SETS} == {f"C2B2-SET-{s}" for s in SETS}
    assert not {CAND["sets"][s]["set_id"] for s in SETS} & {ACTIVE["sets"][s]["set_id"] for s in SETS}
    assert CAND["bank_version"] == "C2_BANK_V2" and "bank_version" not in ACTIVE


# --------------------------------------------------------------------------------- format, scoring, progression and SUB1 are unchanged
def test_format_scoring_pass_rule_and_subjective_are_carried_over_unchanged():
    assert CAND["blueprint"]["questions_per_set"] == ACTIVE["blueprint"]["questions_per_set"] == {"mcq": 3, "subjective": 1}
    assert CAND["scoring"] == ACTIVE["scoring"] and CAND["randomization"] == ACTIVE["randomization"] and CAND["exposure_and_isolation"] == ACTIVE["exposure_and_isolation"]
    for s in SETS:
        assert CAND["sets"][s]["public"]["subjective"] == ACTIVE["sets"][s]["public"]["subjective"]
        assert CAND["sets"][s]["private"]["subjective_resolved"] == ACTIVE["sets"][s]["private"]["subjective_resolved"]
        assert [q["id"] for q in CAND["sets"][s]["public"]["mcqs"]] == ["MCQ1", "MCQ2", "MCQ3"]
        for qid in ("MCQ1", "MCQ2", "MCQ3"):
            options = mcq(CAND, s, qid)["options"]
            assert [o["id"] for o in options] == list("ABCD") and len({o["text"] for o in options}) == 4
            assert keyed_text(CAND, s, qid) == mcq(CAND, s, qid, "private")["correct_answer"]
        assert "oracle" not in json.dumps(CAND["sets"][s]["public"]) and "correct_option_id" not in json.dumps(CAND["sets"][s]["public"])


def test_mcq1_changes_only_in_set_a_and_still_recomputes():
    for s in "BC":
        assert mcq(CAND, s, "MCQ1") == mcq(ACTIVE, s, "MCQ1") and mcq(CAND, s, "MCQ1", "private") == mcq(ACTIVE, s, "MCQ1", "private")
    a = mcq(CAND, "A", "MCQ1")
    assert "positions 3 and 5" in a["stem"] and "positions 2 and 5" not in a["stem"]
    oracle = mcq(CAND, "A", "MCQ1", "private")["oracle"]
    frame = [int(x) for x in oracle["valid_complete_frame"]]
    for position in oracle["flipped_positions_1_based"]:
        frame[position - 1] ^= 1
    assert oracle["flipped_positions_1_based"] == [3, 5] and "".join(map(str, frame)) == oracle["received_frame"] and sum(frame) % 2 == 0 and oracle["result"] == "PASS"
    assert keyed_text(CAND, "A", "MCQ1") == keyed_text(ACTIVE, "A", "MCQ1")                       # same key text, new case


# ------------------------------------------------------------------------------------------------- mathematics of MCQ2' and MCQ3'
@pytest.mark.parametrize("sid", SETS)
def test_mcq2_localize_and_correct_is_mathematically_correct_with_exactly_one_defensible_option(sid):
    q, p = mcq(CAND, sid, "MCQ2"), mcq(CAND, sid, "MCQ2", "private")
    received = pg.parse_grid(q["grid"])
    cell = pg.locate_single(received)
    label = pg.label(cell)
    valid = pg.parse_grid(p["oracle"]["valid_grid"])
    assert pg.check(valid)["valid"] and pg.correct(received, cell) == valid and p["oracle"]["flipped_position"] == label
    assert received[cell[0]][cell[1]] == 1 and valid[cell[0]][cell[1]] == 0                         # the correction is 1 -> 0, as in the C2.3 teaching case
    chk = pg.check(received)
    assert p["oracle"]["failed_rows"] == [f"R{i + 1}" for i in chk["failed_rows"]] and p["oracle"]["failed_columns"] == [f"C{j + 1}" for j in chk["failed_cols"]]
    texts = [o["text"] for o in q["options"]]
    correct = f"The flipped cell is {label}; reverse that bit."
    assert texts.count(correct) == 1 and keyed_text(CAND, sid, "MCQ2") == correct
    wrong_cells = [t for t in texts if t != correct and "reverse that bit" in t]
    assert len(wrong_cells) == 2 and all(label not in t for t in wrong_cells)                       # two wrong cells, each differs from the real one
    assert sum("leave it" in t and label in t for t in texts) == 1                                  # right cell, wrong action
    assert not {"R1C2", "R2C3"} & set(__import__("re").findall(r"R\dC\d", " ".join(texts)))         # no teaching cell anywhere in the options


@pytest.mark.parametrize("sid", SETS)
def test_mcq3_construct_the_grid_is_mathematically_correct_with_exactly_one_valid_option(sid):
    q, p = mcq(CAND, sid, "MCQ3"), mcq(CAND, sid, "MCQ3", "private")
    data = pg.parse_grid(p["oracle"]["data_grid"])
    full = pg.encode(data)
    assert pg.format_grid(full) == p["oracle"]["complete_grid"] and " / ".join(p["oracle"]["data_grid"]) in q["stem"]
    valid_options = []
    for option in q["options"]:
        grid = pg.parse_grid(option["text"].split(" / "))
        if pg.check(grid)["valid"] and pg.parse_grid(option["text"].split(" / "))[:2] and [r[:3] for r in grid[:2]] == data:
            valid_options.append(option["text"])
    assert valid_options == [keyed_text(CAND, sid, "MCQ3")] == [" / ".join(p["oracle"]["complete_grid"])]     # one valid grid; every distractor breaks a group
    for option in q["options"]:
        assert [r[:3] for r in pg.parse_grid(option["text"].split(" / "))[:2]] == data              # the data bits are never what differs


def test_no_new_item_reuses_a_teaching_example():
    teaching_full = ["1010", "0101", "1111"]
    for sid in SETS:
        p3, p2 = mcq(CAND, sid, "MCQ3", "private")["oracle"], mcq(CAND, sid, "MCQ2", "private")["oracle"]
        assert p3["complete_grid"] != teaching_full and not any(row in TEACH_ROWS for row in p3["data_grid"]) and p3["complete_grid"][-1] != "1111"
        assert p2["flipped_position"] not in {"R1C2", "R2C3"} and p2["valid_grid"] != teaching_full
        assert {"R1", "C2"} != set(p2["failed_rows"] + p2["failed_columns"]) != {"R2", "C3"}       # not the C2.2 or C2.3 failed pair
    keyed = {sid: tuple(mcq(CAND, sid, "MCQ2", "private")["oracle"]["failed_rows"] + mcq(CAND, sid, "MCQ2", "private")["oracle"]["failed_columns"]) for sid in SETS}
    assert len(set(keyed.values())) == 3                                                           # the sets differ from one another too


def test_sets_are_parallel_in_difficulty_profile():
    profiles = [mcq(CAND, s, "MCQ3", "private")["oracle"]["profile"] for s in SETS]
    assert all(p == profiles[0] | {"bottom_row_ones": p["bottom_row_ones"]} for p in profiles) and len({json.dumps(p, sort_keys=True) for p in profiles}) == 1
    for qid in ("MCQ2", "MCQ3"):
        shapes = {tuple(sorted(mcq(CAND, s, qid, "private")["option_feedback"].values())) for s in SETS}
        assert len(shapes) == 1                                                                    # the same four distractor categories in every set
    assert len({mcq(CAND, s, "MCQ3", "private")["oracle"]["complete_grid"][-1] for s in SETS}) == 3
    types = {pg.locate_single(pg.parse_grid(mcq(CAND, s, "MCQ2")["grid"])) for s in SETS}
    assert all(cell[0] < 2 and cell[1] < 3 for cell in types)                                      # every flipped cell is a DATA cell in every set


# ---------------------------------------------------------------------------------------------------------------------------- coverage
def test_coverage_of_the_taught_and_practised_skills_after_the_proposal():
    covered = {"row parity bits": "MCQ3", "column parity bits": "MCQ3", "corner parity bit": "MCQ3", "localize a single-bit error": "MCQ2",
               "correct an identified error": "MCQ2", "two-bit limitations": "SUB1", "single-parity even-flip limitation": "MCQ1"}
    slots = {s["slot"]: s for s in CAND["blueprint"]["slots"]}
    assert slots["MCQ3"]["role"] == "parity_grid_construction" and "corner" in slots["MCQ3"]["evidence"] and "row-checking" in slots["MCQ3"]["evidence"] and "column-checking" in slots["MCQ3"]["evidence"]
    assert slots["MCQ2"]["role"] == "single_cell_localization_and_correction" and "reverse" not in slots["MCQ2"]["evidence"] and "intersection" in slots["MCQ2"]["evidence"]
    assert slots["SUB1"]["role"] == "comparison_of_two_bit_error_patterns" and set(covered.values()) <= set(slots)
    assert "C2.3.O05" in CAND["blueprint"]["c2_3_o05_decision"] and "NOT a scored item" in CAND["blueprint"]["c2_3_o05_decision"]
