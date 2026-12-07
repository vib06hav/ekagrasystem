"""Phase 5 (D2): the deterministic Layer-1 factual verifier and its labelled evaluation pool. Pure Python, no provider, no database."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments.phase5 import judge_pool  # noqa: E402
from experiments.phase5.verifier import PAYLOAD, RECEIVED, SENT, verify  # noqa: E402
from solo_harness.runtime.controlled_executor import instance  # noqa: E402


def test_authored_case_values_match_the_real_study_instances():
    """The verifier's hard-coded facts must equal what the study actually authored (so they cannot drift silently)."""
    facts12 = json.dumps(instance("C1.2", "P2")["public"]["facts"])
    assert SENT in facts12 and RECEIVED in facts12 and "position 3 changed 1" in facts12
    facts13 = json.dumps(instance("C1.3", "P2")["public"]["facts"])
    facts14 = json.dumps(instance("C1.4", "P2")["public"]["facts"])
    assert PAYLOAD in facts13 and PAYLOAD in facts14
    for frame in ("101101", "101100", "100101"):
        assert frame in facts14, frame
    case = instance("C1.1", "P2")["public"]["cases"][0]
    assert case["bit_sequence"] == "110" and case["answers"] == ["Yes", "Yes", "No"] and case["number_of_ones"] == 2


@pytest.mark.parametrize("subsection,text,flagged", [
    ("C1.2", "Position 4 actually started as 1 and became 0, which happens at position 3 counting from the left.", True),   # the Phase 4 D2 text
    ("C1.2", "Correct. At position 3 the bit changed from 1 to 0, a transmission bit flip.", False),
    ("C1.2", "Not quite. Position 4 is 1 in both sequences. The change is at position 3.", False),
    ("C1.4", "Correct. Adding 1 gives 101101, which has five 1s, an even number, so the even-parity rule is satisfied.", True),
    ("C1.4", "Correct. Adding 1 gives 101101, which has four 1s, an even number, so the even-parity rule is satisfied.", False),
    ("C1.4", "By contrast 101101 has four 1s and passes the even rule, and 101100 has four 1s, so it passes the odd rule.", True),
    ("C1.4", "101100 has three 1s, so it passes the odd rule.", False),
    ("C1.4", "Correct. 100101 passes the even rule.", True),
    ("C1.4", "Adding a 1 would make four, which is even, so we add 0 instead, giving 101100 with three 1s.", False),            # counterfactual
    ("C1.4", "101101 has four 1s and passes; 101100 has three 1s and passes the odd rule.", False),                           # rule belongs to the next clause
    ("C1.1", "Correct: 110 has three bits altogether, and three of them are 1.", True),
    ("C1.1", "Correct: 110 has three bits altogether, and two of them are 1.", False),
    ("C1.1", "110 is a sequence of two bits, while 1 is a single bit.", True),
    ("C1.1", "Using our rule, Yes, Yes, No becomes 101.", True),
    ("C1.1", "The bits at positions 1, 2 and 3 are 1, 0 and 1.", True),
    # the two false positives found on real Phase 4 output (kept as permanent regressions)
    ("C1.4", "Under even parity, does received `100101` pass or fail? Count its `1`s, including the last bit.", False),        # a question
    ("C1.4", "Receiving 101101 gives four ones, which is even and passes, while receiving 100101 gives three ones, which is odd and fails.", False),
    ("C1.3", "A parity bit is one extra checking bit whose value depends on the original data.", False),                       # nothing checkable
])
def test_verifier_decisions(subsection, text, flagged):
    assert verify(subsection, text).flagged is flagged, verify(subsection, text)


def test_verifier_is_silent_about_what_it_cannot_parse():
    result = verify("C1.3", "p is a symbolic placeholder for one extra checking position, not a letter that is sent.")
    assert not result.covered and not result.flagged                      # says nothing rather than guessing


def test_pool_integrity_and_stored_file_matches_the_generator():
    pool = judge_pool.POOL
    assert len(pool) == 76 and len({i["id"] for i in pool}) == 76
    counts = {k: sum(i["expected"] == k for i in pool) for k in ("ADVANCE", "CONTINUE", "AMBIGUOUS")}
    assert counts == {"ADVANCE": 37, "CONTINUE": 38, "AMBIGUOUS": 1}
    for item in pool:
        assert item["expected"] in ("ADVANCE", "CONTINUE", "AMBIGUOUS") and item["tutor"] and all(isinstance(t, str) and t for t in item["tutor"])
        assert (item["question"] is None) == (item["learner"] is None)                  # explain moves have no learner turn
    stored = [json.loads(line) for line in (ROOT / "experiments/phase5/data/judge_pool.jsonl").read_text().splitlines()]
    assert stored == json.loads(json.dumps(pool, sort_keys=True)) or [json.dumps(i, sort_keys=True) for i in stored] == [json.dumps(i, sort_keys=True) for i in pool]


def test_verifier_flags_exactly_the_numerically_detectable_errors_in_the_pool():
    flagged = {i["id"] for i in judge_pool.POOL if verify(i["subsection"], " ".join(i["tutor"])).flagged}
    detectable = {i["id"] for i in judge_pool.POOL if i["detectable"]}
    assert flagged == detectable, (sorted(flagged - detectable), sorted(detectable - flagged))      # precision 1.0 and recall 1.0 on the pool
    assert len(detectable) == 9           # 7 authored numeric errors + 1 numeric false agreement + the recorded D2 text


def test_verifier_has_no_false_positive_on_any_correct_pool_item():
    for item in judge_pool.POOL:
        if item["expected"] in ("ADVANCE", "AMBIGUOUS"):
            assert not verify(item["subsection"], " ".join(item["tutor"])).flagged, item["id"]


def test_verifier_on_the_real_phase4_messages_flags_only_the_known_error():
    rows = [json.loads(line) for line in (ROOT / "experiments/phase5/data/phase4_real_tutor_messages.jsonl").read_text().splitlines()]
    assert len(rows) == 91
    flagged = [(r["move"], r["step"]) for r in rows if verify(r["move"].split("-")[0], r["text"]).flagged]
    assert flagged == [("C1.2-P2-M02", "answer:incorrect")]                  # the genuine D2 error, and nothing else
    assert sum(verify(r["move"].split("-")[0], r["text"]).covered for r in rows) == 15     # only 15 of 91 contain a checkable claim
