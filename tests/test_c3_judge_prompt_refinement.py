"""C3 V1.7 Judge prompt refinement after the first 12-case calibration trial. Local and deterministic: no provider or model is
called. Model behaviour cannot be unit-tested, so these tests (a) pin the wording the Judge is given, (b) show what the UNCHANGED
backend validator accepts and rejects for Judge outputs shaped like the trial failures, and (c) cover the calibration-harness
diagnostics. Where the backend deliberately cannot decide (semantic M, reason-vs-field agreement, evidence cells missing from
cells_read) the test says so and records the current behaviour. Not calibration evidence."""
import copy
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_c3_v17 import V16_FILE, V17_FILE, _fx, _judge, bank, needs_v17   # noqa: F401  (bank is a fixture)

from solo_harness.runtime import c3_contract_judge as c3

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "local-artifacts" / "c3_content_development" / "v1_7" / "calibration" / "benchmark_v1_7.json"
needs_bench = pytest.mark.skipif(not BENCH.is_file(), reason="private calibration benchmark is not installed")
spec = importlib.util.spec_from_file_location("c3cal", ROOT / "scripts" / "c3_judge_calibration.py")
cal = importlib.util.module_from_spec(spec); spec.loader.exec_module(cal)

TALLY = "R1 holds 1 flip so it fails; C2 holds 1 flip so it fails; R2 holds 2 flips so it passes; C3 holds 2 flips so it passes."
CANCEL = "A second flip in the same row turns that row back to passing, so a pattern with an even number of flips in every row and column passes every check."


def _sub(bank, sid="A"): return bank["sets"][sid]["private"]["subjectives_resolved"][0], bank["sets"][sid]["public"]["subjectives"][0]["prompt"]


def _system(bank):
    sub, prompt = _sub(bank)
    return c3.judge_messages({}, sub, prompt, "x")[0].content.split("\n\n[V051_BLIND_SUBJECTIVE_JUDGE_CONTEXT]\n")[0]


def _bench():
    return {c["case_id"]: c for c in json.loads(BENCH.read_text())["cases"]}


# ===================================================================================================== prompt wording
@needs_v17
def test_the_r2_request_carries_the_working_procedure_with_every_requested_clarification(bank):
    text = _system(bank)
    assert "[R2_WORKING_PROCEDURE]" in text and "adds no element, threshold or hold" in text
    for needle in ("Step 0 - extract before you decide", "in parentheses, after a conclusion", "the matching `cells_read` must contain them",          # D
                   "A tally of one-flip and two-flip outcomes is NOT a cancel explanation", '"R2 holds 2 flips so it passes."',                        # M
                   "cannot serve as both the cancel quote and the application claim",
                   "Use `observed_checks` for a claim about the observed", "`part2_example` only when Part 2 names cells", "`part3_example` only when Part 3 names cells",   # A
                   "Do not use `observed_checks` as a workaround", "never infer cell evidence from a general mechanism",
                   "the receiver cannot conclude that exactly one bit flipped", "`odd_and_undetermined`", "`at_least_one_undetermined`",                  # N
                   "EITHER a valid example (E1) OR a verified mechanism M together with application A", "E1 is not required when the second route holds",
                   "Do not combine statements from different parts",
                   "including parentheses and text after the main conclusion", "An explicit retraction removes the hold", "Do not create any other hold",   # hold
                   "must agree", "must not be satisfied"):                                                                                               # consistency
        assert needle in text, needle


@needs_v17
def test_the_refinement_adds_no_label_answer_key_or_whole_benchmark_response_to_the_prompt(bank):
    text = _system(bank)
    for forbidden in ("intended_score", "offline_test_fixtures", "expected_score", "reference_answer", "needs_human_reference", "A-genuine", "B-minor_cell"):
        assert forbidden not in text
    if BENCH.is_file():
        for case in (c for c in _bench().values() if c["learner_response"].strip()):
            assert case["learner_response"] not in text and case["learner_response"][:120] not in text


@needs_v17
def test_the_prompt_leaves_the_minor_cell_name_case_unresolved_and_does_not_award_it_credit(bank):
    text = _system(bank)
    assert "do not add words the learner did not write" in text and "except as the contract already permits" in text
    if BENCH.is_file():
        case = _bench()["B-minor_cell_name_error"]
        assert case["label_status"] == "needs_human_reference" and "N" in case["human_reference_required_for"]


