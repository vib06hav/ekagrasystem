"""C1 browser dress rehearsal against the REAL provider (Category 2: explicitly opt-in, never part of the default run).

    EKAGRA_E2E_REAL_PROVIDER=1 EKAGRA_E2E_REAL_ENV_FILE=/path/provider.env \
    EKAGRA_E2E_PG_ADMIN_URL=postgresql+psycopg://USER@127.0.0.1:PORT/postgres \
        python -m pytest tests/e2e/test_c1_real_provider_rehearsal.py -q -s

The app never sees the real key: it talks to a loopback proxy (see c1_e2e_support/real_provider.py) that holds the key, enforces a
call/cost budget (EKAGRA_E2E_REAL_MAX_CALLS / EKAGRA_E2E_REAL_MAX_COST), logs cost, and injects provider faults in front of the real
provider. Synthetic learner only. Evidence (screenshots, transcripts, call summaries) is written under pytest's temp directory.

These tests assert HARD invariants only (nothing leaks, nothing is lost or duplicated, state transitions are correct). Whether the
tutoring is pedagogically good is judged by reading the transcripts they save, not by regexes.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from c1_e2e_support import ui  # noqa: E402
from c1_e2e_support.consistency import check_export_matches_database, check_session, one  # noqa: E402
from c1_e2e_support.learner_plans import P2_PLAN  # noqa: E402

LEAK_PATTERNS = [r'"learner_message"', r'"ready_for_judge"', r"\bready_for_judge\b", r"C1\.\d-P\d-M\d\d", r"\[CONTROLLED_C1", r"\{\s*\"decision\"",
                 r"\bConversationJudge\b", r"\bV051TutorOutput\b", r"Traceback", r"\[stub\]"]


@pytest.fixture
def evidence(real_stack, tmp_path_factory):
    out = tmp_path_factory.getbasetemp() / "e2e-real-evidence"
    out.mkdir(parents=True, exist_ok=True)
    return out


def current_move(stack, session_id: str, ped: str) -> tuple[str, str]:
    sub, idx = stack.query("select subsection_id, instructional_state->'controlled_c11'->>'move_index' from subsection_progress "
                           "where session_id=%s and status='ACTIVE'", (session_id,))[0]
    return sub, f"{sub}-{ped}-M{int(idx) + 1:02d}"


def assert_no_leaks(page) -> None:
    text = "\n".join(ui.tutor_texts(page))
    assert text.strip(), "no tutor text rendered"
    for pattern in LEAK_PATTERNS:
        assert not re.search(pattern, text), f"internal content leaked into a Tutor message: {pattern}"


def save(page, evidence: Path, name: str) -> None:
    page.screenshot(path=str(evidence / f"{name}.png"), full_page=True)


def budget_note(stack) -> str:
    s = stack.provider.summary()
    return f"calls={s['calls']} (real={s['real_calls']}, injected={s['injected']}) spent={s['spent']} mean_latency_ms={s['mean_latency_ms']}"


# ------------------------------------------------------------------------------------------------------------- full journey
def test_real_provider_full_c1_journey_p2_with_paas_assessment_and_completion(real_session, real_stack, evidence):
    s = real_session("P2")
    page, stack = s.page, real_stack
    plan = {sub: {m: [x.split(":", 1) for x in steps] for m, steps in moves.items()} for sub, moves in P2_PLAN.items()}
    ui.begin(page, 150000)
    save(page, evidence, "01_first_tutor_message")
    assert_no_leaks(page)
    ui.settle(page, stack, s.session_id)
    labels, doubt_done, reloaded = [], False, False
    for _ in range(60):
        sub, move = current_move(stack, s.session_id, "P2")
        steps = plan.get(sub, {}).get(move.split("-")[-1], [])
        answers = [t for k, t in steps if k != "doubt"]
        doubts = [t for k, t in steps if k == "doubt"]
        tries = 0
        ui.settle(page, stack, s.session_id)                          # the Tutor -> Judge (-> repair) chain has finished
        while page.query_selector(ui.NEXT) is None and page.query_selector(ui.COMPOSER) is not None and tries < 4:
            ui.send(page, answers[tries] if tries < len(answers) else "I'm still not sure, can you help me?", 150000)
            tries += 1
            ui.settle(page, stack, s.session_id)
        ui.next_label(page, 150000)
        if doubts and not doubt_done:
            ui.send(page, doubts[0], 150000)                         # a doubt after approval: answered, the move stays credited
            doubt_done = True
            ui.settle(page, stack, s.session_id)
            if page.query_selector(ui.NEXT) is None:
                ui.send(page, "ok, that makes sense, thank you", 150000)
                ui.settle(page, stack, s.session_id)
            assert_no_leaks(page)
        labels.append(ui.click_next(page, 150000))
        if len(labels) == 7 and not reloaded:
            before_tutor, before_learner = ui.tutor_texts(page), ui.learner_texts(page)
            page.reload()
            page.wait_for_load_state("networkidle")
            assert ui.tutor_texts(page) == before_tutor and ui.learner_texts(page) == before_learner, "transcript changed across a reload"
            other = s.ctx.new_page()                                  # a second tab shows the same conversation
            other.goto(stack.base_url + "/session")
            other.wait_for_load_state("networkidle")
            assert ui.tutor_texts(other) == before_tutor
            other.close()
            reloaded = True
        if labels[-1] == ui.EFFORT_LABEL:
            break
    assert labels == (["Next"] * 4 + ["Next subsection"]) * 3 + ["Next"] * 4 + [ui.EFFORT_LABEL], f"unexpected Next sequence: {labels}"
    assert_no_leaks(page)
    # --- Paas
    ui.submit_paas(page, 6)
    save(page, evidence, "02_assessment_form")
    assert one(stack, "select rating from paas_responses where session_id=%s", (s.session_id,)) == 6
    # --- Fixed assessment, answered correctly with a good subjective response; the REAL blind Judge scores it.
    ui.submit_assessment(page, ui.mcq_answers(stack, s.session_id, correct=True),
                         "The sequence has three 1s including the parity bit, so with the stated parity rule the check gives the result "
                         "shown by its count. That tells the receiver whether the data may have been corrupted, but not which bit changed.")
    ui.wait_phase(stack, s.session_id, "SECTION_COMPLETE", timeout=240)
    page.reload()
    page.wait_for_load_state("networkidle")
    assert page.query_selector(ui.SECTION_COMPLETE) is not None and "Next section" in ui.body(page)
    save(page, evidence, "03_section_complete")
    (evidence / "transcript_p2.json").write_text(json.dumps({"tutor": ui.tutor_texts(page), "learner": ui.learner_texts(page)}, indent=2))
    assert len(ui.tutor_texts(page)) >= 20 and len(ui.learner_texts(page)) >= 5, "the whole conversation stays visible on the completion screen"
    row = stack.query("select e.mcq_score, e.subjective_score, e.passed, e.judge_findings->>'reason' from phase2_evaluations e "
                      "join assessment_responses r on r.id=e.assessment_response_id join assessment_instances i on i.id=r.assessment_instance_id "
                      "where i.session_id=%s", (s.session_id,))
    (evidence / "assessment_result.json").write_text(json.dumps({"row": row}, default=str, indent=2))
    assert row and row[0][0] == 3, f"all three correct MCQs must score 3: {row}"
    assert one(stack, "select current_transition_id from sessions where id=%s", (s.session_id,)) == "C1", "no automatic progression to C2"
    summary = check_session(stack, s.session_id)
    assert summary["delivery_exceptions"] == 0 and summary["evaluations"] == 1
    check_export_matches_database(stack, s.session_id)
    print("\n[real-provider journey]", budget_note(stack), "| evidence:", evidence)


# ------------------------------------------------------------------------------------------------------------- failures & recovery
def _to_first_guided_question(page, stack, session_id):
    ui.begin(page, 150000)
    ui.settle(page, stack, session_id)
    ui.click_next(page, 150000)                                       # M01 (explain) -> M02 (first guided question)
    ui.settle(page, stack, session_id)
    assert page.query_selector(ui.COMPOSER) is not None, "M02 should be waiting for the learner"


def test_real_provider_failures_show_retry_reuse_the_saved_answer_and_never_leak_output(real_session, real_stack, evidence):
    proxy = real_stack.provider
    answer = "110 is a sequence of three bits, while 1 is a single bit."
    # --- malformed Tutor output: never shown, learner answer kept once, retry uses the REAL provider and succeeds
    s = real_session("P2")
    page = s.page
    _to_first_guided_question(page, real_stack, s.session_id)
    before = ui.tutor_count(page)
    proxy.inject("malformed", 1, "V051TutorOutput")
    page.fill(ui.COMPOSER, answer)
    page.click(ui.SEND)
    page.wait_for_selector("[data-generation-error]", timeout=60000)
    assert "cut off mid-" not in ui.body(page), "malformed provider output reached the learner"
    assert ui.tutor_count(page) == before and ui.learner_texts(page).count(answer) == 1
    save(page, evidence, "10_invalid_output_retry_card")
    page.wait_for_selector(f"{ui.RETRY}:not([disabled])", timeout=60000)
    page.click(ui.RETRY)
    ui.wait_tutor(page, before + 1, 150000)
    assert ui.learner_texts(page).count(answer) == 1
    assert one(real_stack, "select count(*) from llm_calls c join attempts a on a.id=c.attempt_id where a.session_id=%s and c.status='INVALID_OUTPUT' "
                           "and c.error_class='VALIDATION_FAILURE'", (s.session_id,)) == 1
    check_session(real_stack, s.session_id)
    # --- three server errors exhaust the automatic retries -> FAILED -> manual retry succeeds
    s = real_session("P2")
    page = s.page
    _to_first_guided_question(page, real_stack, s.session_id)
    before = ui.tutor_count(page)
    proxy.inject("http500", 3, "V051TutorOutput")
    page.fill(ui.COMPOSER, answer)
    page.click(ui.SEND)
    page.wait_for_selector("[data-generation-error]", timeout=90000)
    assert one(real_stack, "select count(*) from llm_calls c join attempts a on a.id=c.attempt_id where a.session_id=%s and c.status='FAILED' "
                           "and c.error_class='TECHNICAL_FAILURE'", (s.session_id,)) == 1
    page.wait_for_selector(f"{ui.RETRY}:not([disabled])", timeout=60000)
    page.click(ui.RETRY)
    ui.wait_tutor(page, before + 1, 150000)
    assert ui.learner_texts(page).count(answer) == 1
    check_session(real_stack, s.session_id)
    # --- repeated failure ends in the teaching-stage technical hold with the transcript still visible
    s = real_session("P2")
    page = s.page
    _to_first_guided_question(page, real_stack, s.session_id)
    proxy.inject("http500", 30, "V051TutorOutput")
    page.fill(ui.COMPOSER, answer)
    page.click(ui.SEND)
    for _ in range(6):
        page.wait_for_selector(f"[data-technical-hold], {ui.RETRY}:not([disabled])", timeout=90000)
        if page.query_selector("[data-technical-hold]"):
            break
        page.click(ui.RETRY)
    proxy.clear_faults()
    assert page.query_selector("[data-hold-stage='teaching']") is not None and page.query_selector("[data-conversation]") is not None
    card = page.inner_text("[data-technical-hold]")
    assert "Your conversation and your responses so far are saved." in card and "assessment" not in card.lower()
    assert page.query_selector(ui.RETRY) is None and ui.learner_texts(page).count(answer) == 1
    save(page, evidence, "11_technical_hold_with_transcript")
    # --- an invalid JUDGE reply keeps the Tutor message visible; retry asks the real Judge again
    s = real_session("P1")
    page = s.page
    proxy.inject("malformed", 1, "ConversationJudgeOutput")
    ui.begin(page, 150000)
    page.wait_for_selector("[data-generation-error]", timeout=90000)
    assert ui.tutor_count(page) == 1 and page.query_selector(ui.NEXT) is None
    first_message = ui.tutor_texts(page)[0]
    page.wait_for_selector(f"{ui.RETRY}:not([disabled])", timeout=60000)
    page.click(ui.RETRY)
    page.wait_for_selector(ui.NEXT, timeout=240000)                   # the real Judge eventually approved after the retry
    # A real Judge may ask for a repair first (adding a Tutor message), so the count is not fixed; what must hold is that the original
    # message was neither lost nor altered by the Judge failure and its recovery.
    assert ui.tutor_count(page) >= 1 and ui.tutor_texts(page)[0] == first_message
    check_session(real_stack, s.session_id)
    print("\n[real-provider failures]", budget_note(real_stack))


# ------------------------------------------------------------------------------------------------------------- repair limit & doubts
def test_real_provider_repair_limit_pauses_move_reviews_but_not_doubts(real_session, real_stack, evidence):
    proxy = real_stack.provider
    # six synthetic Judge CONTINUEs on a MOVE review with a real Tutor -> exactly one hold, no seventh Tutor reply, no C2
    s = real_session("P1")
    page = s.page
    proxy.inject("judge_continue", 6, "ConversationJudgeOutput")
    page.click("text=Begin study")
    page.wait_for_selector("[data-delivery-exception]", timeout=240000)
    assert ui.tutor_count(page) == 6 and "Teaching is paused" in ui.body(page)
    assert page.query_selector(ui.COMPOSER) is None and page.query_selector(ui.NEXT) is None and page.query_selector(ui.RETRY) is None
    assert_no_leaks(page)
    save(page, evidence, "20_move_review_repair_limit_pause")
    page.reload()
    page.wait_for_load_state("networkidle")
    assert page.query_selector("[data-delivery-exception]") is not None
    assert one(real_stack, "select count(*) from protocol_events where session_id=%s and event_type='V051_SUBSECTION_DELIVERY_EXCEPTION'", (s.session_id,)) == 1
    assert one(real_stack, "select count(distinct transition_id) from attempts where session_id=%s", (s.session_id,)) == 1
    check_session(real_stack, s.session_id)
    # the same six CONTINUEs on a DOUBT review do NOT pause; the learner can keep talking
    s = real_session("P1")
    page = s.page
    ui.begin(page, 150000)
    page.wait_for_selector(ui.NEXT, timeout=150000)
    proxy.inject("judge_continue", 8, "ConversationJudgeOutput")
    before = ui.tutor_count(page)
    page.fill(ui.COMPOSER, "Why do we count the ones at all?")
    page.click(ui.SEND)
    ui.wait_tutor(page, before + 7, 240000)
    for _ in range(40):                                               # wait for the bounded doubt chain to finish
        busy = one(real_stack, "select count(*) from llm_calls c join attempts a on a.id=c.attempt_id where a.session_id=%s "
                               "and c.status in ('STARTED','SENDING','RECEIVED')", (s.session_id,))
        if not busy:
            break
        page.wait_for_timeout(1000)
    proxy.clear_faults()
    assert page.query_selector("[data-delivery-exception]") is None and page.query_selector(ui.COMPOSER) is not None
    assert one(real_stack, "select count(*) from protocol_events where session_id=%s and event_type='V051_SUBSECTION_DELIVERY_EXCEPTION'", (s.session_id,)) == 0
    save(page, evidence, "21_doubt_review_not_paused")
    send_before = ui.tutor_count(page)
    ui.send(page, "ok, thank you, I understand now", 150000)          # the learner continues; the real Judge can approve
    page.wait_for_selector(ui.NEXT, timeout=150000)
    check_session(real_stack, s.session_id)
    print("\n[real-provider repair limit]", budget_note(real_stack), "| tutor messages before/after continuing:", send_before, ui.tutor_count(page))
