"""C1 browser smoke test: real app server + real PostgreSQL (disposable) + real browser + deterministic stub provider.

Run (see README "C1 browser smoke test"):
    EKAGRA_E2E_PG_ADMIN_URL=postgresql+psycopg://USER@127.0.0.1:PORT/postgres python -m pytest tests/e2e/test_c1_browser_smoke.py -q

What it covers: session creation and the section overview, backend-controlled progression through C1.1 moves, the C1.1 visual,
an incorrect and a correct answer (verified fact-check reaches the Tutor), transcript continuity across reload and a second tab,
post-approval doubts, provider failure -> retry, malformed output (INVALID_OUTPUT) -> retry, the technical hold (transcript and
stage-appropriate wording preserved, no retry control), the Judge repair-limit pause for a MOVE review (no seventh Tutor message,
no C2), and the absence of that pause for a DOUBT review (bounded, the learner can keep talking).

What it does NOT cover (not exercised, so not claimed): the C1 fixed-assessment screens, Paas, section completion, any real model
output (the stub only exercises the UI/backend/database), and the word-cap feature (off by default, never enabled here).
"""
from __future__ import annotations

import re
import time

import pytest

# Learner answers must not collide with text inside the C1.1 visuals (which label their cases "Example A", "Example B").
NEXT = "form[hx-post='/session/actions/c11-next'] button"
RETRY = "form[hx-post='/session/actions/retry'] button"


# ------------------------------------------------------------------------------------------------------------- helpers
def body(page) -> str:
    return page.inner_text("body")


def n_stub(page) -> int:
    return body(page).count("[stub]")


def wait_stub(page, count: int, timeout: int = 40000) -> None:
    page.wait_for_function("n => document.body.innerText.split('[stub]').length - 1 >= n", arg=count, timeout=timeout)


def cur_move(page) -> str | None:
    ids = re.findall(r"C1\.1-P\d-M\d\d", body(page))
    return ids[-1] if ids else None


def send(page, text: str) -> None:
    before = n_stub(page)
    page.fill("#learner-text", text)
    page.click("button:has-text('Send')")
    wait_stub(page, before + 1)


def click_next(page) -> None:
    before = n_stub(page)
    page.wait_for_selector(NEXT, timeout=40000)                 # appears only after the Judge approved the move
    page.click(NEXT)
    wait_stub(page, before + 1)


def click_retry(page) -> None:
    """The Retry button is disabled while a request is in flight; wait until it is genuinely clickable (avoids a swap race)."""
    page.wait_for_selector(f"{RETRY}:not([disabled])", timeout=60000)
    page.click(RETRY)


def begin(page) -> None:
    page.click("text=Begin study")
    wait_stub(page, 1)


def awaiting_answer(page) -> bool:
    move, text = cur_move(page), body(page)
    return bool(move) and f"Question for {move}" in text and f"Complete explanation for {move}" not in text


def advance_to(page, target: str) -> dict:
    """Walk the backend-controlled progression to `target`, answering guided questions. Returns visuals seen per move."""
    visuals = {}
    for _ in range(12):
        move = cur_move(page)
        visuals[move] = max(visuals.get(move, 0), len(page.query_selector_all(".controlled-c11-visual")))
        if move == target:
            return visuals
        if awaiting_answer(page):
            send(page, "my first answer")
        click_next(page)
    raise AssertionError(f"did not reach {target}; at {cur_move(page)}")


def to_first_guided_question(page) -> str:
    """P2: M01 is an explanation, M02 the first guided question. Returns the move id."""
    begin(page)
    advance_to(page, "C1.1-P2-M02")
    assert awaiting_answer(page), "M02 should be waiting for the learner's answer"
    return "C1.1-P2-M02"