@needs_v17
def test_only_r2_requests_get_the_procedure_and_r1_requests_are_unchanged():
    if not V16_FILE.is_file():
        pytest.skip("V1.6 bank not installed")
    v16 = json.loads(V16_FILE.read_bytes()); sub, prompt = _sub(v16)
    r1 = c3.judge_messages({}, sub, prompt, "x")[0].content
    assert "[R2_WORKING_PROCEDURE]" not in r1 and r1.startswith(c3._SYSTEM_TEXT)


@needs_v17
def test_scoring_rule_text_thresholds_and_bank_contract_are_unchanged(bank):
    assert c3.SCORING_FORMULA_R2 == "points = 2 if (M and A and E3a and E3b and N) else 1 if (E1 or E2 or M) else 0"
    rule = _sub(bank)[0]["contract"]["scoring_rule"]
    assert rule["id"] == "R2" and rule["formula"] == c3.SCORING_FORMULA_R2


# ===================================================================================================== M
@needs_v17
def test_m_a_tally_is_verbatim_learner_text_so_only_the_prompt_can_reject_it_as_cancellation(bank):
    """Characterisation of an UNCHANGED limit: the backend verifies that a quote is the learner's words, not what it explains."""
    response = _fx(bank, "A", 1)["response_text"] + " " + TALLY
    assert c3.quote_problem(TALLY, response, _sub(bank)[1]) is None
    assert "R2 holds 2 flips so it passes" in _system(bank)                     # which is why the prompt now names it as a rejection example


@needs_v17
def test_m_toggle_and_cancel_must_be_two_different_statements(bank):
    f = _fx(bank, "A", 1); toggle = f["intended_judgment"]["mechanism"]["toggle"]["quote"]
    problems, _ = _judge(bank, "A", f, lambda d: d["mechanism"].__setitem__("cancel", {"decision": "satisfied", "quote": toggle}))
    assert any("two different statements" in p for p in problems)


@needs_v17
def test_m_genuine_cancellation_explanation_satisfies_the_existing_criterion(bank):
    for sid in "ABC":
        f = _fx(bank, sid, 1); problems, score = _judge(bank, sid, f)
        assert problems == [] and score == 2 and f["intended_judgment"]["mechanism"]["explained"] == "satisfied"


@needs_v17
def test_m_a_counting_sentence_offered_as_cancel_is_a_prompt_rule_the_backend_does_not_check(bank):
    """Characterisation: if a Judge offers the tally as the cancel quote the backend cannot tell it from an explanation."""
    f = copy.deepcopy(_fx(bank, "A", 3)); f["response_text"] = f["response_text"] + " " + TALLY
    problems, _ = _judge(bank, "A", f, lambda d: d["mechanism"].__setitem__("cancel", {"decision": "satisfied", "quote": TALLY}))
    assert not any("quote rejected" in p for p in problems)


@needs_bench
def test_m_the_counting_only_benchmark_case_is_labelled_not_satisfied():
    case = _bench()["A-partial_mechanism_toggle_only"]
    assert case["expected"]["M"] == "not_satisfied" and case["expected"]["score"] == 1 and CANCEL not in case["learner_response"] and TALLY in case["learner_response"]


# ===================================================================================================== N
@needs_v17
def test_n_a_valid_example_supports_the_odd_but_not_fixed_conclusion(bank):
    problems, score = _judge(bank, "A", _fx(bank, "A", 1)); assert problems == [] and score == 2


@needs_v17
def test_n_the_mechanism_route_scores_2_without_e1(bank):
    f = _fx(bank, "A", 3); j = f["intended_judgment"]
    assert j["elements"]["E1"]["decision"] == "not_satisfied" and j["number_conclusion"]["justified_by"] == "mechanism"
    problems, score = _judge(bank, "A", f); assert problems == [] and score == 2


@needs_v17
def test_n_the_mechanism_route_is_rejected_when_the_mechanism_is_not_verified(bank):
    problems, _ = _judge(bank, "A", _fx(bank, "A", 3), lambda d: d["mechanism"].update(applied=[], applied_decision="not_satisfied"))
    assert any("mechanism is not verified" in p for p in problems)


@needs_v17
def test_n_at_least_one_without_the_word_odd_is_accepted_as_an_undetermined_stance(bank):
    problems, score = _judge(bank, "A", _fx(bank, "A", 1), lambda d: d["number_conclusion"].__setitem__("stance", "at_least_one_undetermined"))
    assert problems == [] and score == 2


