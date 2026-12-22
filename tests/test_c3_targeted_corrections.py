"""Targeted corrections after the first held-out Judge trial (H07, H08, H09, H11, H13; H04 documented). Offline and deterministic: no provider
is contacted. The prompt cannot be unit-tested for model behaviour, so these tests pin its wording and show what the UNCHANGED backend validator
accepts or rejects for Judge outputs shaped like the trial failures. Where the backend cannot decide, the test says so."""
import copy
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_c3_v17 import _fx, _judge, bank, needs_v17   # noqa: F401  (bank is a fixture)
from test_c3_judge_prompt_refinement import _system

from solo_harness.runtime import c3_contract_judge as c3

ROOT = Path(__file__).resolve().parents[1]
HELD = ROOT / "local-artifacts" / "c3_content_development" / "v1_7" / "calibration" / "benchmark_v1_7_heldout.json"
needs_held = pytest.mark.skipif(not HELD.is_file(), reason="private held-out benchmark not installed")
spec = importlib.util.spec_from_file_location("c3cal2", ROOT / "scripts" / "c3_judge_calibration.py")
cal = importlib.util.module_from_spec(spec); spec.loader.exec_module(cal)


def held(): return {c["case_id"]: c for c in json.loads(HELD.read_text())["cases"]}


def part(text, n): return re.search(rf"(?:^|\n){n}\. (.*?)(?=\n\d\. |\Z)", text, re.S).group(1)


def cells(text): return ["R%sC%s" % x for x in re.findall(r"R(\d)C(\d)", text)]


def synthetic(bank, base_n, response, patch):
    f = copy.deepcopy(_fx(bank, "A", base_n)); f["response_text"] = response; patch(f["intended_judgment"]); return f


# ===================================================================================================== prompt wording
@needs_v17
def test_the_prompt_carries_each_targeted_clarification(bank):
    text = _system(bank)
    for needle in ("a cell mentioned in Part 1 is never the Part 2 or Part 3 example", "including a malformed one such as `R12`", "never drop, repair or guess a name",
                   "makes that example unreadable", "`ambiguous_or_unreadable_evidence`", "This adds no hold the contract does not already have",           # H13
                   "Recount before you decide E1 and E2", "the rows with an odd count are exactly the failed row", "not just the single intersection cell",
                   "from this recount, not from how the sentence sounds", "never report a decision that your own recount contradicts",                  # H07/H09
                   "Decide M and A first, then N", "N is satisfied with `justified_by` = `mechanism`", "while M and A are satisfied and the conclusion is stated",  # H08 N
                   "\"the grid I was given\"", "mean `observed_checks`",                                                                                  # H08 A
                   "`parts` is an empty list", "`parts` may be non-empty only when `classification` is not `none`"):                                     # H11
        assert needle in text, needle
    assert "adds no element, threshold or hold" in text and c3.SCORING_FORMULA_R2.startswith("points = 2 if (M and A and E3a and E3b and N)")


# ===================================================================================================== H13: invalid cell reference
def test_r12_is_not_a_readable_cell_and_an_example_with_it_is_unreadable_not_valid():
    assert c3.read_cell("R12") is None and c3.read_example(["R12", "R2C2", "R1C2"])[0] == "unreadable"
    assert c3.read_example(["R4C1", "R2C2"])[0] == "out_of_range"               # well-formed but outside the grid: invalid example, scored
    assert c3.e1_valid(["R12", "R2C2", "R1C2"], 2, 1) is False


@needs_v17
@needs_held
def test_h13_the_backend_requires_the_hold_when_r12_is_reported_and_accepts_it(bank):
    c = held()["B-H13_unreadable_cell_name"]
    assert "R12" in part(c["learner_response"], 2) and c["expected"]["hold"] == "ambiguous_or_unreadable_evidence"
    f = _fx(bank, "B", 12)                                                      # blank fixture: only the response and the Judge fields change
    def report(d, hold):
        d["elements"]["E1"].update(decision="not_satisfied", cells_read=["R12", "R2C2", "R1C2"], cell_reading="unreadable")
        if hold: d["subjective_points"] = None; d["contradiction"].update(classification="ambiguous_or_unreadable_evidence", parts=["part2"], explanation="R12 is not a cell")
    f2 = copy.deepcopy(f); f2["response_text"] = c["learner_response"]
    assert _judge(bank, "B", f2, lambda d: report(d, True))[0] == []
    scored = _judge(bank, "B", f2, lambda d: report(d, False))[0]
    assert any("ambiguous_or_unreadable_evidence" in p for p in scored)         # reporting R12 but scoring anyway is refused


