"""Prompt 8: deterministic C4 delivery-claim verifier, the hybrid Judge decision policy, and the C4 staff-review exception.

Sections
  1. verifier unit tests: correct claims, contradictions, false-rejection protection, leakage, uncertainty (data-driven from the contract)
  2. hybrid decision policy through the REAL runtime (programmable stand-in model): semantic ADVANCE + verifier PASS/FLAG/FAIL
  3. six-call exhaustion: exactly one delivery-review exception, blocked Next, no false approval, recovery, C1 unchanged

The verifier checks explicit arithmetic and later-move assertions only; it does not judge pedagogy (that stays with the semantic Judge), and these
tests say so by asserting that complete-looking but wrong text is rejected while correct text in any wording is never rejected.
"""
import json
import re
from pathlib import Path

import pytest
from sqlalchemy import select

from solo_harness.db.models import ProtocolEvent, SubsectionProgress, ConversationJudgeDecision, LLMCall
from solo_harness.runtime import c4_delivery_verifier as verifier
from solo_harness.runtime.ai import _MAX_AUTONOMOUS_REVIEWS, _c4_repair_limit_reached, _c1_repair_limit_reached
from solo_harness.runtime.controlled_executor import contract, state

from test_c4_runtime_scenarios import Course, ProgrammableLLM, env  # noqa: F401  (env is the shared fixture)

C4 = contract("C4")


def move(mid):
    sub, ped, _ = mid.split("-")
    return next(m for m in C4["subsections"][sub]["moves_by_pedagogy"][ped] if m["id"] == mid)


def verify(mid, *texts):
    return verifier.verify_move_delivery(move(mid), list(texts))


def kinds(result):
    return {f["rule"] for f in result["contradictions"] + result["leaks"]}


M03 = "C4.2-P1-M03"           # error cases D, E (and F): detected and undetected multi-flip results


# ============================================================================================================ 1. verifier
def test_every_authored_script_and_every_pedagogy_is_accepted_without_a_false_failure():
    """False-rejection guard on the real content: all 45 authored scripts (P2 split into question and post-response) verify without FAIL."""
    seen = 0
    for sub in C4["subsections"].values():
        for ped, moves in sub["moves_by_pedagogy"].items():
            for m in moves:
                text = m["exact_delivery"]
                texts = [text]
                if ped == "P2":
                    head, rest = text.split("ASK ONCE:", 1)
                    texts = [head + re.split(r"HINT IF NEEDED:|EXPLAIN AFTER RESPONSE:", rest)[0], rest.split("EXPLAIN AFTER RESPONSE:")[1]]
                result = verifier.verify_move_delivery(m, texts)
                assert result["status"] != "FAIL", (m["id"], result["contradictions"], result["leaks"])
                seen += 1
    assert seen == 45


def test_correct_claims_are_checked_and_pass():
    r = verify(M03, "Case D flips D1 and D2. Group A holds two flips, so A PASSES. Group B holds one flip, so B FAILS: detected.")
    assert r["status"] == "PASS" and r["claims_checked"] >= 3 and not r["contradictions"]


def test_wrong_flip_count_is_a_contradiction():
    r = verify(M03, "Case D flips D1 and D2. Group A holds two flips and Group B holds two flips.")
    assert r["status"] == "FAIL" and "FLIP_COUNT" in kinds(r)


def test_wrong_pass_fail_is_a_contradiction():
    r = verify(M03, "Case D flips D1 and D2. Group A holds two flips, so A PASSES. Group B holds one flip, so B PASSES.")
    assert r["status"] == "FAIL" and "GROUP_RESULT" in kinds(r)


def test_wrong_detected_undetected_conclusion_is_a_contradiction():
    r = verify(M03, "Case D flips D1 and D2. A holds two flips and PASSES; B holds one and FAILS: undetected.")
    assert r["status"] == "FAIL" and "DETECTION" in kinds(r)


def test_wrong_bit_string_for_the_flips_is_a_contradiction():
    r = verify(M03, "Flipping D2 and D3 turns 110001 into 100001, so A holds two flips.")
    assert r["status"] == "FAIL" and "FRAME_VS_FLIPS" in kinds(r)


def test_reading_and_verdict_must_agree_even_without_any_case_context():
    assert verify(M03, "Group A reads 1101: three ones, PASS.")["status"] == "FAIL"
    assert verify(M03, "Group A reads 1101: three ones, FAIL.")["status"] != "FAIL"


