"""C1 browser journey (Category 1: routine, deterministic, stub provider): onboarding, the full C1 teaching journey, Paas, the
fixed assessment, section completion, and the assessment failure / review-hold paths. Same safety model as the smoke test (see
conftest.py): disposable PostgreSQL, in-process stub provider, no external calls.

Covers: /join onboarding with the consent dialog; C1.1-C1.4 progression through backend-controlled Next; Paas (entry, required
rating, persistence, reload); the fixed assessment (entry, answers, submission, reload, evaluation, result); section completion;
no automatic progression after a failed assessment; a Judge "cannot score" review hold (never recorded as a failure); database and
research-export consistency after each journey.

Not covered here: real model output (see test_c1_real_provider_rehearsal.py, opt-in) and C2-C4 content.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from c1_e2e_support import ui  # noqa: E402
from c1_e2e_support.consistency import check_export_matches_database, check_session, one  # noqa: E402

P1_LABELS = (["Next"] * 3 + ["Next subsection"]) * 3 + ["Next"] * 3 + [ui.EFFORT_LABEL]       # P1: 4 moves in each of 4 subsections


# ------------------------------------------------------------------------------------------------------------- onboarding
def test_onboarding_welcome_details_intro_consent_then_session(e2e_stack, browser):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    try:
        page.goto(e2e_stack.base_url + "/")
        page.wait_for_load_state("networkidle")
        assert "Welcome to Ekagra AI" in ui.body(page)
        sessions_before = one(e2e_stack, "select count(*) from sessions")
        page.click("text=Get started")
        assert "Let's get to know you" in ui.body(page) and page.is_visible("input[name=institutional_id]")
        # Required details block progress: the details step is still showing after an empty Continue.
        page.click("button:has-text('Continue →')")
        assert "Let's get to know you" in ui.body(page) and "Understanding Error Detection" not in ui.body(page)
        page.fill("input[name=institutional_id]", "SYNTH-E2E-0001")
        page.fill("input[name=age]", "20")
        page.select_option("select[name=gender]", index=1)
        page.select_option("select[name=educational_qualification]", index=1)
        page.click("button:has-text('Continue →')")
        assert "Understanding Error Detection" in ui.body(page)
        page.click("button:visible:text-is('Back')")                                          # Back keeps what was typed
        assert page.input_value("input[name=institutional_id]") == "SYNTH-E2E-0001"
        page.click("button:has-text('Continue →')")
        page.click("button:visible:text-is('Continue')")
        assert "Study Overview" in ui.body(page)
        page.click("button:visible:text-is('Continue')")
        assert "Your Learning Journey" in ui.body(page)
        page.click("#open-consent")                                                          # consent dialog (draft text is not asserted)
        assert page.is_visible("#consent-modal") and "Study Information & Consent" in ui.body(page)
        page.click("button:visible:text-is('Close')")
        assert not page.is_visible("#consent-modal") and one(e2e_stack, "select count(*) from sessions") == sessions_before, \
            "closing the consent dialog must not create a session"
        page.click("#open-consent")
        assert page.is_disabled("#consent-confirm"), "'I agree' must stay disabled until the acknowledgement box is ticked"
        page.check("#consent-ack")
        assert page.is_enabled("#consent-confirm")
        page.click("#consent-confirm")                                                       # "I agree — continue" -> POST /join
        page.wait_for_url("**/session")
        page.wait_for_load_state("networkidle")
        assert "SECTION 1 OVERVIEW" in ui.body(page) and "Begin study" in ui.body(page)
        assert one(e2e_stack, "select count(*) from sessions") == sessions_before + 1
        assert one(e2e_stack, "select count(*) from sessions where institutional_id=%s", ("SYNTH-E2E-0001",)) == 1
        # Age/gender/qualification are collected by the form but this branch must not persist them (no such columns).
        assert one(e2e_stack, "select count(*) from information_schema.columns where table_name='sessions' "
                              "and column_name in ('age','gender','educational_qualification')") == 0
    finally:
        ctx.close()


# ------------------------------------------------------------------------------------------------------------- full journey
def _journey_to_assessment(s, stack):
    """P1 session -> every C1 move -> Paas -> assessment form. Returns the Next labels that were clicked."""
    page = s.page
    ui.begin(page)
    labels = []
    reloaded = False
    for _ in range(40):
        label = ui.click_next(page)
        labels.append(label)
        if len(labels) == 6 and not reloaded:                                  # mid-teaching reload: transcript identical and ordered
            before = ui.tutor_texts(page)
            page.reload()
            page.wait_for_load_state("networkidle")
            assert ui.tutor_texts(page) == before, "transcript changed across a reload"
            reloaded = True
        if label == ui.EFFORT_LABEL:
            break
    return labels


def test_full_c1_journey_teaching_paas_assessment_and_section_completion(new_session, e2e_stack):
    stub = e2e_stack.stub
    s = new_session("P1")
    page = s.page
    labels = _journey_to_assessment(s, e2e_stack)
    assert labels == P1_LABELS, f"Next must follow the authored move sequence, got {labels}"
    # Teaching finished: all four subsections complete, Paas is next (not the assessment, not C2).
    page.wait_for_selector(ui.PAAS, timeout=60000)
    assert e2e_stack.query("select subsection_id, status from subsection_progress where session_id=%s order by order_in_attempt", (s.session_id,)) \
        == [(f"C1.{i}", "COMPLETED") for i in range(1, 5)]
    assert e2e_stack.query("select phase, current_transition_id from sessions where id=%s", (s.session_id,)) == [("PAAS_PENDING", "C1")]
    # --- Paas: entry, required rating, reload consistency
    text = ui.body(page)
    assert "Mental effort" in text and "How much mental effort did you invest" in text and "Up next: assessment".lower() in text.lower()
    assert len(page.query_selector_all("input[name=rating]")) == 9
    assert page.is_disabled("text=Continue to assessment"), "a rating is required: the button is disabled until one is chosen"
    assert one(e2e_stack, "select count(*) from paas_responses where session_id=%s", (s.session_id,)) == 0
    page.reload()
    page.wait_for_load_state("networkidle")
    assert page.query_selector(ui.PAAS) is not None, "the Paas screen survives a reload"
    ui.submit_paas(page, 7)
    page.wait_for_selector(ui.ASSESSMENT_FORM, timeout=90000)
    assert e2e_stack.query("select rating, instrument_id, instrument_version, transition_id, pedagogy_id from paas_responses where session_id=%s",
                           (s.session_id,)) == [(7, "EKAGRAAI_PAAS_MENTAL_EFFORT_9", "1.0", "C1", "P1")]
    assert one(e2e_stack, "select phase from sessions where id=%s", (s.session_id,)) == "ASSESSMENT_ACTIVE"
    # --- Assessment: renders four questions, reload keeps it open, a correct submission is evaluated and the section completes
    assert "Answer all four questions" in ui.body(page) and len(page.query_selector_all("input[name=mcq1_answer]")) == 4
    page.reload()
    page.wait_for_load_state("networkidle")
    assert page.query_selector(ui.ASSESSMENT_FORM) is not None
    ui.submit_assessment(page, ui.mcq_answers(e2e_stack, s.session_id, correct=True),
                         "The sequence has an odd number of ones, so the even-parity check fails.")
    ui.wait_phase(e2e_stack, s.session_id, "SECTION_COMPLETE")
    page.reload()
    page.wait_for_load_state("networkidle")
    assert page.query_selector(ui.SECTION_COMPLETE) is not None and "Section completed" in ui.body(page) and "Next section" in ui.body(page)
    assert e2e_stack.query("select e.status, e.mcq_score, e.subjective_score, e.passed from phase2_evaluations e "
                           "join assessment_responses r on r.id=e.assessment_response_id join assessment_instances i on i.id=r.assessment_instance_id "
                           "where i.session_id=%s", (s.session_id,)) == [("FINALIZED", 3, 2, True)]
    assert e2e_stack.query("select status, passed from attempts where session_id=%s", (s.session_id,)) == [("PASSED", True)]
    assert one(e2e_stack, "select count(*) from protocol_events where session_id=%s and event_type='ASSESSMENT_EVALUATED'", (s.session_id,)) == 1
    # --- No automatic progression: still C1 until the learner presses Next section; a second tab agrees with the first.
    assert e2e_stack.query("select phase, current_transition_id from sessions where id=%s", (s.session_id,)) == [("SECTION_COMPLETE", "C1")]
    other = s.ctx.new_page()
    other.goto(e2e_stack.base_url + "/session")
    other.wait_for_load_state("networkidle")
    assert "Section completed" in ui.body(other) and "Next section" in ui.body(other)
    other.close()
    summary = check_session(e2e_stack, s.session_id)
    assert summary["paas"] == 1 and summary["assessment_responses"] == 1 and summary["evaluations"] == 1 and summary["delivery_exceptions"] == 0
    check_export_matches_database(e2e_stack, s.session_id)
    # --- The explicit, learner-controlled transition: Next section opens C2 (and only then).
    page.click("text=Next section")
    ui_wait = e2e_stack.query
    for _ in range(40):
        if ui_wait("select current_transition_id from sessions where id=%s", (s.session_id,))[0][0] == "C2":
            break
        page.wait_for_timeout(500)
    assert e2e_stack.query("select current_transition_id from sessions where id=%s", (s.session_id,)) == [("C2",)]
    assert e2e_stack.query("select transition_id from attempts where session_id=%s order by assigned_at", (s.session_id,)) == [("C1",), ("C2",)]


def test_failed_assessment_does_not_advance_to_c2_and_opens_a_new_c1_attempt(new_session, e2e_stack):
    stub = e2e_stack.stub
    stub.subjective_points = 0
    s = new_session("P1")
    page = s.page
    _journey_to_assessment(s, e2e_stack)
    ui.submit_paas(page, 3)
    ui.submit_assessment(page, ui.mcq_answers(e2e_stack, s.session_id, correct=False), "I am not sure about this one.")
    for _ in range(120):                                                                  # evaluation -> failed attempt -> new attempt
        if one(e2e_stack, "select count(*) from attempts where session_id=%s", (s.session_id,)) == 2:
            break
        page.wait_for_timeout(500)
    assert e2e_stack.query("select sequence_in_transition, status, passed from attempts where session_id=%s order by assigned_at", (s.session_id,))[0] \
        == (1, "FAILED", False)
    # The existing policy: a new C1 teaching attempt. NOT C2, no completion, and no "Next section" offered.
    assert e2e_stack.query("select current_transition_id, phase from sessions where id=%s", (s.session_id,)) == [("C1", "INTERVENTION_ACTIVE")]
    assert e2e_stack.query("select distinct transition_id from attempts where session_id=%s", (s.session_id,)) == [("C1",)]
    page.reload()
    page.wait_for_load_state("networkidle")
    text = ui.body(page)
    assert "Teaching activity 2" in text and "Next section" not in text and page.query_selector(ui.SECTION_COMPLETE) is None
    check_session(e2e_stack, s.session_id)


def test_judge_that_cannot_score_is_a_review_hold_not_a_failed_assessment(new_session, e2e_stack):
    stub = e2e_stack.stub
    stub.subjective_points = None                                                          # "cannot score": must never become a 0 / failure
    s = new_session("P1")
    page = s.page
    _journey_to_assessment(s, e2e_stack)
    ui.submit_paas(page, 5)
    ui.submit_assessment(page, ui.mcq_answers(e2e_stack, s.session_id, correct=True), "An answer the stub judge declines to score.")
    page.wait_for_selector("[data-generation-error]", timeout=120000)                      # offered as a retryable hold
    assert one(e2e_stack, "select count(*) from phase2_evaluations e join assessment_responses r on r.id=e.assessment_response_id "
                          "join assessment_instances i on i.id=r.assessment_instance_id where i.session_id=%s", (s.session_id,)) == 0
    assert e2e_stack.query("select status from attempts where session_id=%s", (s.session_id,)) == [("ASSESSMENT_ACTIVE",)] or \
        one(e2e_stack, "select count(*) from attempts where session_id=%s and status in ('FAILED','PASSED')", (s.session_id,)) == 0
    assert e2e_stack.query("select error_class from llm_calls c join attempts a on a.id=c.attempt_id where a.session_id=%s and c.purpose='JUDGE'",
                           (s.session_id,)) == [("REVIEW_HOLD",)]
    assert one(e2e_stack, "select count(*) from assessment_responses r join assessment_instances i on i.id=r.assessment_instance_id where i.session_id=%s",
               (s.session_id,)) == 1, "the learner's submitted response is kept"
    stub.subjective_points = 2                                                             # the Judge can now score: Retry completes it
    page.wait_for_selector(f"{ui.RETRY}:not([disabled])", timeout=60000)
    page.click(ui.RETRY)
    ui.wait_phase(e2e_stack, s.session_id, "SECTION_COMPLETE")
    assert e2e_stack.query("select e.passed, e.subjective_score from phase2_evaluations e join assessment_responses r on r.id=e.assessment_response_id "
                           "join assessment_instances i on i.id=r.assessment_instance_id where i.session_id=%s", (s.session_id,)) == [(True, 2)]
    check_session(e2e_stack, s.session_id)


def test_research_export_includes_the_assessment_evaluation(new_session, e2e_stack):
    s = new_session("P1")
    _journey_to_assessment(s, e2e_stack)
    ui.submit_paas(s.page, 5)
    ui.submit_assessment(s.page, ui.mcq_answers(e2e_stack, s.session_id, correct=True), "Odd number of ones, so the check fails.")
    ui.wait_phase(e2e_stack, s.session_id, "SECTION_COMPLETE")
    info = check_export_matches_database(e2e_stack, s.session_id)           # also asserts exported == stored for every table
    assert info["phase2_evaluations_in_database"] == 1
    assert info["phase2_evaluations_in_export"] == info["phase2_evaluations_in_database"], info