def wait_idle(stack, session_id: str, timeout: float = 60.0) -> None:
    """Wait until no operation of the session is still in flight (the Tutor/Judge chain has finished)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        busy = stack.query("select count(*) from llm_calls c join attempts a on a.id = c.attempt_id where a.session_id = %s "
                           "and c.status in ('STARTED', 'SENDING', 'RECEIVED')", (session_id,))[0][0]
        if not busy:
            return
        time.sleep(0.5)
    raise AssertionError("operations still in flight after %ss" % timeout)


def learner_rows(stack, session_id: str, text: str) -> int:
    return stack.query("select count(*) from messages m join attempts a on a.id = m.attempt_id "
                       "where a.session_id = %s and m.role = 'LEARNER' and m.content_text = %s", (session_id, text))[0][0]


# ------------------------------------------------------------------------------------------------------------- tests
def test_session_creation_overview_and_first_tutor_message(new_session):
    s = new_session("P2")
    text = body(s.page)
    assert "SECTION 1 OVERVIEW" in text and "Begin study" in text, "overview should render before the study begins"
    begin(s.page)
    assert "C1.1-P2-M01" in body(s.page) and s.page.query_selector("#learner-text") is not None


def test_progression_visual_incorrect_answer_continuity_and_doubt(new_session, e2e_stack):
    s = new_session("P2")
    page = s.page
    begin(page)
    visuals = advance_to(page, "C1.1-P2-M03")
    assert cur_move(page) == "C1.1-P2-M03", "backend-controlled progression reaches M03 through Next"
    assert any(visuals.values()), f"the C1.1 visual should render somewhere on the way: {visuals}"

    send(page, "101")                                                                   # incorrect answer
    text = body(page)
    assert "sequence 101 does not match" in text, "verified fact-check must reach the Tutor and render"
    assert text.count("\n101\n") == 1 and text.index("\n101\n") < text.index("does not match")
    assert learner_rows(e2e_stack, s.session_id, "101") == 1, "stored exactly once"
    assert len(page.query_selector_all(".controlled-c11-visual")) >= 1

    transcript = lambda p: body(p).split("SUBSECTION 1 OF 4")[1].split("Elapsed")[0]        # noqa: E731
    before = transcript(page)
    page.reload()
    page.wait_for_load_state("networkidle")
    assert transcript(page) == before, "reload keeps the transcript identical and in order"
    other = s.ctx.new_page()
    other.goto(e2e_stack.base_url + "/session")
    other.wait_for_load_state("networkidle")
    assert "C1.1-P2-M03" in body(other) and body(other).count("\n101\n") == 1, "a second tab resumes the same conversation"
    other.close()

    send(page, "why is that?")                                                          # post-approval doubt
    assert "clarification for C1.1-P2-M03" in body(page) and cur_move(page) == "C1.1-P2-M03", "doubt answered without advancing"


def test_correct_answer_reaches_the_tutor_as_a_match(new_session, e2e_stack):
    s = new_session("P2")
    begin(s.page)
    advance_to(s.page, "C1.1-P2-M03")
    send(s.page, "110")
    assert "Your sequence matches" in body(s.page)
    assert learner_rows(e2e_stack, s.session_id, "110") == 1


def test_provider_failure_shows_retry_and_retry_recovers_without_duplicating_the_answer(new_session, e2e_stack):
    s = new_session("P2")
    page = s.page
    move = to_first_guided_question(page)
    before = n_stub(page)
    e2e_stack.stub.tutor = "fail500"
    page.fill("#learner-text", "my first answer")
    page.click("button:has-text('Send')")
    page.wait_for_selector("[data-generation-error]", timeout=60000)
    assert "That step could not be completed" in body(page)
    assert body(page).count("\nmy first answer\n") == 1, "the saved answer stays visible once on the retry card"
    e2e_stack.stub.tutor = "ok"
    click_retry(page)
    wait_stub(page, before + 1)
    assert f"Complete explanation for {move}" in body(page) and "data-generation-error" not in page.content()
    assert body(page).count("\nmy first answer\n") == 1
    assert learner_rows(e2e_stack, s.session_id, "my first answer") == 1
    rows = e2e_stack.query("select c.status, c.error_class from llm_calls c join attempts a on a.id=c.attempt_id "
                           "where a.session_id=%s and c.purpose='TUTOR' and c.retry_number>0", (s.session_id,))
    assert rows == [("SUCCEEDED", None)]


def test_malformed_tutor_output_renders_the_retry_state_and_retry_succeeds(new_session, e2e_stack):
    s = new_session("P2")
    page = s.page
    move = to_first_guided_question(page)
    before = n_stub(page)
    e2e_stack.stub.tutor = "malformed"
    page.fill("#learner-text", "my first answer")
    page.click("button:has-text('Send')")
    page.wait_for_selector("[data-generation-error]", timeout=40000)
    failed = e2e_stack.query("select c.status, c.error_class from llm_calls c join attempts a on a.id=c.attempt_id "
                             "where a.session_id=%s and c.purpose='TUTOR' and c.status<>'SUCCEEDED'", (s.session_id,))
    assert failed == [("INVALID_OUTPUT", "VALIDATION_FAILURE")]
    e2e_stack.stub.tutor = "ok"
    click_retry(page)
    wait_stub(page, before + 1)
    assert f"Complete explanation for {move}" in body(page) and body(page).count("\nmy first answer\n") == 1


def test_technical_hold_keeps_the_transcript_uses_teaching_wording_and_offers_no_retry(new_session, e2e_stack):
    s = new_session("P2")
    page = s.page
    move = to_first_guided_question(page)
    e2e_stack.stub.tutor = "fail500"
    page.fill("#learner-text", "my first answer")
    page.click("button:has-text('Send')")
    for _ in range(6):                                                                   # initial failure + retries until exhausted
        page.wait_for_selector(f"[data-technical-hold], {RETRY}:not([disabled])", timeout=60000)
        if page.query_selector("[data-technical-hold]"):
            break
        click_retry(page)
    else:
        pytest.fail("retries never ended in a technical hold")
    text = body(page)
    assert "Technical hold" in text
    assert page.query_selector("[data-hold-stage='teaching']") is not None
    # Transcript preserved on the hold screen.
    assert f"Question for {move}" in text and "\nmy first answer\n" in text and page.query_selector("[data-conversation]") is not None
    # Stage-appropriate wording: no claim that an assessment exists during teaching.
    card = page.inner_text("[data-technical-hold]")
    assert "Your conversation and your responses so far are saved." in card
    assert "assessment" not in card.lower()
    for internal in ("RETRY_EXHAUSTED", "TECHNICAL_FAILURE", "Traceback", "provider", "stub"):
        assert internal not in card, internal
    # Terminal: no retry control, no composer.
    assert page.query_selector(RETRY) is None and page.query_selector("#learner-text") is None
    assert e2e_stack.query("select c.status, c.error_class from llm_calls c join attempts a on a.id=c.attempt_id "
                           "where a.session_id=%s and c.status='TECHNICAL_HOLD'", (s.session_id,)) == [("TECHNICAL_HOLD", "RETRY_EXHAUSTED")]
    assert learner_rows(e2e_stack, s.session_id, "my first answer") == 1


def test_judge_repair_limit_pauses_c1_with_the_transcript_and_no_progression(new_session, e2e_stack):
    stub = e2e_stack.stub
    s = new_session("P1")                                  # P1 M01 is a worked example: the Tutor is ready, so the Judge reviews it
    page = s.page
    stub.judge = "continue"
    tutors_before, judges_before = stub.count("V051TutorOutput"), stub.count("ConversationJudgeOutput")
    page.click("text=Begin study")
    page.wait_for_selector("[data-delivery-exception]", timeout=90000)
    text = body(page)
    assert "Teaching is paused" in text and "study staff review" in text
    # Six Tutor turns and six Judge reviews, never a seventh Tutor message.
    assert stub.count("V051TutorOutput") - tutors_before == 6 and stub.count("ConversationJudgeOutput") - judges_before == 6
    assert n_stub(page) == 6, "the whole transcript stays visible on the paused screen"
    assert page.query_selector("[data-conversation]") is not None
    # No way forward from the page: no composer, no Next, no retry.
    assert page.query_selector("#learner-text") is None and page.query_selector(NEXT) is None and page.query_selector(RETRY) is None
    # Nothing internal leaks into the learner-visible text.
    for hidden in ("JUDGE_REPAIR_LIMIT", "CONTINUE", "Judge", "Traceback", "exception"):
        assert hidden not in text, hidden
    # Persisted state: exactly one exception, session still in C1 teaching, no completion, no C2.
    events = e2e_stack.query("select count(*) from protocol_events where session_id=%s and event_type='V051_SUBSECTION_DELIVERY_EXCEPTION'",
                             (s.session_id,))
    assert events == [(1,)]
    assert e2e_stack.query("select status, delivery_exception->>'reason' from subsection_progress "
                           "where session_id=%s and subsection_id='C1.1'", (s.session_id,)) == [("DELIVERY_EXCEPTION", "JUDGE_REPAIR_LIMIT_EXHAUSTED")]
    assert e2e_stack.query("select a.transition_id, count(*) from attempts a where a.session_id=%s group by 1", (s.session_id,)) == [("C1", 1)]
    assert e2e_stack.query("select phase, current_transition_id from sessions where id=%s", (s.session_id,)) == [("INTERVENTION_ACTIVE", "C1")]
    assert e2e_stack.query("select count(*) from messages m join attempts a on a.id=m.attempt_id where a.session_id=%s and m.role='TUTOR'",
                           (s.session_id,)) == [(6,)]
    # It survives a reload (persisted, not a transient screen), and C2 is still not reachable.
    page.reload()
    page.wait_for_load_state("networkidle")
    assert page.query_selector("[data-delivery-exception]") is not None and n_stub(page) == 6
    assert "C2.1" not in body(page) and re.search(r"Section\s+2", body(page)), "later sections are listed but nothing from C2 is shown"


def test_judge_repeat_continue_on_a_doubt_does_not_pause_and_the_learner_can_keep_talking(new_session, e2e_stack):
    stub = e2e_stack.stub
    s = new_session("P1")
    page = s.page
    page.click("text=Begin study")
    wait_stub(page, 1)
    page.wait_for_selector(NEXT, timeout=40000)                       # move 1 approved by the Judge (default: advance)
    stub.judge = "continue"                                           # from now on the Judge keeps asking for repairs
    tutors_before, judges_before = stub.count("V051TutorOutput"), stub.count("ConversationJudgeOutput")
    page.fill("#learner-text", "why is that?")
    page.click("button:has-text('Send')")
    wait_stub(page, 1 + 7)                                            # the original reply + 7 doubt replies (6 reviewed, 1 final)
    wait_idle(e2e_stack, s.session_id)
    # Existing bounded behaviour: 7 doubt replies, 6 reviews. No new pause.
    assert stub.count("V051TutorOutput") - tutors_before == 7 and stub.count("ConversationJudgeOutput") - judges_before == 6
    text = body(page)
    assert page.query_selector("[data-delivery-exception]") is None and "Teaching is paused" not in text
    assert page.query_selector("#learner-text") is not None, "the learner can still write"
    assert page.query_selector(NEXT) is None, "the doubt interaction is still open, so Next stays unavailable (original C1 flow)"
    assert e2e_stack.query("select count(*) from protocol_events where session_id=%s and event_type='V051_SUBSECTION_DELIVERY_EXCEPTION'",
                           (s.session_id,)) == [(0,)]
    assert e2e_stack.query("select status from subsection_progress where session_id=%s and subsection_id='C1.1'",
                           (s.session_id,)) == [("ACTIVE",)]
    # The learner carries on; once the Judge approves, the move is approved again and Next returns.
    stub.judge = "advance"
    send(page, "but why does it matter?")
    page.wait_for_selector(NEXT, timeout=40000)
    assert learner_rows(e2e_stack, s.session_id, "but why does it matter?") == 1
    assert e2e_stack.query("select count(*) from protocol_events where session_id=%s and event_type='V051_SUBSECTION_DELIVERY_EXCEPTION'",
                           (s.session_id,)) == [(0,)]