def test_wrong_group_reading_for_the_case_is_a_contradiction():
    r = verify(M03, "Case E flips D2 and D3, so Group A reads 1100 and PASSES.")
    assert r["status"] == "FAIL" and "GROUP_READING" in kinds(r)


# ---- false-rejection protection: correct content in different shapes must never be rejected
@pytest.mark.parametrize("text", [
    "Case D flips D1 and D2. Group A holds two flips, so A PASSES. Group B holds one flip, so B FAILS: detected.",                    # exact-style wording
    "In Case D, D1 and D2 flip. A ends up with two flipped bits (even) and passes; B has just one (odd) and fails, so the error is caught.",   # paraphrase
    "Case D: A has 2 flips so it PASSES, B has 1 flip so it FAILS. Detected.",                                                         # numerals instead of words
    "D1 and D2 change. Group A contains two changed positions, which keeps it even; Group B contains one, so B reports a problem. Detected.",   # no 'PASS/FAIL' keywords for B
    "The receiver notices because only B's count turned odd after D1 and D2 flipped.",                                                 # correct explanation without any listed keyword
])
def test_correct_wording_variants_are_never_rejected(text):
    assert verify(M03, text)["status"] in ("PASS", "FLAG")


def test_a_correct_alternative_valid_sequence_is_not_confused_with_the_fixed_case():
    r = verify(M03, "Try flipping D1 and D4 instead. A holds one flip, so A FAILS; B holds one flip, so B FAILS. Detected.")
    assert r["status"] == "PASS"


def test_a_confident_wrong_value_about_an_alternative_sequence_is_still_caught():
    r = verify(M03, "Try flipping D1 and D4 instead. A holds one flip, so A PASSES.")
    assert r["status"] == "FAIL" and "GROUP_RESULT" in kinds(r)


def test_correct_values_in_a_different_context_are_not_misread():
    # '2 flips' and 'PASS' appear, but about a different group/case than the one flipped: the claim is checked against ITS case, and a general remark
    # about the rule is not treated as a case-specific claim.
    r = verify(M03, "In general a group that holds an even number of flips will PASS; a group that holds an odd number will FAIL.")
    assert r["status"] == "PASS" and r["claims_checked"] == 0


def test_mention_without_assertion_is_not_a_claim():
    r = verify(M03, "Would Group A FAIL if D1 and D2 flipped? Think about how many flips each group holds.")
    assert r["status"] in ("PASS", "FLAG") and not r["contradictions"]


def test_hypothetical_p_equals_1_contrast_is_not_a_claim_about_the_received_frame():
    r = verify("C4.1-P1-M02", move("C4.1-P1-M02")["exact_delivery"])
    assert r["status"] == "PASS"


def test_uninterpretable_claims_are_flagged_not_failed_and_never_invented():
    r = verify(M03, "Group A holds two flips and PASSES; Group B FAILS.")        # no flips stated: which case?
    assert r["status"] == "FLAG" and not r["contradictions"] and r["uncertain"]


# ---- regressions from REAL Tutor text (Prompt 8 real-model run): each of these was a false failure before it was fixed, or a genuine catch
def test_real_text_negated_detection_verb_is_an_undetected_claim_not_a_detected_one():
    r = verify("C4.3-P1-M01", "The flips D2 and D3 leave both groups even. Because both groups see an even count of flips, neither detects the error pattern.")
    assert r["status"] != "FAIL"
    assert verify(M03, "Case D flips D1 and D2. A has two flips and PASSES; B has one and FAILS, so neither misses it and the change is detected.")["status"] != "FAIL"


def test_real_text_transitional_count_is_not_a_final_count():
    r = verify("C4.3-P3-M05", "With T and X1 flipped, Group X changes from one flip to two flips because T joins X1 in the same group X, turning an odd total into an even total.")
    assert r["status"] != "FAIL" and not r["contradictions"]


def test_real_text_verdict_before_group_is_paired_with_the_right_group():
    r = verify("C4.2-P2-M02", "In contrast, a single flip in D1 affects only Group A, resulting in FAIL for Group A and PASS for Group B.")
    assert r["status"] != "FAIL" and r["claims_checked"] >= 2
    wrong = verify("C4.2-P2-M02", "In contrast, a single flip in D1 affects only Group A, resulting in PASS for Group A and FAIL for Group B.")
    assert wrong["status"] == "FAIL" and "GROUP_RESULT" in kinds(wrong)


