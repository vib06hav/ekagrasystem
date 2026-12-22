"""C3 V1.7 (R2) real-Judge calibration: benchmark integrity, deterministic reference checks, dry-run harness, metric logic and
the refusal guards of the real-provider mode. Nothing here contacts a provider; sockets are blocked in the dry-run tests."""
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
spec = importlib.util.spec_from_file_location("c3_judge_calibration", ROOT / "scripts" / "c3_judge_calibration.py")
cal = importlib.util.module_from_spec(spec); spec.loader.exec_module(cal)
needs = pytest.mark.skipif(not (cal.DEFAULT_BANK.is_file() and cal.DEFAULT_BENCH.is_file()), reason="private V1.7 bank or benchmark not installed")
REQUIRED = {"genuine_relational", "mechanism_without_cell_names", "memorised_mechanism_wording", "cells_without_mechanism", "partial_mechanism", "contradictory_line_counts",
            "incorrect_parity_reasoning", "conclusion_without_justification", "keyword_soup", "minor_cell_name_error", "alternative_history_with_exactly_one", "blank"}


@pytest.fixture(scope="module")
def bank(): return json.loads(cal.DEFAULT_BANK.read_text())


@pytest.fixture(scope="module")
def cases(): return cal.load_cases(cal.DEFAULT_BENCH)


# ============================================================================================= benchmark integrity
@needs
def test_benchmark_covers_the_twelve_profiles_and_all_three_sets(cases):
    assert REQUIRED <= {c["category"] for c in cases}
    assert {c["assessment_set"] for c in cases} == {"A", "B", "C"} and len({c["case_id"] for c in cases}) == len(cases) >= 24
    for c in cases:
        assert {"case_id", "assessment_set", "learner_response", "expected", "reason", "label_status"} <= set(c) and c["reason"].strip() and c["synthetic"] is True
        assert set(c["expected"]) == {*cal.ELEMENTS, "score", "hold"}


@needs
def test_every_label_that_mathematics_can_decide_is_checked_independently_of_any_judge(cases, bank):
    for c in cases:
        sub = bank["sets"][c["assessment_set"]]["private"]["subjectives_resolved"][0]
        r, col = c3.failed_checks(sub["case"]); parts = {}
        current = 0
        for line in c["learner_response"].splitlines():
            m = re.match(r"\s*([1-4])\.\s*(.*)", line); current = int(m.group(1)) if m else current
            parts[current] = parts.get(current, "") + (m.group(2) if m else line) + "\n"
        names = lambda t: ["R%sC%s" % x for x in re.findall(r"R(\d)C(\d)", t.upper())]
        assert (c["expected"]["E1"] == "satisfied") == c3.e1_valid(names(parts.get(2, "")), r, col), c["case_id"]
        assert (c["expected"]["E2"] == "satisfied") == c3.e2_valid(names(parts.get(3, ""))), c["case_id"]
        e = c["expected"]; flag = lambda k: e[k] == "satisfied"
        if e["hold"] is None:
            assert e["score"] == c3.score_r2(flag("E1"), flag("E2"), flag("E3a"), flag("E3b"), flag("M"), flag("A"), flag("N")), c["case_id"]
        else:
            assert e["score"] is None and e["hold"] in ("contradictory_conclusions", "contradictory_examples", "ambiguous_or_unreadable_evidence")
        if c["category"] == "keyword_soup":
            assert "list of terms" in c3.quote_problem(parts[4].strip(), parts[4].strip(), "x")
        if c["category"] == "blank":
            assert c["learner_response"] == "" and e["score"] == 0


@needs
def test_semantic_labels_are_flagged_for_human_reference_and_never_presented_as_ground_truth(cases):
    for c in cases:
        if c["label_status"] == "needs_human_reference":
            assert c["human_reference_required_for"], c["case_id"]
    assert {c["category"] for c in cases if c["label_status"] == "needs_human_reference"} >= {"memorised_mechanism_wording", "partial_mechanism", "incorrect_parity_reasoning", "genuine_relational"}
    assert any(c["label_status"] == "deterministic" for c in cases)
    assert "not learner data" in json.loads(cal.DEFAULT_BENCH.read_text())["warning"].lower() or "not learner data" in json.loads(cal.DEFAULT_BENCH.read_text())["warning"]


