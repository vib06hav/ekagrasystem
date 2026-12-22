"""scripts/c4_judge_calibration.py and the private C4 V2.0 calibration benchmark: offline only. No provider is ever contacted:
the real client class is replaced by one that fails on construction, and --run is refused before anything is built."""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import c4_judge_calibration as H          # noqa: E402

CAL = ROOT / "local-artifacts/c4_content_development/v2_0/calibration"
HELD = CAL / "benchmark_v2_0_heldout.json"
needs = pytest.mark.skipif(not (H.DEFAULT_BANK.is_file() and H.DEFAULT_BENCH.is_file()), reason="private C4 bank/benchmark not installed")


@pytest.fixture(autouse=True)
def no_provider(monkeypatch):
    from solo_harness.runtime import ai

    class Boom:
        def __init__(self, *a, **k):
            raise AssertionError("a provider client must never be created in these tests")
    monkeypatch.setattr(ai, "OpenAICompatibleClient", Boom)


@pytest.fixture(scope="module")
def compiled():
    return H._compile()


@needs
def test_dry_run_builds_two_message_requests_for_every_open_case_with_no_leaks(compiled):
    cases, _ = H.load_cases(H.DEFAULT_BENCH)
    report = H.dry_run(cases, H._bank(H.DEFAULT_BANK), compiled)
    assert report["network_calls"] == 0 and report["cases"] == 36 and report["problems"] == []
    assert report["by_set"] == {"A": 12, "B": 12, "C": 12} and report["by_split"] == {"dev": 18, "calibration": 18}
    built = H.build_requests(cases[:3], H._bank(H.DEFAULT_BANK), compiled)
    for case in cases[:3]:
        msgs = built[case["case_id"]]["messages"]
        assert [m.role for m in msgs] == ["system", "user"] and case["learner_response"][:40] not in msgs[0].content


@needs
def test_the_sealed_heldout_set_is_refused_unless_explicitly_unsealed():
    with pytest.raises(H.RefusedError, match="sealed"):
        H.load_cases(HELD)
    cases, data = H.load_cases(HELD, unseal=True)
    assert data["sealed"] is True and len(cases) == 18 and {c["split"] for c in cases} == {"heldout"}


@needs
def test_run_is_refused_before_anything_is_built_without_exact_authorisation(monkeypatch):
    monkeypatch.setattr(H, "_compile", lambda: (_ for _ in ()).throw(AssertionError("must refuse before compiling")))
    base = ["--run", "--provider", "openrouter", "--model", "x/y", "--out", "/tmp/never"]
    with pytest.raises(H.RefusedError, match="max-calls"):
        H.main(["--run"])
    with pytest.raises(H.RefusedError, match="--max-calls is 5"):
        H.main(base + ["--max-calls", "5"])
    with pytest.raises(H.RefusedError, match="confirm must be exactly: 'I approve 36 provider calls to openrouter/x/y'"):
        H.main(base + ["--max-calls", "36", "--confirm", "yes"])
    with pytest.raises(H.RefusedError, match="including the sealed heldout set"):
        H.main(base + ["--max-calls", "18", "--benchmark", str(HELD), "--unseal-heldout", "--confirm", "I approve 18 provider calls to openrouter/x/y"])


@needs
def test_benchmark_is_balanced_synthetic_unlabelled_and_hash_pinned():
    open_cases = json.loads(H.DEFAULT_BENCH.read_text()); held = json.loads(HELD.read_text())
    cases = open_cases["cases"] + held["cases"]
    assert len(cases) == 54 and len({c["case_id"] for c in cases}) == 54
    for split in H_SPLITS:
        in_split = [c for c in cases if c["split"] == split]
        assert sorted(c["category"] for c in in_split) == sorted(open_cases["categories"])        # every category once per split
        assert {s: sum(c["assessment_set"] == s for c in in_split) for s in "ABC"} == {"A": 6, "B": 6, "C": 6}
    assert all(c["provenance"].startswith("synthetic") for c in cases) and open_cases["label_status"] == "PENDING_HUMAN_ANNOTATION"
    labels = json.loads((CAL / "human_labels_TEMPLATE_v2_0.json").read_text())["labels"]
    assert set(labels) == {c["case_id"] for c in cases}
    assert all(v is None or v == [] for entry in labels.values() for v in entry["offline_human_reference"].values())   # nothing pre-filled
    intent = json.loads((CAL / "offline_authoring_intent_v2_0.json").read_text())
    assert intent["status"] == "AUTHOR_INTENT_NOT_HUMAN_REFERENCE"
    for line in (CAL / "SHA256_MANIFEST.txt").read_text().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((CAL / name).read_bytes()).hexdigest() == digest, name