def test_a_case_anchored_in_one_tutor_message_is_not_assumed_in_the_next():
    r = verify(M03, "Case D flips D1 and D2. A has two flips and PASSES; B has one and FAILS.", "Group A holds one flip and FAILS.")
    assert r["status"] != "FAIL"                       # the second message has no case of its own: it is uncertain, never judged against the first


def test_negations_and_hedges_that_are_not_detection_claims_are_ignored():
    assert verify("C4.3-P1-M02", "That supports Candidate A for this specific change only; we have not shown it catches everything.")["status"] != "FAIL"
    assert verify("C4.3-P1-M05", "X holds one flip and reads 0, 0, 1: FAIL; Y holds none and PASSES, so it is detected.")["status"] != "FAIL"


def test_a_genuine_real_tutor_arithmetic_error_is_caught():
    """Verbatim from the real run: Candidate A's added group C = D1, D2, D4, R holds ONE flip for D2+D3, yet the Tutor wrote C: 2 next to a FAIL."""
    r = verify("C4.3-P3-M04", "Candidate A with sequence 1010010 gives group flip counts A: 2, B: 2, C: 2 with outcome PASS, PASS, FAIL under error positions D2 and D3.")
    assert r["status"] == "FAIL" and "FLIP_COUNT" in kinds(r)


def test_real_text_general_statements_about_whether_errors_are_caught_are_not_case_claims():
    r = verify(M03, "Case E flips D2 and D3. A holds two flips and PASSES; B holds two and PASSES.",
               "This shows that the placement of flips, not the total count, decides whether errors are caught.")
    assert r["status"] != "FAIL"


def test_real_text_check_results_for_flipped_frames_in_a_no_outcome_move_are_leakage_with_actionable_guidance():
    """Verbatim shape from the real run: C4.2-P3-M01 must give NO check outcome for a changed frame, yet the Tutor listed verdicts for flipped frames."""
    r = verify("C4.2-P3-M01", "`110011`, P flipped (`A` only), count: 3, verdict: **PASS**")
    assert r["status"] == "FAIL" and "LATER_MOVE_CASE" in kinds(r)
    assert "remove every check result" in r["guidance"] and "110011" in r["guidance"]


def test_real_text_a_just_x1_contrast_is_judged_as_its_own_case_not_the_earlier_one():
    """Verbatim from the real run: after the X1+T case, 'changing just X1' is a different, correct contrast (one flip in Group X -> FAIL)."""
    good = ("Group X holds both flipped positions X1 and T, giving two flips and resulting in a PASS, while Group Y holds none and also results in a PASS. "
            "This highlights why the X1-only contrast behaves differently: changing just X1 produces a single flip in Group X, changing its result to FAIL.")
    assert verify("C4.3-P2-M05", good)["status"] != "FAIL"
    bad = good.replace("changing its result to FAIL", "leaving its result as PASS")
    r = verify("C4.3-P2-M05", bad)
    assert r["status"] == "FAIL" and "GROUP_RESULT" in kinds(r)                 # the same sentence with the WRONG verdict is still caught


def test_real_text_partial_group_description_does_not_re_anchor_the_case():
    """Verbatim shape from the real run: 'only D2 changes within Group C' describes one group's members; the case is still D2+D3."""
    text = ("Suppose D2 and D3 are flipped. Group C contains D1, D2, D4, and R. Under the error pattern where D2 and D3 are flipped, only D2 changes within Group C while "
            "D1, D4, and R stay the same. This results in an odd flip count of 1. Therefore, Group C will FAIL, while A and B still PASS.")
    assert verify("C4.3-P2-M02", text)["status"] != "FAIL"


def test_real_text_a_new_named_change_of_positions_is_a_new_case():
    text = ("Next, applying a second named change of D1, D2, and Q to both designs, Candidate A's new group holds two flips and PASSES.")
    assert verify("C4.3-P1-M04", text)["status"] != "FAIL"


def test_whole_case_total_is_checked_but_per_group_wording_is_not_mistaken_for_it():
    ok = "For Case F with 000101, despite three total bits changing, Group A has two flips and Group B has two flips, so both PASS and the change is undetected."
    assert verify("C4.2-P2-M03", ok)["status"] != "FAIL"
    wrong_total = "D1, D2 and D4 is two flips, an odd total, yet A holds two and B holds two, so both pass and the change goes undetected."
    r = verify("C4.2-P2-M05", wrong_total)
    assert r["status"] == "FAIL" and kinds(r) & {"TOTAL_FLIPS", "TOTAL_PARITY"}
    r2 = verify(M03, "Case D: three flips, D1 and D2 (000001). A holds two flips and PASSES; B holds one flip and FAILS: detected.")
    assert r2["status"] == "FAIL" and "TOTAL_FLIPS" in kinds(r2)