# ============================================================================================= dry run: no network, exact requests
@needs
def test_dry_run_builds_every_request_with_the_r2_contract_without_any_network_access(cases, bank, compiled, monkeypatch):
    def blocked(*a, **k): raise AssertionError("network access attempted in dry run")
    monkeypatch.setattr(socket, "socket", blocked); monkeypatch.setattr(socket, "create_connection", blocked)
    report = cal.dry_run(cases, bank, compiled)
    assert report["network_calls"] == 0 and report["cases"] == len(cases) and report["rules"] == ["R2"] and report["problems"] == []
    assert report["estimated_cost_usd_upper_bound"] is None and "no price is assumed" in report["cost_note"]
    priced = cal.dry_run(cases[:2], bank, compiled, 1.0, 2.0)
    assert priced["estimated_cost_usd_upper_bound"] == round(priced["approx_input_tokens_total"] / 1e6 * 1.0 + priced["max_output_tokens_total"] / 1e6 * 2.0, 4)


@needs
def test_requests_carry_the_contract_and_learner_text_but_no_labels_or_offline_material(cases, bank, compiled):
    built = cal.build_requests(cases, bank, compiled)
    for c in cases:
        content = "".join(m.content for m in built[c["case_id"]]["messages"])
        assert cal.leak_problems(c, built[c["case_id"]]) == []
        assert '"scoring_rule"' in content and '"id":"R2"' in content and "V05C3ContractJudgment" in content
        for secret in ("expected", "label_status", "needs_human_reference"):
            assert f'"{secret}"' not in content