@needs_v17
@needs_held
def test_h13_silently_dropping_r12_is_a_gap_only_the_prompt_closes(bank):
    """Characterisation of an UNCHANGED backend limit (reported for owner decision): the backend sees only cells_read, so a Judge that
    omits 'R12' from it cannot be detected without scanning the learner's text. The prompt now forbids dropping names."""
    c = held()["B-H13_unreadable_cell_name"]; f = copy.deepcopy(_fx(bank, "B", 12)); f["response_text"] = c["learner_response"]
    dropped = lambda d: d["elements"]["E1"].update(decision="not_satisfied", cells_read=["R2C2", "R1C2"], cell_reading="valid_names")
    assert not any("R12" in p for p in _judge(bank, "B", f, dropped)[0])


# ===================================================================================================== H07 / H09: extraction and recount
@needs_held
@pytest.mark.parametrize("cid", ["C-H07_cells_after_the_conclusion", "B-H09_counts_contradict_named_cells"])
def test_parenthesised_and_trailing_cells_are_extracted_and_recount_to_a_valid_alternative_history(cid, bank=None):
    c = held()[cid]; named = cells(part(c["learner_response"], 2))
    assert len(named) == 3
    fr, fc = {"B": (2, 1), "C": (2, 3)}[c["assessment_set"]]
    assert c3.e1_valid(named, fr, fc) is True and c["expected"]["E1"] == "satisfied"
    rows, cols = c3.parity([c3.read_cell(n) for n in named]); assert rows == [fr] and cols == [fc]


@needs_v17
@needs_held
@pytest.mark.parametrize("cid,sid", [("C-H07_cells_after_the_conclusion", "C"), ("B-H09_counts_contradict_named_cells", "B")])
def test_a_judge_that_extracts_the_cells_but_decides_e1_not_satisfied_is_rejected_by_the_recount(bank, cid, sid):
    c = held()[cid]; named = cells(part(c["learner_response"], 2))
    f = copy.deepcopy(_fx(bank, sid, 12)); f["response_text"] = c["learner_response"]
    def wrong(d): d["elements"]["E1"].update(decision="not_satisfied", cells_read=named, cell_reading="valid_names", evidence="the example")
    assert any("E1 decision disagrees" in p for p in _judge(bank, sid, f, wrong)[0])
    def right(d): d["elements"]["E1"].update(decision="satisfied", cells_read=named, cell_reading="valid_names", evidence="the example"); d["subjective_points"] = 1
    assert not any("E1 decision disagrees" in p for p in _judge(bank, sid, f, right)[0])


@needs_held
def test_every_heldout_e1_and_e2_label_agrees_with_an_independent_recount_of_the_extracted_cells(bank=None):
    fixed = {"A": (1, 2), "B": (2, 1), "C": (2, 3)}
    for c in held().values():
        fr, fc = fixed[c["assessment_set"]]; p2 = cells(part(c["learner_response"], 2)) if "\n2. " in "\n" + c["learner_response"] else []
        p3 = cells(part(c["learner_response"], 3)) if "\n3. " in "\n" + c["learner_response"] else []
        assert (c["expected"]["E1"] == "satisfied") == c3.e1_valid(p2, fr, fc), c["case_id"]
        assert (c["expected"]["E2"] == "satisfied") == c3.e2_valid(p3), c["case_id"]


# ===================================================================================================== evidence quote vs cells_read
def test_evidence_naming_cells_must_agree_with_cells_read_in_the_harness_diagnostic():
    out = lambda ev, cr: {"elements": {"E1": {"evidence": ev, "cells_read": cr}, "E2": {"evidence": "", "cells_read": []}}}
    assert cal.consistency_flags(out("consider R2C1, R3C1 and R3C3 flipping", [])) == ["E1: evidence names cells that are not in cells_read"]
    assert cal.consistency_flags(out("consider R2C1, R3C1 and R3C3 flipping", ["R2C1", "R3C1"])) != []
    assert cal.consistency_flags(out("consider R2C1, R3C1 and R3C3 flipping", ["R2C1", "R3C1", "R3C3"])) == []


# ===================================================================================================== H08: A and N
H08_TOGGLE = "Every flipped bit sits in exactly one row and one column, so it switches the parity check of that row and of that column and of no other line."
H08_CANCEL = ("Put a second flip into that same row and the row's parity switches back, ending on a clean pass; the two changes cancel each other, which is why a "
              "pattern giving every row and every column an even number of flips shows no failed check at all.")