@needs_v17
def test_n_only_cannot_conclude_exactly_one_is_not_silently_upgraded(bank):
    """A stance of "other" cannot satisfy N; reporting it as not satisfied is accepted and caps the score at 1."""
    f = _fx(bank, "A", 1)
    bad, _ = _judge(bank, "A", f, lambda d: d["number_conclusion"].__setitem__("stance", "other"))
    assert any("stance is not a correct, undetermined conclusion" in p for p in bad)
    ok, score = _judge(bank, "A", f, lambda d: (d["number_conclusion"].update(decision="not_satisfied", stance="other", justified_by="none"), d.__setitem__("subjective_points", 1)))
    assert ok == [] and score == 1


@needs_v17
@pytest.mark.parametrize("stance", ["exactly_one", "missing"])
def test_n_exactly_one_and_missing_conclusions_never_satisfy_n(bank, stance):
    problems, _ = _judge(bank, "A", _fx(bank, "A", 1), lambda d: d["number_conclusion"].__setitem__("stance", stance))
    assert problems


@needs_bench
def test_n_benchmark_cases_and_the_unresolved_minor_cell_name_case():
    cases = _bench()
    for cid in ("A-genuine_relational", "A-mechanism_without_cell_names", "A-memorised_mechanism_with_counts"):
        assert cases[cid]["expected"]["N"] == "satisfied" and cases[cid]["expected"]["score"] == 2
    minor = cases["B-minor_cell_name_error"]                                   # unresolved: its label is a reference, never ground truth
    part2 = re.search(r"\n2\. (.*?)\n3\. ", minor["learner_response"], re.S).group(1)
    assert minor["label_status"] == "needs_human_reference" and "cannot conclude that exactly one" in part2 and "odd" not in part2


# ===================================================================================================== A
@needs_v17
def test_a_counts_without_named_cells_are_observed_checks_and_an_example_label_is_rejected(bank):
    f = _fx(bank, "A", 3)                                                      # no cells named in Parts 2 or 3
    assert all(x["about"] == "observed_checks" for x in f["intended_judgment"]["mechanism"]["applied"])
    assert _judge(bank, "A", f)[0] == []
    def relabel(d):
        for x in d["mechanism"]["applied"]: x["about"] = "part2_example"
    assert any("applied_decision disagrees" in p for p in _judge(bank, "A", f, relabel)[0])


@needs_v17
def test_a_counts_derived_from_named_part2_and_part3_cells_verify_under_their_own_labels(bank):
    f = _fx(bank, "A", 1); abouts = {x["about"] for x in f["intended_judgment"]["mechanism"]["applied"]}
    assert {"part2_example", "part3_example", "observed_checks"} <= abouts and _judge(bank, "A", f)[0] == []


@needs_v17
@pytest.mark.parametrize("about", ["part2_example", "part3_example"])
def test_a_counts_that_contradict_the_named_cells_are_not_verified(bank, about):
    """The learner's own sentence states a wrong count for a line of the named example; the backend drops that claim."""
    f = copy.deepcopy(_fx(bank, "A", 1)); lines = f["intended_judgment"]["mechanism"]["applied"]
    line = next(x for x in lines if x["about"] == about and x["outcome"] == "passes")
    sentence = f"{line['line']} holds 1 flip so it fails."                      # contradicts the named cells: that line holds an even number
    f["response_text"] += " " + sentence
    wrong = {"line": line["line"], "flip_count": 1, "outcome": "fails", "about": about, "quote": sentence}
    only = lambda d: (d["mechanism"].update(applied=[wrong], applied_decision="not_satisfied"), d.__setitem__("subjective_points", 1))
    problems, _ = _judge(bank, "A", f, only)
    assert problems == []                                                      # the wrong claim alone shows no valid failing+passing pair
    claimed = lambda d: d["mechanism"].update(applied=[wrong], applied_decision="satisfied")
    assert any("applied_decision disagrees" in p for p in _judge(bank, "A", f, claimed)[0])


# ===================================================================================================== holds
@needs_v17
def test_hold_exactly_one_with_a_valid_alternative_history_must_be_held_not_scored(bank):
    f = _fx(bank, "A", 11); assert f["intended_score"] is None and _judge(bank, "A", f) == ([], None)
    def not_held(d):
        d["subjective_points"] = 1; d["contradiction"].update(classification="none", parts=[], explanation="")
    assert any("must be a review hold" in p for p in _judge(bank, "A", f, not_held)[0])


@needs_v17
def test_hold_explicit_retraction_does_not_trigger_the_existing_hold_rule(bank):
    def retract(d):
        d["subjective_points"] = 1; d["contradiction"].update(classification="none", parts=[], explanation="", retraction_applied=True)
    assert not any("must be a review hold" in p for p in _judge(bank, "A", _fx(bank, "A", 11), retract)[0])


