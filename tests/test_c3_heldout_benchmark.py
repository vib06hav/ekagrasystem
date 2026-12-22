"""Held-out C3 V1.7 / R2 evaluation benchmark for the refined Judge prompt: schema, unique IDs, label correctness by grid mathematics,
contamination against the earlier trial and the bank fixtures, Judge-request construction, no label/answer-key/rationale leakage,
incomplete or truncated answers, and compatibility with the current R2 prompt. Offline only: no provider is ever contacted."""
import importlib.util
import json
import re
import socket
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_c3_contract_driven import compiled   # noqa: F401  (fixture)

from solo_harness.runtime import c3_contract_judge as c3

ROOT = Path(__file__).resolve().parents[1]
CAL = ROOT / "local-artifacts" / "c3_content_development" / "v1_7" / "calibration"
HELD, META, OLD = CAL / "benchmark_v1_7_heldout.json", CAL / "heldout_claims_meta.json", CAL / "benchmark_v1_7.json"
spec = importlib.util.spec_from_file_location("c3_judge_calibration", ROOT / "scripts" / "c3_judge_calibration.py")
cal = importlib.util.module_from_spec(spec); spec.loader.exec_module(cal)
needs = pytest.mark.skipif(not (HELD.is_file() and META.is_file() and cal.DEFAULT_BANK.is_file()), reason="private held-out benchmark or V1.7 bank not installed")
FAILED = {"A": ((1,), (2,)), "B": ((2,), (1,)), "C": ((2,), (3,))}


@pytest.fixture(scope="module")
def bank(): return json.loads(cal.DEFAULT_BANK.read_text())


@pytest.fixture(scope="module")
def cases(): return cal.load_cases(HELD)


@pytest.fixture(scope="module")
def meta(): return json.loads(META.read_text())


def parts_of(text):
    parts, cur = {}, 0
    for line in text.splitlines():
        m = re.match(r"(\d)\. (.*)", line)
        if m: cur = int(m.group(1)); parts[cur] = m.group(2)
        elif cur: parts[cur] += " " + line
    return parts


def cells(text): return ["R%sC%s" % x for x in re.findall(r"R(\d)C(\d)", text)]


def words(text): return re.findall(r"[a-z0-9]+", text.lower())


def runs(text, n=6): w = words(text); return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


# ===================================================================================================== schema, ids, coverage
@needs
def test_schema_unique_ids_and_size(cases):
    assert 12 <= len(cases) <= 15 and len({c["case_id"] for c in cases}) == len(cases)
    for c in cases:
        assert {"case_id", "category", "assessment_set", "learner_response", "expected", "reason", "label_status", "failure_categories", "heldout", "synthetic"} <= set(c)
        assert c["synthetic"] is True and c["heldout"] is True and c["reason"].strip() and c["assessment_set"] in "ABC"
        assert set(c["expected"]) == {*cal.ELEMENTS, "score", "hold"} and c["label_status"] in ("deterministic", "needs_human_reference")
        if c["label_status"] == "needs_human_reference":
            assert c["human_reference_required_for"]


@needs
def test_every_requested_failure_category_is_covered_and_both_label_kinds_exist(cases):
    assert {n for c in cases for n in c["failure_categories"]} == set(range(1, 15))
    assert {c["label_status"] for c in cases} == {"deterministic", "needs_human_reference"}
    assert {c["assessment_set"] for c in cases} >= {"A", "B", "C"}
    assert any(c["expected"]["hold"] for c in cases) and any(c["expected"]["score"] == 2 for c in cases) and any(c["expected"]["score"] == 0 for c in cases)


@needs
def test_ids_do_not_collide_with_the_earlier_benchmark(cases):
    if OLD.is_file():
        assert not ({c["case_id"] for c in cases} & {c["case_id"] for c in json.loads(OLD.read_text())["cases"]})