@needs
def test_main_dry_run_is_the_default_and_selection_works(cases, capsys):
    assert cal.main(["--only", "A-blank", "A-genuine_relational"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["mode"] == "dry-run" and out["cases"] == 2 and out["network_calls"] == 0


# ============================================================================================= scoring of recorded outputs
@needs
def test_recorded_outputs_are_validated_by_the_backend_and_agreement_is_measured(cases, bank, compiled, tmp_path):
    fixtures = {f["id"]: f for sid in "ABC" for f in bank["sets"][sid]["private"]["subjectives_resolved"][0]["offline_test_fixtures"]}
    chosen = [c for c in cases if (m := re.search(r"fixture ([ABC]-F\d\d)", c["note"])) and m.group(1) in fixtures]
    assert len(chosen) >= 20
    (tmp_path / "raw").mkdir()
    for c in chosen:
        fid = re.search(r"fixture ([ABC]-F\d\d)", c["note"]).group(1)
        (tmp_path / "raw" / f"{c['case_id']}.json").write_text(json.dumps({"raw_output": fixtures[fid]["intended_judgment"]}))
    rows, summary = cal.score_dir(tmp_path, chosen, bank, compiled)
    assert summary["backend_valid"] == len(chosen) and summary["score_or_hold_agreement"] == f"{len(chosen)}/{len(chosen)}"
    assert summary["false_score_2"] == [] and summary["false_zero"] == [] and summary["unexpected_holds"] == [] and summary["missed_holds"] == []
    assert all(v.split("/")[0] == v.split("/")[1] for v in summary["element_agreement"].values()) and "not calibration evidence" in summary["caveat"]
    # a Judge that over-credits a response with an invented quote is rejected by the backend, not counted as agreement
    victim = next(c for c in chosen if c["category"] == "cells_without_mechanism")
    forged = json.loads(json.dumps(fixtures[re.search(r"fixture ([ABC]-F\d\d)", victim["note"]).group(1)]["intended_judgment"]))
    forged["subjective_points"] = 2
    (tmp_path / "raw" / f"{victim['case_id']}.json").write_text(json.dumps({"raw_output": forged}))
    _, again = cal.score_dir(tmp_path, [victim], bank, compiled)
    assert again["backend_valid"] == 0 and again["backend_rejected"][0][0] == victim["case_id"]
    # a missing recording and a schema-invalid output are counted, never scored
    (tmp_path / "raw" / f"{victim['case_id']}.json").write_text(json.dumps({"raw_output": {"subjective_points": 2, "reason": "x"}}))
    _, bad = cal.score_dir(tmp_path, [victim], bank, compiled)
    assert bad["parsed"] == 0 and bad["backend_valid"] == 0


def test_metric_logic_flags_false_twos_false_zeroes_and_holds():
    def row(cid, exp, pred, hold_p=None, hold_e=None, status="deterministic"):
        base = {k: "satisfied" for k in cal.ELEMENTS}
        return {"case_id": cid, "parsed": True, "backend_valid": True, "problems": [], "label_status": status,
                "expected": dict(base, score=exp, hold=hold_e), "predicted": dict(base, score=pred, hold=hold_p, judge_proposed_score=pred)}
    s = cal.summarise([row("a", 1, 2), row("b", 2, 0), row("c", 1, 1), row("d", None, None, hold_p="contradictory_examples", hold_e="contradictory_examples"),
                       row("e", 1, None, hold_p="contradictory_examples"), row("f", None, 1, hold_e="contradictory_conclusions")])
    assert s["false_score_2"] == ["a"] and s["false_zero"] == ["b"] and s["unexpected_holds"] == ["e"] and s["missed_holds"] == ["f"] and s["score_or_hold_agreement"] == "2/6"


# ============================================================================================= the real-provider mode refuses unless explicitly authorised
@pytest.mark.parametrize("argv,fragment", [
    (["--run"], "needs --provider"),
    (["--run", "--provider", "openrouter", "--model", "m", "--max-calls", "1"], "--confirm must be exactly"),
    (["--run", "--provider", "openrouter", "--model", "m", "--max-calls", "1", "--confirm", "yes"], "--confirm must be exactly"),
    (["--run", "--provider", "openrouter", "--model", "m", "--max-calls", "1", "--confirm", "I approve 1 provider calls to openrouter/m"], "--out"),
])
@needs
def test_real_mode_refuses_before_anything_is_built_or_sent(argv, fragment, monkeypatch):
    monkeypatch.setattr(cal, "_compile", lambda: pytest.fail("compiled before authorisation"))
    import solo_harness.runtime.ai as ai
    monkeypatch.setattr(ai, "OpenAICompatibleClient", lambda *a, **k: pytest.fail("client created before authorisation"))
    args = argv + ["--only", "A-blank"]
    with pytest.raises(SystemExit) as exc:
        cal.main(args)
    assert fragment in str(exc.value) and "REFUSED" in str(exc.value)


@needs
def test_real_mode_refuses_when_more_cases_are_selected_than_the_approved_call_count():
    with pytest.raises(SystemExit) as exc:
        cal.main(["--run", "--provider", "openrouter", "--model", "m", "--max-calls", "3", "--confirm", "I approve 26 provider calls to openrouter/m", "--out", "/tmp/x"])
    assert "--max-calls is 3" in str(exc.value)


def test_harness_has_no_database_access_and_never_handles_the_key_value():
    src = (ROOT / "scripts" / "c3_judge_calibration.py").read_text()
    for forbidden in ("make_session_factory", "db.engine", "DATABASE_URL", "AssessmentInstance", "get_secret_value", "OPENROUTER_API_KEY", "AICREDITS_API_KEY", "print(client"):
        assert forbidden not in src, forbidden
    assert src.count("api_key") == 1                      # only the 'is a key present' guard


def test_the_real_mode_imports_resolve_and_a_decoded_candidate_round_trips():
    from solo_harness.runtime.ai import CanonicalMessage, LLMRequest, OpenAICompatibleClient, _decode    # the names real_run imports
    assert _decode({"a": 1}) == {"a": 1} and _decode('```json\n{"a": 2}\n```') == {"a": 2} and _decode(' {"a": 3} ') == {"a": 3}
    assert "_decode_json_text" not in (ROOT / "scripts" / "c3_judge_calibration.py").read_text()