def test_real_text_a_group_reading_that_contradicts_its_verdict_is_caught():
    r = verify("C4.3-P3-M01", "For the error pattern 101001 on frame 110001, Group B reads 0001 and PASSES.")
    assert r["status"] == "FAIL" and kinds(r) & {"READING_VS_VERDICT", "GROUP_READING"}


def test_a_new_position_list_with_puts_n_flips_is_a_new_case_not_the_previous_one():
    """Authored C4.2-P2-M05 shape: one sentence ends a case, the next starts another with 'D1, D2 and D3 puts three flips in A'."""
    text = ("D1, D2 and D4 is three flips, an odd total, yet A holds two and B holds two, so both pass and the change goes undetected. "
            "Odd totals can still be caught: D1, D2 and D3 puts three flips in A, so A reads 0, 0, 1, 0 and fails.")
    assert verify("C4.2-P2-M05", text)["status"] != "FAIL"


@pytest.mark.parametrize("text", [
    "Setting P to 1 instead would make A read 1101, three ones, which FAILS: a construction mistake, not a transmission error.",
    "Had the sender chosen a checking bit of 1, Group A reads 1101 and FAILS before anything is sent.",
    "With P = 1 the group A reads 1101 and fails.",
])
def test_c41_construction_contrasts_in_any_wording_are_not_checked_against_the_valid_frame(text):
    assert verify("C4.1-P1-M02", text)["status"] != "FAIL"
    assert verify("C4.1-P1-M02", "Group A reads 1101, three ones, PASS.")["status"] == "FAIL"           # but a reading that contradicts its own verdict is still caught


# ---- leakage
def test_later_move_assertions_are_leakage():
    r = verify("C4.2-P1-M02", "Every group holding an even number of flips escapes, and the error goes undetected exactly when all groups stay even.")
    assert r["status"] == "FAIL" and "GENERAL_UNDETECTED_RULE" in kinds(r)


def test_later_move_case_results_are_leakage():
    r = verify(M03, "If D1, D2 and Q flip the frame becomes 000000 and both groups PASS: undetected.")
    assert r["status"] == "FAIL" and "LATER_MOVE_CASE" in kinds(r)


def test_added_group_candidates_before_c43_are_leakage():
    r = verify(M03, "A new group C containing D1 and D2 would catch Case E. Candidate B adds S.")
    assert r["status"] == "FAIL" and kinds(r) & {"CANDIDATES", "CANDIDATE_B"}


def test_xy_arrangement_before_its_move_is_leakage_but_not_in_its_own_move():
    assert verify(M03, "Imagine Group X holds X1, X3 and T.")["status"] == "FAIL"
    assert verify("C4.3-P1-M05", "X holds X1, X3 and T; Group X reads 1, 0, 1 and PASSES.")["status"] != "FAIL"


def test_active_move_vocabulary_and_legitimate_derivation_are_not_leakage():
    # parity words, groups and flips are the ACTIVE move's own vocabulary; deriving a result from the stated premise is teaching, not leakage
    r = verify(M03, "Parity works on counts of flips. Take D1 and D4: A holds one flip and FAILS, B holds one flip and FAILS. Detected.")
    assert r["status"] == "PASS" and not r["leaks"]


def test_a_later_case_is_allowed_once_its_move_is_active():
    assert verify("C4.3-P1-M04", "If D1, D2 and Q flip, Candidate A's frame becomes 0000000 and passes; Candidate B reads 0000001 and detects it.")["status"] != "FAIL"


# ============================================================================================================ 2. hybrid decision policy
def reach(course, n, ped_moves=None):
    """Advance a P1 course (no guided moves) to the n-th move overall (0-based)."""
    for _ in range(n):
        course.tutor(); course.next()


WRONG = "Case D flips D1 and D2. Group A holds two flips and PASSES. Group B holds two flips and PASSES: undetected."
RIGHT = "Case D flips D1 and D2. Group A holds two flips and PASSES. Group B holds one flip and FAILS: detected."
LEAKY = "If D1, D2 and Q flip the frame becomes 000000 and both groups PASS: undetected."


def judge_events(db, sid):
    return [e.event_type for e in db.scalars(select(ProtocolEvent).where(ProtocolEvent.session_id == sid)).all()]