# ===================================================================================================== labels checked by mathematics
@needs
def test_e1_e2_and_score_labels_follow_grid_mathematics_and_the_r2_formula(cases, bank):
    for c in cases:
        r, col = c3.failed_checks(bank["sets"][c["assessment_set"]]["private"]["subjectives_resolved"][0]["case"]); p = parts_of(c["learner_response"]); e = c["expected"]
        assert (e["E1"] == "satisfied") == c3.e1_valid(cells(p.get(2, "")), r, col), c["case_id"]
        assert (e["E2"] == "satisfied") == c3.e2_valid(cells(p.get(3, ""))), c["case_id"]
        flag = lambda k: e[k] == "satisfied"
        if e["hold"] is None:
            assert e["score"] == c3.score_r2(flag("E1"), flag("E2"), flag("E3a"), flag("E3b"), flag("M"), flag("A"), flag("N")), c["case_id"]
        else:
            assert e["score"] is None and e["hold"] in ("contradictory_conclusions", "contradictory_examples", "ambiguous_or_unreadable_evidence")


@needs
def test_application_labels_follow_the_line_claims_checked_against_the_grid(cases, meta):
    for c in cases:
        fr, fc = FAILED[c["assessment_set"]]; failed = {f"R{x}" for x in fr} | {f"C{x}" for x in fc}; p = parts_of(c["learner_response"]); good = []
        for line, n, outcome, about in meta[c["case_id"]]:
            assert f"{line} receives {n} flip" in c["learner_response"] and outcome in c["learner_response"]       # each claim is in the learner text
            holds = n
            if about in ("part2", "part3", "hist"):
                cs = cells(p.get(2 if about == "part2" else 3, "")); holds = sum(1 for x in cs if (x[1] if line[0] == "R" else x[3]) == line[1])
            ok = (outcome == ("passes" if n % 2 == 0 else "fails")) and holds == n and (about != "obs" or ((line in failed) == (outcome == "fails")))
            if ok: good.append((n, outcome))
        shown = any(o == "fails" and n % 2 for n, o in good) and any(o == "passes" and n >= 2 and n % 2 == 0 for n, o in good)
        assert shown == (c["expected"]["A"] == "satisfied"), c["case_id"]
        if meta[c["case_id"]]: assert c["expected"]["A"] == "satisfied" or c["category"] == "counts_contradict_named_cells" or not shown


@needs
def test_the_long_case_really_is_long_with_many_line_claims(cases, meta):
    long = next(c for c in cases if "long" in c["category"])
    assert len(words(long["learner_response"])) > 300 and len(meta[long["case_id"]]) >= 18


@needs
def test_the_unresolved_cases_are_marked_for_human_review_not_given_certainty(cases):
    by = {c["category"]: c for c in cases}
    for cat in ("retracted_alternative_history", "two_incompatible_examples", "conclusion_in_other_words", "counts_contradict_named_cells", "counting_only_sounds_like_cancellation"):
        assert by[cat]["label_status"] == "needs_human_reference", cat
    assert "hold" in by["retracted_alternative_history"]["human_reference_required_for"]
    for cat in ("alternative_history_after_exactly_one", "unreadable_cell_name", "toggle_without_cancellation", "unsupported_number_conclusion", "incomplete_cut_off"):
        assert by[cat]["label_status"] == "deterministic", cat


# ===================================================================================================== contamination
@needs
def test_no_response_shares_a_six_word_run_with_the_trial_benchmark_the_bank_fixtures_or_the_prompt_examples(cases, bank):
    seen = set()
    if OLD.is_file():
        for c in json.loads(OLD.read_text())["cases"]: seen |= runs(c["learner_response"])
    for sid in "ABC":
        for f in bank["sets"][sid]["private"]["subjectives_resolved"][0]["offline_test_fixtures"]: seen |= runs(f["response_text"])
    seen |= runs(c3._R2_PROCEDURE) | runs(c3._SYSTEM_TEXT)
    for c in cases:
        # the shared learner-facing question text and the generic mechanism sentences repeated inside one response are not contamination
        shared = runs(c["learner_response"]) & seen
        assert not shared, (c["case_id"], [" ".join(s) for s in list(shared)[:3]])


