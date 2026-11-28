"""Phase 4.6 / Objective B: free-prose answer-leakage audit.  Pins (1) legitimate teaching is never blocked, (2) the detectable leak classes are blocked,
(3) the leaks that are NOT detectable are exactly the documented set — so any change in coverage forces the audit report to be updated."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/research"))
import c2_leakage_audit as audit  # noqa: E402

DOCUMENTED_NOT_DETECTED = {
    "d4", "d5",            # numeric results stated in words with no frame/grid token ("parity bit of 1")
    "x2", "n2", "n3",      # a true count/result with no frame to bind to ("the frame has three 1s", "the corner bit is 1")
    "r2",                  # conceptual assumption paraphrased outside the rule table
    "i3",                  # a cell named by description ("second row, third column")
    "h1", "h2",            # hint-strength: wording that states the rule / the repair without a recognised claim
}


def test_legitimate_teaching_is_never_blocked():
    rows = audit.run_cases()
    assert [r["id"] for r in rows if r["label"] == "LEGIT" and r["blocked"]] == []
    sweep = audit.authored_sweep()
    assert sweep["authored_texts_checked"] >= 80 and sweep["authored_blocked"] == []


def test_detectable_leak_classes_are_blocked():
    rows = {r["id"]: r for r in audit.run_cases()}
    for rid in ("d1", "d2", "d3", "x1", "r1", "r3", "n1", "i1", "i2", "i4", "h3", "w1", "w2", "m1", "m2", "m3", "m4", "t2", "t3"):
        assert rows[rid]["blocked"], (rid, rows[rid]["text"])


def test_undetected_leaks_are_exactly_the_documented_set():
    missed = {r["id"] for r in audit.run_cases() if r["label"] == "LEAK" and not r["blocked"]}
    assert missed == DOCUMENTED_NOT_DETECTED, (sorted(missed - DOCUMENTED_NOT_DETECTED), sorted(DOCUMENTED_NOT_DETECTED - missed))


def test_all_three_pedagogies_keep_their_shape():
    rows = {r["id"]: r for r in audit.run_cases()}
    assert not rows["p1"]["blocked"] and not rows["p2"]["blocked"]          # P1 worked-example content is untouched
    assert not rows["q1"]["blocked"] and not rows["q3"]["blocked"]          # P2 questions are untouched
    assert rows["t2"]["blocked"] and not rows["t1"]["blocked"]             # P3: a question blocks, a comparison does not