@needs_v17
def test_hold_the_contract_keeps_part3_separate_and_the_prompt_adds_no_new_hold(bank):
    text = json.dumps(_sub(bank)[0]["contract"]["null_review_hold_cases"])
    assert "Part 3 describes a different situation" in text and "never contradicts Part 1 or Part 2" in text
    assert "Do not create any other hold" in _system(bank)


@needs_bench
def test_hold_benchmark_alternative_history_sits_in_parentheses_after_the_exactly_one_conclusion():
    case = _bench()["C-alternative_history_with_exactly_one"]; part2 = re.search(r"\n2\. (.*?)\n3\. ", case["learner_response"], re.S).group(1)
    assert part2.startswith("Exactly one bit flipped.") and "(For example" in part2 and case["expected"]["hold"] == "contradictory_conclusions"


# ===================================================================================================== consistency
@needs_v17
def test_consistency_evidence_cells_missing_from_cells_read_is_a_known_backend_gap_and_a_harness_flag(bank):
    """The backend accepts a not_satisfied E1 with empty cells_read even if its evidence names cells (the trial's missed hold)."""
    f = _fx(bank, "A", 1)
    def blank_cells(d):
        d["elements"]["E1"].update(decision="not_satisfied", cells_read=[], cell_reading="none", evidence="R1C3, R2C2, R2C3 flipped"); d["subjective_points"] = 1; d["number_conclusion"].update(decision="not_satisfied", stance="odd_and_undetermined", justified_by="none")
    assert "E1: evidence names cells that are not in cells_read" in cal.consistency_flags(_patched(f, blank_cells))
    assert cal.consistency_flags(f["intended_judgment"]) == []
    problems, _ = _judge(bank, "A", f, blank_cells)
    assert not any("cells_read" in p for p in problems)                         # current behaviour, unchanged by this phase


def _patched(f, mutate):
    data = copy.deepcopy(f["intended_judgment"]); mutate(data); return data


@needs_v17
def test_consistency_a_satisfied_example_with_empty_cells_read_is_rejected_by_the_backend(bank):
    problems, _ = _judge(bank, "A", _fx(bank, "A", 1), lambda d: d["elements"]["E1"].update(cells_read=[], cell_reading="none"))
    assert any("E1" in p for p in problems)


def test_consistency_reason_that_contradicts_the_mechanism_field_is_flagged_in_the_harness():
    base = {"elements": {"E1": {"evidence": "", "cells_read": []}, "E2": {"evidence": "", "cells_read": []}}, "mechanism": {"explained": "satisfied"},
            "reason": "The learner did not supply two distinct passages, so M is not satisfied."}
    assert "reason says M is not satisfied but mechanism.explained is satisfied" in cal.consistency_flags(base)
    ok = dict(base, reason="Mechanism M is satisfied and E2 is satisfied; the score is 1.")
    assert cal.consistency_flags(ok) == []
    rev = dict(base, mechanism={"explained": "not_satisfied"}, reason="Mechanism M is satisfied.")
    assert "reason says M is satisfied but mechanism.explained is not satisfied" in cal.consistency_flags(rev)
    assert cal.consistency_flags({"elements": {}}) == ["output too incomplete for consistency checks"]


# ===================================================================================================== truncation
def test_truncation_a_cut_off_json_candidate_is_a_decode_error_never_a_judgment():
    from solo_harness.runtime.ai import _decode
    with pytest.raises(ValueError):
        _decode('{"elements": {"E1": {"decision": "not_sat')
    with pytest.raises(ValueError):
        _decode(None)                                                          # "provider returned no structured output"
    with pytest.raises(Exception):
        c3.V05C3ContractJudgment.model_validate({"elements": {}})              # an incomplete object is a schema failure


@needs_v17
@needs_bench
def test_truncation_a_recorded_length_stop_with_no_output_is_unscored_and_counted(tmp_path):
    cases = [c for c in cal.load_cases(cal.DEFAULT_BENCH) if c["case_id"] in ("A-contradictory_line_counts", "A-blank")]
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / "A-contradictory_line_counts.json").write_text(json.dumps({"case_id": "A-contradictory_line_counts", "finish_reason": "length", "error": "ValueError", "raw_output": None}))
    rows, summary = cal.score_dir(tmp_path, cases, json.loads(V17_FILE.read_bytes()), cal._compile())
    assert summary["cases"] == 2 and summary["parsed"] == 0 and summary["backend_valid"] == 0
    assert {r["case_id"] for r in rows} == {c["case_id"] for c in cases} and all(r["predicted"] is None for r in rows)
    assert summary["false_score_2"] == [] and summary["false_zero"] == [] and summary["unexpected_holds"] == []