def h08_patch(about="observed_checks", n_decision="satisfied", n_by="mechanism"):
    sentences = [("R1", 1, "fails", "R1 receives 1 flip and fails"), ("C2", 1, "fails", "C2 receives 1 flip and fails"),
                 ("R3", 2, "passes", "R3 receives 2 flips and passes"), ("C4", 2, "passes", "C4 receives 2 flips and passes")]
    def patch(d):
        d["elements"]["E1"].update(decision="not_satisfied", cells_read=[], cell_reading="none", evidence="")
        d["elements"]["E2"].update(decision="not_satisfied", cells_read=[], cell_reading="none", evidence="")
        d["mechanism"].update(explained="satisfied", toggle={"decision": "satisfied", "quote": H08_TOGGLE}, cancel={"decision": "satisfied", "quote": H08_CANCEL},
                              applied_decision="satisfied", applied=[{"line": l, "flip_count": n, "outcome": o, "about": about, "quote": q} for l, n, o, q in sentences])
        stated = "It is odd, since both failed lines are odd, but one flip, three flips or more would all look alike here."
        d["number_conclusion"].update(decision=n_decision, stance="odd_and_undetermined", justified_by=n_by if n_decision == "satisfied" else "none", evidence=stated)
        d["subjective_points"] = 2 if n_decision == "satisfied" else 1
    return patch


@needs_v17
@needs_held
def test_h08_the_mechanism_route_gives_2_when_a_is_labelled_observed_checks(bank):
    c = held()["A-H08_counts_without_named_cells"]
    assert cells(part(c["learner_response"], 2)) == [] and cells(part(c["learner_response"], 3)) == []
    problems, score = _judge(bank, "A", synthetic(bank, 3, c["learner_response"], h08_patch()))
    assert problems == [] and score == 2                                         # the existing R2 contract supports 2 here (not forced: the validator derives it)


@needs_v17
@needs_held
def test_h08_labelling_the_counts_as_part2_example_without_named_cells_is_rejected(bank):
    c = held()["A-H08_counts_without_named_cells"]
    problems, _ = _judge(bank, "A", synthetic(bank, 3, c["learner_response"], h08_patch(about="part2_example")))
    assert any("applied_decision disagrees" in p for p in problems)             # what the first run did


@needs_v17
@needs_held
def test_h08_n_unsatisfied_with_m_and_a_verified_is_accepted_but_scores_1_so_the_loss_is_judge_side(bank):
    c = held()["A-H08_counts_without_named_cells"]
    problems, score = _judge(bank, "A", synthetic(bank, 3, c["learner_response"], h08_patch(n_decision="not_satisfied")))
    assert problems == [] and score == 1


# ===================================================================================================== H11 / contradiction schema
def test_contradiction_parts_only_allow_part1_part2_part3():
    base = {"classification": "none", "parts": [], "retraction_applied": True, "explanation": "retracted"}
    assert c3.Contradiction.model_validate(base).parts == []
    with pytest.raises(Exception):
        c3.Contradiction.model_validate(dict(base, parts=["part4"]))
    with pytest.raises(Exception):
        c3.Contradiction.model_validate(dict(base, classification="retraction"))


@needs_v17
@needs_held
def test_h11_a_retraction_is_none_with_empty_parts_and_never_a_hold(bank):
    c = held()["A-H11_retracted_alternative_history"]
    assert "retract" in part(c["learner_response"], 2) and c["expected"]["hold"] is None and c["label_status"] == "needs_human_reference"
    f = copy.deepcopy(_fx(bank, "A", 11)); f["response_text"] = c["learner_response"]
    def retract(parts):
        def d_(d):
            d["subjective_points"] = 1; d["contradiction"].update(classification="none", parts=parts, explanation="retracted 'exactly one'", retraction_applied=True)
            d["number_conclusion"].update(decision="satisfied", stance="odd_and_undetermined", justified_by="valid_example", evidence="the number is odd but unsettled")
            d["elements"]["E1"].update(decision="satisfied")
        return d_
    bad = _judge(bank, "A", f, retract(["part2"]))[0]
    assert any("contradiction.parts must be empty" in p for p in bad)           # the trial's output shape
    good = _judge(bank, "A", f, retract([]))[0]
    assert not any("parts" in p or "review hold" in p for p in good)


# ===================================================================================================== H04: documented, not forced
@needs_held
def test_h04_is_supported_by_the_formula_but_stays_a_human_review_case():
    c = held()["C-H04_cancellation_without_example_cells"]; e = c["expected"]
    flag = lambda k: e[k] == "satisfied"
    assert c3.score_r2(flag("E1"), flag("E2"), flag("E3a"), flag("E3b"), flag("M"), flag("A"), flag("N")) == 2 == e["score"]
    assert c["label_status"] == "needs_human_reference" and {"M", "N"} <= set(c["human_reference_required_for"]) and "human must confirm" in c["note"]
    assert cells(part(c["learner_response"], 2)) == []                           # no named cells: only the mechanism route can reach 2
