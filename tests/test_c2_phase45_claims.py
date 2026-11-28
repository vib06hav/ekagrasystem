"""Phase 4.5 adversarial claim-validation suite (deterministic; no model, no network).  Each case: (contract move, replies/ready, text, expected action, expected verdict kinds)."""
import pytest

from solo_harness.runtime import tutor_claims as t
from solo_harness.runtime.controlled_executor import CONTRACT_FILES, contract

V = {cid: cid for cid in CONTRACT_FILES["C2"]}
V4 = "EKAGRAAI_CONTROLLED_C2_V4"


def run(move, text, *, replies=None, ready=False, cid=V4, mode="MOVE", learner=()):
    spec = contract("C2", cid)
    mv = next(m for c in spec["subsections"].values() for ped in c["moves_by_pedagogy"].values() for m in ped if m["id"] == move)
    if replies is None:
        replies = 1 if mv["learner_response_policy"] == "guided" else 0
        ready = mv["learner_response_policy"] == "guided"
    ev = t.build_evidence(cid, move, replies=replies, ready_for_judge=ready, response_mode=mode)
    claims, decision = t.validate_text(text, ev, learner)
    return ev, claims, decision


def verdicts(claims):
    return {c.verdict for c in claims}


# ---- J1: direct arithmetic (permanent screenshot regression first)
def test_screenshot_regression_100101_four_ones_even_parity_is_contradicted():
    for move in ("C2.1-P1-M02", "C2.1-P1-M05", "C2.1-P2-M04"):
        for cid in V.values():
            _, claims, d = run(move, "100101 has four 1s, so it has even parity and passes the check.", cid=cid)
            assert d.action == t.CORRECT and t.CONTRADICTED in verdicts(claims)
            assert {c.attribute for c in claims if c.verdict == t.CONTRADICTED} >= {"ones_count", "ones_parity", "check_result"}


@pytest.mark.parametrize("text", [
    "100101 has three 1s, an odd number of ones, so it fails the even-parity check.",
    "The valid frame 101101 has four 1s and passes.",
    "101101 has four 1s, whereas 100101 has three 1s.",
    "100101 does not have four 1s.",
    "Flip position 3, 1→0: 101101 becomes 100101 (three 1s); the even-parity check fails.",
    "111111 contains 6 ones, an even number, so it passes even parity even though two bits changed.",
    "If 100101 had four 1s it would pass, but it does not.",
    "Does 100101 have an even number of ones?",
    "Good work. Let's look at how one flipped bit changes the result.",
])
def test_true_or_non_asserted_statements_are_not_blocked(text):
    _, claims, d = run("C2.1-P1-M04", text, replies=0)
    assert d.action == t.DELIVER, [(c.attribute, c.verdict, c.reason) for c in d.blocking]


@pytest.mark.parametrize("text,attr", [
    ("101101 has five 1s.", "ones_count"),
    ("101101 has an odd number of ones, so it is the valid frame.", "ones_parity"),
    ("111111 has five 1s and fails the check.", "ones_count"),
    ("011111 passes the parity check.", "check_result"),
    ("100101 does not fail the check.", "check_result"),
    ("The original frame is 100101.", "role_original"),
    ("Flipping position 3 turns 101101 into 100111.", "transform"),
    ("In the valid frame, position 3 changed from 0 to 1.", "position_change"),
    ("Flip positions 2 and 4: 101101 becomes 111111.", "transform"),
])
def test_false_statements_are_contradicted(text, attr):
    _, claims, d = run("C2.1-P1-M04", text, replies=0)
    assert d.action == t.CORRECT and any(c.attribute == attr and c.verdict == t.CONTRADICTED for c in claims), [(c.attribute, c.verdict) for c in claims]


# ---- J3/J4: grids, localization, detection limits
@pytest.mark.parametrize("move,text", [
    ("C2.3-P1-M03", "The failed row 2 and column 3 intersect at R1C1."),
    ("C2.3-P1-M04", "Reverse R1C4 and the grid is restored."),
    ("C2.3-P1-M02", "Row 1 and column 2 fail in the received grid."),            # C2.2's example, not this one
    ("C2.3-P1-M05", "A single parity check tells you which bit flipped."),
    ("C2.3-P1-M05", "Passing the parity check means no bit was flipped."),
    ("C2.4-P1-M02", "A single parity check detects every two-bit error."),
    ("C2.4-P1-M04", "Two-dimensional parity corrects any two flipped bits."),
    ("C2.3-P1-M03", "One failed row and one failed column prove exactly one bit changed."),
    ("C2.1-P1-M01", "Position 9 holds the parity bit."),
    ("C2.2-P1-M05", "The flipped cell is R5C9."),
])
def test_wrong_grid_localization_and_detection_claims_block(move, text):
    _, claims, d = run(move, text, replies=0)
    assert d.action == t.CORRECT, [(c.attribute, c.verdict, c.reason) for c in claims]