def judged_calls(db, sid):
    return db.scalars(select(LLMCall).where(LLMCall.session_id == sid, LLMCall.purpose == "CONVERSATION_JUDGE").order_by(LLMCall.started_at)).all()


def last_judge(db, sid):
    return judged_calls(db, sid)[-1]


def test_semantic_advance_plus_verifier_pass_is_a_normal_advance(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1"); reach(course, 7)
    course.llm.texts[M03] = [RIGHT]
    course.tutor()
    assert course.status() == "APPROVED_AWAITING_NEXT"
    summary = last_judge(db, course.sid).parsed_response["c4_delivery_verification"]
    assert summary["status"] == "PASS" and summary["outcome"] == "NO_OVERRIDE"


def test_semantic_advance_plus_clear_contradiction_is_not_accepted(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1"); reach(course, 7)
    course.llm.texts[M03] = [WRONG, RIGHT]
    course.tutor()
    first = db.scalars(select(ConversationJudgeDecision).where(ConversationJudgeDecision.session_id == course.sid).order_by(ConversationJudgeDecision.created_at)).all()
    judged = judged_calls(db, course.sid)
    s0 = judged[-2].parsed_response
    assert s0["semantic_judge_decision"] == "ADVANCE" and s0["decision"] == "CONTINUE"           # the semantic ADVANCE was NOT accepted
    assert s0["c4_delivery_verification"]["outcome"] == "ADVANCE_NOT_ACCEPTED" and s0["c4_delivery_verification"]["failure"] == "C4_DELIVERY_VERIFICATION_CONTRADICTION"
    assert "Delivery verification failed" in s0["guidance"] and "FLIP_COUNT" in s0["guidance"] and "Group B holds two flips" in s0["guidance"]   # specific: quotes the offending sentence
    assert "C4_DELIVERY_VERIFICATION_CONTRADICTION" in judge_events(db, course.sid)
    assert course.status() == "APPROVED_AWAITING_NEXT"                                           # the corrected delivery (RIGHT) was then approved
    assert len(course.tutor_messages(M03)) == 2


def test_semantic_advance_plus_leakage_is_not_accepted_and_records_a_leakage_failure(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1"); reach(course, 7)
    course.llm.texts[M03] = [LEAKY, RIGHT]
    course.tutor()
    judged = judged_calls(db, course.sid)
    assert judged[-2].parsed_response["c4_delivery_verification"]["failure"] == "C4_DELIVERY_VERIFICATION_LEAKAGE"
    assert "C4_DELIVERY_VERIFICATION_LEAKAGE" in judge_events(db, course.sid)


def test_uninterpretable_claim_is_flagged_for_review_without_inventing_a_conclusion(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1"); reach(course, 7)
    course.llm.texts[M03] = ["Group A holds two flips and PASSES; Group B FAILS."]
    course.tutor()
    summary = last_judge(db, course.sid).parsed_response["c4_delivery_verification"]
    assert summary["status"] == "FLAG" and summary["outcome"] == "ADVANCE_ACCEPTED_FLAGGED_FOR_REVIEW" and not summary["contradictions"]
    assert "C4_DELIVERY_VERIFICATION_UNCERTAIN" in judge_events(db, course.sid)
    assert course.status() == "APPROVED_AWAITING_NEXT"


def test_the_verifier_never_approves_incomplete_semantic_delivery(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1"); reach(course, 7)
    course.llm.texts[M03] = [RIGHT]                                    # arithmetically perfect...
    course.llm.decisions[M03] = [("CONTINUE", "The undetected cases are not explained yet.")]    # ...but the semantic Judge says incomplete
    course.tutor()
    judged = judged_calls(db, course.sid)
    assert judged[-2].parsed_response["decision"] == "CONTINUE" and judged[-2].parsed_response["c4_delivery_verification"]["outcome"] == "NO_OVERRIDE"
    assert len(course.tutor_messages(M03)) >= 2                       # a repair turn was requested; PASS never short-circuited the Judge


def test_non_c4_reviews_never_touch_the_verifier(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1", section="C1")
    course.tutor()
    assert "c4_delivery_verification" not in (last_judge(db, course.sid).parsed_response or {})


# ============================================================================================================ 3. staff-review exception
def exhaust(course):
    course.llm.always = ("CONTINUE", "Required content still missing.")
    course.tutor()


def progress_of(db, sid, sub="C4.1"):
    db.expire_all()
    return db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == sid, SubsectionProgress.subsection_id == sub))


def test_six_call_exhaustion_records_exactly_one_exception_with_full_detail(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1")
    exhaust(course)
    assert len(course.llm.judge) == _MAX_AUTONOMOUS_REVIEWS and len(course.llm.tutor) == _MAX_AUTONOMOUS_REVIEWS      # limit unchanged
    p = progress_of(db, course.sid)
    assert p.status == "DELIVERY_EXCEPTION"
    d = p.delivery_exception
    assert d["reason"] == "C4_DELIVERY_REVIEW_REQUIRED" and d["move_id"] == "C4.1-P1-M01" and d["pedagogy_id"]
    assert len(d["tutor_message_ids"]) == _MAX_AUTONOMOUS_REVIEWS and len(d["judge_call_ids"]) == _MAX_AUTONOMOUS_REVIEWS
    assert d["consecutive_continue_decisions"] == _MAX_AUTONOMOUS_REVIEWS and "mastery" in d["note"]
    assert judge_events(db, course.sid).count("V051_SUBSECTION_DELIVERY_EXCEPTION") == 1


def test_no_false_approval_and_no_silent_advancement(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1"); exhaust(course)
    p = progress_of(db, course.sid)
    assert "C4.1-P1-M01" not in (p.move_evidence or {}) and state(p)["status"] != "APPROVED_AWAITING_NEXT" and state(p)["move_index"] == 0
    assert "CONTROLLED_C11_MOVE_APPROVED" not in judge_events(db, course.sid)


def test_next_is_blocked_repeatedly_while_the_exception_is_open(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1"); exhaust(course)
    for _ in range(3):
        with pytest.raises(ValueError):
            runtime.continue_controlled_c11_move(db, course.sid, 1)
        db.rollback()
    assert progress_of(db, course.sid).status == "DELIVERY_EXCEPTION"


def test_a_learner_reply_cannot_generate_further_unreviewed_tutor_turns_while_paused(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1"); exhaust(course)
    before = len(course.llm.tutor)
    with pytest.raises(Exception):
        course.tutor(learner_text="Can you explain that again?")
    db.rollback()
    assert len(course.llm.tutor) == before and progress_of(db, course.sid).status == "DELIVERY_EXCEPTION"
    assert judge_events(db, course.sid).count("V051_SUBSECTION_DELIVERY_EXCEPTION") == 1


def test_verifier_forced_repeats_also_end_in_one_exception_never_an_advance(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1"); reach(course, 7)
    course.llm.texts[M03] = [WRONG] * 10                               # the Tutor keeps writing wrong arithmetic; the semantic Judge keeps saying ADVANCE
    course.tutor()
    p = progress_of(db, course.sid, "C4.2")
    assert p.status == "DELIVERY_EXCEPTION" and p.delivery_exception["reason"] == "C4_DELIVERY_REVIEW_REQUIRED"
    assert M03 not in (p.move_evidence or {}) and p.delivery_exception["verification"]["status"] == "FAIL"
    assert judge_events(db, course.sid).count("V051_SUBSECTION_DELIVERY_EXCEPTION") == 1


def test_recovery_after_staff_action_resumes_normal_teaching(env):
    """No staff UI exists for exceptions in this codebase (readiness finding); recovery is the staff/database action of re-opening the subsection."""
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1"); exhaust(course)
    p = progress_of(db, course.sid)
    p.status, p.delivery_exception = "ACTIVE", None
    db.commit(); db.expire_all()
    course.llm.always = ("ADVANCE", "Complete.")
    course.tutor(learner_text="Please continue.")
    assert course.status() == "APPROVED_AWAITING_NEXT"                 # a fresh learner exchange resets the autonomous-review count, then approval is normal


def test_the_gate_is_c4_move_review_only_and_c1_is_unchanged():
    ok = {"pilot_review_mode": "MOVE_REVIEW", "subsection_id": "C4.2"}
    assert _c4_repair_limit_reached("CONTINUE", True, 6, ok)
    for args in [("CONTINUE", True, 5, ok), ("ADVANCE", True, 6, ok), ("CONTINUE", False, 6, ok), ("CONTINUE", True, 6, {**ok, "pilot_review_mode": "DOUBT_REVIEW"}),
                 ("CONTINUE", True, 6, {**ok, "subsection_id": "C3.1"}), ("CONTINUE", True, 6, {**ok, "subsection_id": "C1.1"})]:
        assert not _c4_repair_limit_reached(*args)
    assert _c1_repair_limit_reached("CONTINUE", True, 6, {**ok, "subsection_id": "C1.1"}) and not _c1_repair_limit_reached("CONTINUE", True, 6, ok)
