"""Phase 4.6 / Objective A: the hand-labelled evaluation set as a permanent regression.  Synthetic data: these floors guard against regressions in the
deterministic validator; they are NOT an estimate of real-model accuracy."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/research"))
import c2_claim_eval as ev  # noqa: E402
from c2_claim_eval_set import CASES, HOLDOUT  # noqa: E402


def test_labels_are_complete_and_unique():
    ids = [c[0] for c in CASES + HOLDOUT]
    assert len(ids) == len(set(ids)) == 150
    assert {c[1][:2] for c in CASES} == {f"{i:02d}" for i in range(1, 13)}          # the twelve categories of the brief


def test_no_false_blocks_and_recall_floors_on_both_sets():
    main, hold = ev.evaluate(CASES), ev.evaluate(HOLDOUT)
    for r in (main, hold):
        assert r["case_level"]["FP"] == 0 and r["case_level"]["precision"] == 1.0
    assert main["case_level"]["recall"] >= 0.85 and hold["case_level"]["recall"] >= 0.90
    assert main["claim_level"]["verdict_accuracy_given_extracted"] >= 0.95 and hold["claim_level"]["verdict_accuracy_given_extracted"] >= 0.95
