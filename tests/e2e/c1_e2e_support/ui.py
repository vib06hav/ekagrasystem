"""Provider-agnostic browser helpers for the C1 journey tests (stub and real-provider). Selectors only; no stub-specific text."""
from __future__ import annotations

import re
import time

NEXT = "form[hx-post='/session/actions/c11-next'] button"
RETRY = "form[hx-post='/session/actions/retry'] button"
SEND = "button:has-text('Send')"
COMPOSER = "#learner-text"
PAAS = "[data-paas-screen]"
ASSESSMENT_FORM = "form[hx-post='/session/actions/assessment-response']"
SECTION_COMPLETE = "[data-section-complete]"
EFFORT_LABEL = "Continue to effort rating"


def body(page) -> str:
    return page.inner_text("body")


def tutor_count(page) -> int:
    return len(page.query_selector_all("article.message.tutor"))


def learner_texts(page) -> list[str]:
    """The learner's own text of every learner message (the name/time header is excluded)."""
    return page.evaluate("""() => [...document.querySelectorAll('article.message.learner')].map(a =>
        [...a.childNodes].filter(n => !(n.classList && n.classList.contains('message-meta'))).map(n => n.textContent).join('').trim())""")


def tutor_texts(page) -> list[str]:
    return [e.query_selector(".tutor-content").inner_text().strip() for e in page.query_selector_all("article.message.tutor")]


def wait_tutor(page, count: int, timeout: int = 90000) -> None:
    page.wait_for_function("n => document.querySelectorAll('article.message.tutor').length >= n", arg=count, timeout=timeout)


def cur_move(page) -> str | None:
    """Move id of the newest Tutor message (the stub and the instrumented UI both put it in the subsection marker/trace)."""
    ids = re.findall(r"C1\.\d-P\d-M\d\d", page.content())
    return ids[-1] if ids else None


def send(page, text: str, timeout: int = 90000) -> None:
    before = tutor_count(page)
    page.fill(COMPOSER, text)
    page.click(SEND)
    wait_tutor(page, before + 1, timeout)


def begin(page, timeout: int = 90000) -> None:
    page.click("text=Begin study")
    wait_tutor(page, 1, timeout)


def next_label(page, timeout: int = 90000) -> str:
    page.wait_for_selector(NEXT, timeout=timeout)                  # present only once the Judge approved the move
    return page.inner_text(NEXT).strip()


def click_next(page, timeout: int = 90000) -> str:
    """Click Next/Next subsection/Continue to effort rating. Returns the label that was clicked."""
    label = next_label(page, timeout)
    before = tutor_count(page)
    page.click(NEXT)
    if label != EFFORT_LABEL:
        wait_tutor(page, before + 1, timeout)
    return label


def walk_to_effort_rating(page, answer_guided: str = "I think the first bit tells us something.", timeout: int = 90000) -> list[str]:
    """Walk every C1 move through backend-controlled Next, answering guided questions. Returns the labels clicked."""
    labels = []
    for _ in range(40):
        if page.query_selector(NEXT) is None:                       # a guided question is waiting for the learner
            send(page, answer_guided, timeout)
        label = click_next(page, timeout)
        labels.append(label)
        if label == EFFORT_LABEL:
            return labels
    raise AssertionError(f"never reached the effort rating; labels so far: {labels}")


def submit_paas(page, rating: int) -> None:
    page.wait_for_selector(PAAS, timeout=60000)
    page.check(f"input[name=rating][value='{rating}']")
    page.click("text=Continue to assessment")
    page.wait_for_selector(ASSESSMENT_FORM, timeout=90000)          # the assessment is frozen before the form is shown


def mcq_answers(stack, session_id: str, correct: bool) -> dict[str, str]:
    """Read-only audit of the frozen answer key (as the F1 walkthrough did) so a test can answer right or wrong on purpose."""
    newest = ("from assessment_instances i join attempts a on a.id=i.attempt_id where a.session_id=%s "
              "order by i.selected_at desc limit 1")
    keys = stack.query("select i.frozen_private_snapshot->'mcqs' " + newest, (session_id,))[0][0]
    options = stack.query("select i.frozen_public_snapshot->'mcqs' " + newest, (session_id,))[0][0]
    answers = {}
    for key, pub in zip(keys, options):
        if correct:
            answers[key["id"]] = key["correct_option_id"]
        else:
            answers[key["id"]] = next(o["id"] for o in pub["options"] if o["id"] != key["correct_option_id"])
    return answers


def submit_assessment(page, answers: dict[str, str], text: str) -> None:
    page.wait_for_selector(ASSESSMENT_FORM, timeout=90000)
    for qid, option in answers.items():
        page.check(f"input[name={qid.lower()}_answer][value='{option}']")
    page.fill("textarea[name=response_text]", text)
    page.click(f"{ASSESSMENT_FORM} button")


def wait_phase(stack, session_id: str, phase: str, timeout: float = 120.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if stack.query("select phase from sessions where id=%s", (session_id,))[0][0] == phase:
            return
        time.sleep(0.5)
    raise AssertionError(f"session never reached phase {phase}; at {stack.query('select phase from sessions where id=%s', (session_id,))[0][0]}")


def wait_idle(stack, session_id: str, timeout: float = 240.0) -> None:
    """Wait until no Tutor/Judge operation of the session is in flight. The Tutor->Judge->repair chain runs in the background, so a
    test must not decide what the learner does next from the page alone while a (possibly multi-second) real-model chain is running."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        busy = stack.query("select count(*) from llm_calls c join attempts a on a.id=c.attempt_id where a.session_id=%s "
                           "and c.status in ('STARTED','SENDING','RECEIVED')", (session_id,))[0][0]
        if not busy:
            return
        time.sleep(0.5)
    raise AssertionError(f"operations still in flight after {timeout}s")


def settle(page, stack, session_id: str, ui_poll_ms: int = 2500) -> None:
    """Backend idle, then give the page its polling interval to render the final state."""
    wait_idle(stack, session_id)
    page.wait_for_timeout(ui_poll_ms)