H_SPLITS = ("dev", "calibration", "heldout")


@needs
def test_offline_labels_and_intent_can_never_enter_a_judge_payload():
    from solo_harness.runtime.c3_contract_judge import assert_payload_clean
    labels = json.loads((CAL / "human_labels_TEMPLATE_v2_0.json").read_text())["labels"]
    intent = json.loads((CAL / "offline_authoring_intent_v2_0.json").read_text())["intents"]
    some = next(iter(labels))
    for record in (labels[some], intent[some]):
        with pytest.raises(ValueError, match="offline assessment material"):
            assert_payload_clean({"verified_scenario": {"x": 1, **record}})


def _row(cid, cat, points, holds, elements, reported, s="A", split="dev"):
    return {"case_id": cid, "set": s, "split": split, "category": cat, "parsed": True, "backend_valid": True, "problems": [],
            "backend": {"points": points, "provisional_points": points or 1, "hold_reasons": holds, "elements": elements, "judge_agrees": reported == points},
            "judge": {"reported_points": reported, "part1_failing_groups": ["G2"], "part3_positions": [["P2", "P4", "P5"]], "part4b_positions": [],
                      "part4a_verdict": "detected", "contradiction": "none", "retraction": "none", "grader_directed": False, "labels_missing": False}}


def test_without_human_labels_every_agreement_metric_is_pending():
    rows = [_row("X1", "clear_score2", 2, [], dict.fromkeys(H.ELEMENTS, True), 2)]
    summary = H.summarise(rows, {})
    assert summary["human_labelled_cases"] == 0 and summary["agreement"].startswith("PENDING")
    assert "confusion_matrix_human_rows_backend_columns" not in summary


def test_metrics_against_test_only_human_labels_count_holds_elements_and_disagreement():
    """The labels below are TEST FIXTURES for the arithmetic, not human annotations of the benchmark."""
    all_true = dict.fromkeys(H.ELEMENTS, True)
    rows = [_row("X1", "clear_score2", 2, [], all_true, 2, "A"),
            _row("X2", "vague_general_rule", None, ["rule_too_vague_for_2"], dict(all_true, G=False), 1, "B"),
            _row("X3", "clear_score1", 1, [], dict(all_true, C=False, E2=False), 2, "C")]
    lab = lambda **k: {"offline_human_reference": dict({"score": None, "hold_required": False, "hold_reason_codes": []}, **k)}
    labels = {"X1": lab(score=2, P1ok=True, part3_positions=[["P2", "P4", "P5"]]), "X2": lab(score=1, G=True),
              "X3": lab(score=None, hold_required=True, hold_reason_codes=["single_slip_decides_2"])}
    s = H.summarise(rows, labels)
    assert s["human_labelled_cases"] == 3 and s["exact_outcome_agreement"] == "1/3"
    m = s["confusion_matrix_human_rows_backend_columns"]
    assert m["2"]["2"] == 1 and m["1"]["hold"] == 1 and m["hold"]["1"] == 1
    assert s["false_holds"] == ["X2"] and s["missed_holds"] == ["X3"] and s["hold_reason_agreement"] == "0/2"
    assert s["per_set"] == {"A": "1/1", "B": "0/1", "C": "0/1"} and s["per_element_agreement"]["G"] == "0/1"
    assert s["judge_backend_disagreement"] == ["X2", "X3"] and s["human_vs_judge_reported_disagreement"] == ["X3"]   # X2: Judge 1, human 1
    assert s["extraction_accuracy_vs_human"]["part3_positions"] == "1/1"