@needs
def test_no_response_repeats_the_question_text(cases, bank):
    for c in cases:
        prompt = bank["sets"][c["assessment_set"]]["public"]["subjectives"][0]["prompt"]
        assert not (runs(c["learner_response"], 8) & runs(prompt, 8)), c["case_id"]


# ===================================================================================================== Judge requests
@needs
def test_requests_are_built_for_every_case_and_carry_no_label_rationale_or_metadata(cases, bank, compiled):
    built = cal.build_requests(cases, bank, compiled)
    assert set(built) == {c["case_id"] for c in cases}
    for c in cases:
        content = "".join(m.content for m in built[c["case_id"]]["messages"])
        assert cal.leak_problems(c, built[c["case_id"]]) == [], c["case_id"]
        for secret in (c["case_id"], c["reason"], c["note"], c["label_status"], "failure_categories", "heldout", "benchmark_v1_7", "expected", "human_reference"):
            assert not secret or secret not in content, (c["case_id"], secret)
        assert built[c["case_id"]]["context"]["rule"] == "R2" and "[R2_WORKING_PROCEDURE]" in content
        assert json.dumps(c["learner_response"], ensure_ascii=False)[1:-1] in content


@needs
def test_requests_hold_no_answer_key_or_offline_material(cases, bank, compiled):
    built = cal.build_requests(cases[:3], bank, compiled)
    for b in built.values():
        content = "".join(m.content for m in b["messages"])
        for needle in ("offline_test_fixtures", "intended_judgment", "intended_score", "reference_answer", "offline_calibration_examples", "developer_reference"):
            assert needle not in content


@needs
def test_dry_run_over_the_heldout_set_makes_no_network_call(cases, bank, compiled, monkeypatch):
    def refuse(*a, **k): raise AssertionError("network used")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    report = cal.dry_run(cases, bank, compiled)
    assert report["network_calls"] == 0 and report["problems"] == [] and report["cases"] == len(cases) and report["rules"] == ["R2"]


# ===================================================================================================== incomplete / truncated
@needs
def test_cut_off_learner_answer_and_truncated_judge_output_are_handled(cases, bank, compiled, tmp_path):
    cut = next(c for c in cases if c["category"] == "incomplete_cut_off")
    assert cut["learner_response"].rstrip().endswith("to") and not cut["learner_response"].rstrip().endswith(".") and cut["expected"]["score"] == 0 and cut["expected"]["hold"] is None
    built = cal.build_requests([cut], bank, compiled)[cut["case_id"]]
    assert cal.leak_problems(cut, built) == []
    row = cal.evaluate_one(cut, '{"elements": {"E1": {"decision": "not_sat', built)            # a truncated Judge output is a schema failure, never scored
    assert row["parsed"] is False and row["predicted"] is None and row["problems"][0].startswith("schema")
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / f"{cut['case_id']}.json").write_text(json.dumps({"finish_reason": "length", "raw_output": None}))
    rows, summary = cal.score_dir(tmp_path, [cut], bank, compiled)
    assert summary["parsed"] == 0 and summary["false_score_2"] == [] and rows[0]["predicted"] is None


# ===================================================================================================== compatibility
@needs
def test_the_harness_accepts_the_heldout_file_through_its_benchmark_option_and_the_old_benchmark_is_untouched(cases):
    import argparse
    assert cal.load_cases(HELD, {cases[0]["case_id"]})[0]["case_id"] == cases[0]["case_id"]
    assert "--benchmark" in Path(ROOT / "scripts" / "c3_judge_calibration.py").read_text()
    if OLD.is_file(): assert len(json.loads(OLD.read_text())["cases"]) == 26