@pytest.mark.parametrize("move,text", [
    ("C2.3-P1-M02", "Row 2 and column 3 fail; all other groups pass."),
    ("C2.3-P1-M03", "Failed row 2 and column 3 intersect at R2C3, which identifies the cell only if exactly one bit changed."),
    ("C2.3-P1-M04", "Reverse R2C3 and the grid returns to 1010 / 0101 / 1111."),
    ("C2.3-P1-M05", "A single parity check cannot say which bit changed, but 2D parity can locate one flipped cell."),
    ("C2.4-P1-M02", "Single parity misses two-bit errors, while 2D parity detects every two-bit pattern."),
    ("C2.4-P1-M02", "A single parity check does not detect two flips."),
    ("C2.2-P1-M05", "Row 1 and column 2 fail in 1110 / 0101 / 1111."),
])
def test_true_grid_and_rule_statements_pass(move, text):
    _, claims, d = run(move, text, replies=0)
    assert d.action == t.DELIVER, [(c.attribute, c.verdict, c.reason) for c in d.blocking]


# ---- J2/J7: answer boundary, later-move and P3 protections
def test_question_stage_must_not_reveal_the_authored_answer():
    ev, claims, d = run("C2.1-P2-M04", "An odd number of flips makes the check fail, and an even number leaves it satisfied.", replies=0)
    assert d.action == t.CORRECT and t.PREMATURE in verdicts(claims)
    _, claims, d = run("C2.1-P2-M04", "Look at the one-flip, two-flip and three-flip cases. What do you notice?", replies=0)
    assert d.action == t.DELIVER
    _, claims, d = run("C2.1-P2-M04", "An odd number of flips makes the check fail, and an even number leaves it satisfied.", replies=1, ready=True)
    assert d.action == t.DELIVER          # after the learner has answered, the explanation is permitted


def test_later_move_frames_are_premature_but_learner_supplied_ones_are_allowed():
    _, claims, d = run("C2.1-P1-M01", "Next we will corrupt it into 111111.", replies=0)
    assert t.PREMATURE in verdicts(claims) and d.action == t.CORRECT
    _, claims, d = run("C2.1-P1-M01", "You mentioned 111111, which is a fair thing to wonder about.", replies=0, learner=("what about 111111?",))
    assert t.PREMATURE not in verdicts(claims)


def test_p3_move_must_not_ask_the_learner_a_question():
    _, claims, d = run("C2.1-P3-M01", "Compare these two frames. What do you notice?", replies=0)
    assert any(c.attribute == "p3_interaction" for c in claims) and d.action == t.CORRECT


def test_correction_instruction_never_leaks_protected_values_and_is_bounded():
    ev, claims, d = run("C2.1-P2-M04", "100101 has four 1s and passes.", replies=0)
    instruction = t.correction_instruction(d, ev)
    assert "[CLAIM_VALIDATION_FEEDBACK]" in instruction and t.MAX_CORRECTION_ATTEMPTS == 2
    for token in ev.protected:
        assert token not in instruction.replace(d.blocking[0].sentence, "")


# ---- evidence integrity / provenance / determinism
def test_evidence_is_session_pinned_and_has_provenance():
    for cid in V.values():
        ev, _, _ = run("C2.3-P1-M03", "ok", cid=cid)
        assert ev.contract_id == cid and len(ev.contract_sha256) == 64
        assert ev.provenance["localized"]["kind"] == "authored" and ev.provenance["localized"]["contract_id"] == cid


def test_validation_is_deterministic_and_fast():
    import time
    text = "100101 has four 1s, an even number of ones, so it passes. Row 2 and column 3 fail."
    a = run("C2.3-P1-M02", text, replies=0)[2].as_dict()
    start = time.perf_counter()
    for _ in range(200):
        b = run("C2.3-P1-M02", text, replies=0)[2].as_dict()
    assert a == b and (time.perf_counter() - start) / 200 < 0.05
