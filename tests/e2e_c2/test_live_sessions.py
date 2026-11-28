"""Phase 4.3 live-session browser workflows: the REAL app, a disposable PostgreSQL database, real Chrome, a deterministic local provider stub.

What this proves: operator selection through the real console, server-side validation and pinning, the pinned contract reaching the Tutor
(the stub echoes the contract hash it was sent), visuals, the V4 hint ladder, non-interactive P3, assessment freezing with the pinned bank,
MCQ3 grid rendering, reload/resume, and that creating another session with a different configuration never changes an existing one.
What it does NOT prove: real-model Tutor/Judge behaviour, tutoring quality, or anything about real learners.

Run: EKAGRA_E2E_PG_ADMIN_URL=postgresql+psycopg://USER@127.0.0.1:PORT/postgres python -m pytest tests/e2e_c2 -q
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from solo_harness.runtime import research_versions as rv  # noqa: E402

CONFIGS = {"A": ("V3", "C2_BANK_V1"), "B": ("V3", "C2_BANK_V2"), "C": ("V4", "C2_BANK_V1"), "D": ("V4", "C2_BANK_V2")}
TAG = {"V3": "e81e7e6a", "V4": "75765cdf"}
HINT_L1 = "Think about what the receiver actually holds when it runs its check."          # C2.1-P2-M01 level 1 (identical in V4's contract)
VARIANTS = {"desktop-light": ({"width": 1280, "height": 900}, "light"), "desktop-dark": ({"width": 1280, "height": 900}, "dark"),
            "mobile390-light": ({"width": 390, "height": 844}, "light"), "mobile390-dark": ({"width": 390, "height": 844}, "dark"),
            "mobile360-light": ({"width": 360, "height": 780}, "light"), "mobile360-dark": ({"width": 360, "height": 780}, "dark")}
SHOTS = Path(os.environ["EKAGRA_C2_SHOTS"]) if os.environ.get("EKAGRA_C2_SHOTS") else None
NEXT = "form[hx-post='/session/actions/c11-next'] button"


class Watch:
    """Console errors, page errors and failed network responses seen by one page.  The browser's automatic /favicon.ico request
    (the app ships none) is ignored; everything else counts."""

    def __init__(self, page):
        self.events = []
        page.on("console", lambda m: self.events.append(("console", m.text)) if m.type == "error" and not (m.location.get("url") or "").endswith("/favicon.ico") else None)
        page.on("pageerror", lambda e: self.events.append(("pageerror", str(e))))
        page.on("response", lambda r: self.events.append(("http", f"{r.status} {r.url}")) if r.status >= 400 and not r.url.endswith("/favicon.ico") else None)


def shot(page, name):
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(SHOTS / f"{name}.png"), full_page=True)


def body(page):
    return page.inner_text("body")


def stubs(page):
    return body(page).count("[stub]")


def wait_stub(page, n, timeout=40000):
    page.wait_for_function("n => document.body.innerText.split('[stub]').length - 1 >= n", arg=n, timeout=timeout)


def begin(page):
    """Click 'Begin study'; if the htmx swap has not started (a click that raced the page's script initialisation), click once more."""
    page.click("text=Begin study")
    try:
        wait_stub(page, 1, timeout=8000)
    except Exception:                                                                                  # noqa: BLE001
        if page.query_selector("text=Begin study"):
            page.click("text=Begin study")
        wait_stub(page, 1)


def operator_launch(browser, live, config, *, section="C2", pedagogy="P2", mode="teaching", assessment_set=None, variant="desktop-light"):
    viewport, scheme = VARIANTS[variant]
    teaching, bank = CONFIGS[config]
    ctx = browser.new_context(viewport=viewport, color_scheme=scheme)
    page = ctx.new_page()
    watch = Watch(page)
    page.goto(live.base_url + "/internal/master")
    page.check(f"input[name=teaching_version][value={teaching}]")
    page.check(f"input[name=assessment_bank][value={bank}]")
    expected = f"Teaching: {teaching} | Assessment: {'Original bank' if bank == 'C2_BANK_V1' else bank}"
    assert expected in page.inner_text("[data-config-summary]")
    page.check(f"input[name=section][value={section}]")
    page.check(f"input[name=pedagogy][value={pedagogy}]")
    page.check(f"input[name=mode][value={mode}]")
    if assessment_set:
        page.select_option("#assessment-set", assessment_set)
    page.click("button:has-text('Launch')")
    page.wait_for_url("**/session")
    page.wait_for_load_state("networkidle")
    session_id = live.query("select id from sessions order by created_at desc limit 1")[0][0]
    return ctx, page, watch, str(session_id)


def pin_of(live, session_id):
    return live.query("select runtime_config_snapshot->'research_selection' from sessions where id = %s", (session_id,))[0][0]


def c2_binding(live, session_id):
    return live.query("select instructional_state->'controlled_executor'->>'contract_id', instructional_state->'controlled_executor'->>'contract_sha256' "
                      "from subsection_progress where session_id = %s and subsection_id like 'C2.%%' and instructional_state->'controlled_executor' is not null",
                      (session_id,))


def assert_pin(live, session_id, config):
    teaching, bank = CONFIGS[config]
    pin = pin_of(live, session_id)
    assert pin["configuration_id"] == config and pin["environment"] == "development" and pin["operator"]["channel"] == "master_console"
    assert pin["teaching"]["version"] == teaching and pin["teaching"]["contract_id"] == f"EKAGRAAI_CONTROLLED_C2_{teaching}"
    assert pin["teaching"]["contract_sha256"] == rv.TEACHING_VERSIONS[teaching]["contract_sha256"] and pin["teaching"]["selected_at"]
    assert pin["assessment"]["bank_version"] == bank and pin["assessment"]["bank_sha256"] == rv.ASSESSMENT_BANKS[bank]["bank_sha256"]
    assert pin["assessment"]["schema_version"] == rv.ASSESSMENT_BANKS[bank]["schema_version"] and pin["assessment"]["selected_at"]
    events = live.query("select payload from protocol_events where session_id = %s and event_type = 'RESEARCH_VERSIONS_PINNED'", (session_id,))
    assert len(events) == 1 and events[0][0]["configuration_id"] == config and events[0][0]["contract_sha256"] == pin["teaching"]["contract_sha256"]
    return pin


# ======================================================================================================== operator selector
@pytest.mark.parametrize("variant", ["desktop-light", "mobile360-dark"])
def test_operator_selector_shows_default_and_experimental_states_in_words(browser, live, variant):
    viewport, scheme = VARIANTS[variant]
    ctx = browser.new_context(viewport=viewport, color_scheme=scheme)
    page = ctx.new_page()
    watch = Watch(page)
    page.goto(live.base_url + "/internal/master")
    summary = "[data-config-summary]"
    assert "Teaching: V3 | Assessment: Original bank — DEFAULT configuration" in page.inner_text(summary)
    assert page.is_checked("input[name=teaching_version][value=V3]") and page.is_checked("input[name=assessment_bank][value=C2_BANK_V1]")
    page.check("input[name=teaching_version][value=V4]")
    assert "Teaching: V4 | Assessment: Original bank — EXPERIMENTAL configuration (audited)" in page.inner_text(summary)
    page.check("input[name=assessment_bank][value=C2_BANK_V2]")
    assert "Teaching: V4 | Assessment: C2_BANK_V2 — EXPERIMENTAL configuration (audited)" in page.inner_text(summary)
    assert not page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
    shot(page, f"selector_{variant}")
    assert not watch.events, watch.events
    ctx.close()


# ============================================================================================ teaching, all four configurations
@pytest.mark.parametrize("config", list(CONFIGS))
def test_live_p2_session_runs_on_its_pinned_contract_and_survives_reload_and_other_launches(browser, live, config):
    teaching, bank = CONFIGS[config]
    ctx, page, watch, sid = operator_launch(browser, live, config, pedagogy="P2")
    pin = assert_pin(live, sid, config)
    begin(page)
    text = body(page)
    assert f"[stub] C2.1-P2-M01 contract={TAG[teaching]}" in text and "QUESTION:" in text           # the Tutor was sent the PINNED contract
    assert page.query_selector(".controlled-c11-visual, figure.pg-figure") is not None                 # the move's visual rendered
    shot(page, f"live_{config}_first_move")
    # a guided P2 move: reply "not sure" -> V4 delivers hint level 1; V3 has no ladder and explains
    before = stubs(page)
    page.fill("#learner-text", "I am not sure")
    page.click("button:has-text('Send')")
    wait_stub(page, before + 1)
    text = body(page)
    if teaching == "V4":
        assert "HINT1:" in text and HINT_L1 in text and "EXPLANATION" not in text.split("HINT1:")[-1]
    else:
        assert "HINT" not in text and "EXPLANATION complete" in text
    rows = c2_binding(live, sid)
    assert rows and {r[0] for r in rows} == {pin["teaching"]["contract_id"]} and {r[1] for r in rows} == {pin["teaching"]["contract_sha256"]}
    # reload / resume: same session, same pinned contract, same transcript
    page.reload()
    page.wait_for_load_state("networkidle")
    assert f"contract={TAG[teaching]}" in body(page) and pin_of(live, sid) == pin
    # the operator launches the OPPOSITE configuration in another browser context: this session must not change
    other = {"A": "D", "B": "C", "C": "B", "D": "A"}[config]
    ctx2, page2, watch2, sid2 = operator_launch(browser, live, other, pedagogy="P2")
    assert sid2 != sid and pin_of(live, sid2)["configuration_id"] == other
    assert pin_of(live, sid) == pin
    page.reload()
    page.wait_for_load_state("networkidle")
    after = stubs(page)
    if teaching == "V4":                                                                              # reply again: the ladder continues on the pinned V4
        page.fill("#learner-text", "still not sure")
        page.click("button:has-text('Send')")
        wait_stub(page, after + 1)
        assert "HINT2:" in body(page)
    else:
        page.click(NEXT)
        wait_stub(page, after + 1)
        assert "C2.1-P2-M02" in body(page)
    last = body(page).split("[stub]")[-1]
    assert last.split()[1].startswith("contract=" + TAG[teaching]) and pin_of(live, sid) == pin                 # the newest Tutor turn also saw the pinned contract
    assert not watch.events and not watch2.events, (watch.events, watch2.events)
    ctx.close()
    ctx2.close()


@pytest.mark.parametrize("config", ["C", "D"])
def test_live_v4_p3_is_non_interactive_no_question_no_hint_no_reply_needed(browser, live, config):
    ctx, page, watch, sid = operator_launch(browser, live, config, pedagogy="P3")
    begin(page)
    for _ in range(3):
        assert f"contract={TAG['V4']}" in body(page)
        assert "HINT" not in body(page) and "QUESTION" not in body(page)                              # P3 asks nothing and gives no hint
        page.wait_for_selector(NEXT, timeout=40000)                                                    # Next is available with NO learner reply
        before = stubs(page)
        page.wait_for_selector(NEXT, timeout=40000)
        page.click(NEXT)
        wait_stub(page, before + 1)
    shot(page, f"live_{config}_p3")
    learner = live.query("select count(*) from messages m join attempts a on a.id = m.attempt_id where a.session_id = %s and m.role = 'LEARNER'", (sid,))[0][0]
    assert learner == 0                                                                                # three moves walked, not one learner message needed or sent
    assert not watch.events, watch.events
    ctx.close()


# ================================================================================================================ assessment
def option_texts(page, qid="mcq3"):
    return page.eval_on_selector_all(f"input[name={qid}_answer]", "els => els.map(e => e.closest('label').innerText.trim().replace(/\\s+/g, ' '))")


@pytest.mark.parametrize("variant", list(VARIANTS))
@pytest.mark.parametrize("config", list(CONFIGS))
def test_live_assessment_loads_the_pinned_bank_and_renders_mcq3_correctly(browser, live, config, variant):
    teaching, bank = CONFIGS[config]
    ctx, page, watch, sid = operator_launch(browser, live, config, pedagogy="P1", mode="assessment", assessment_set="A", variant=variant)
    pin = assert_pin(live, sid, config)
    assert "Answer all four questions" in body(page)
    meta, public = live.query("select frozen_metadata_snapshot, frozen_public_snapshot from assessment_instances where session_id = %s", (sid,))[0]
    want = {"C2_BANK_V1": "C2-SET-A", "C2_BANK_V2": "C2B2-SET-A"}[bank]
    assert meta["assessment_bank_version"] == bank and meta["assessment_set_id"] == want and meta["research_configuration_id"] == config
    assert meta["assessment_bank_sha256"] == pin["assessment"]["bank_sha256"] and meta["assessment_schema_version"] == pin["assessment"]["schema_version"]
    grids = page.query_selector_all(".assessment-option-grid")
    assert len(grids) == (4 if bank == "C2_BANK_V2" else 0)
    if bank == "C2_BANK_V2":
        rendered = sorted(re.sub(r"^[A-D]\.\s*", "", t) for t in option_texts(page))
        expected = sorted(re.sub(r"\s*/\s*", " ", o["text"]) for o in public["mcqs"][2]["options"])
        assert [re.sub(r"\s+", "", r) for r in rendered] == sorted(re.sub(r"\s+", "", e) for e in expected)
        metrics = page.evaluate("""() => [...document.querySelectorAll('.assessment-option-grid')].map(g => { const r = g.getBoundingClientRect(), l = g.closest('label').getBoundingClientRect();
            const rows = [...g.querySelectorAll('.assessment-option-grid-row')].map(x => Math.round(x.getBoundingClientRect().left));
            return {inView: r.left >= -1 && r.right <= innerWidth + 1, inLabel: r.right <= l.right + 1, aligned: new Set(rows).size === 1, rows: rows.length} })""")
        assert all(m["inView"] and m["inLabel"] and m["aligned"] and m["rows"] == 3 for m in metrics), metrics
    assert not page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
    before = option_texts(page)
    page.reload()
    page.wait_for_load_state("networkidle")
    assert option_texts(page) == before                                                                 # the frozen snapshot is what is shown after a reload
    shot(page, f"live_assessment_{config}_{variant}")
    if variant in ("desktop-light", "mobile360-dark"):                                                  # answer, submit, judged by the stub
        for qid in ("mcq1", "mcq2", "mcq3"):
            page.check(f"input[name={qid}_answer] >> nth=0")
        page.fill("#assessment-response", "The receiver checks every complete row and column; one flip is located at the failed intersection.")
        page.click("button:has-text('Submit assessment')")
        # the first option of each MCQ is wrong for at least one question, so the stub-judged attempt does not pass and a SECOND attempt opens
        page.wait_for_function("document.body.innerText.includes('Assessment completed') || document.body.innerText.includes('Assessment submitted')", timeout=60000)
        page.wait_for_function("document.body.innerText.includes('Begin teaching activity 2') || document.body.innerText.includes('Section 2')", timeout=60000)
        # every C2 row that has been USED (move advanced or instruction computed) is on the pinned contract.  Pristine rows of the second attempt are
        # created by the engine bound to the global default and are rebound at their first use (documented limit L-1), so they are not counted here.
        assert live.query("select count(*) from subsection_progress where session_id = %s and subsection_id like 'C2.%%' "
                          "and instructional_state->'controlled_executor'->>'contract_id' <> %s "
                          "and (instructional_state->'verified_instructional_instance' is not null "
                          "or (instructional_state->'controlled_executor'->>'move_index')::int > 0)", (sid, pin["teaching"]["contract_id"]))[0][0] == 0
        assert live.query("select count(*) from assessment_instances where session_id = %s", (sid,))[0][0] == 1
        frozen = live.query("select frozen_metadata_snapshot->>'assessment_bank_version' from assessment_instances where session_id = %s", (sid,))
        assert frozen == [(bank,)]
    assert pin_of(live, sid) == pin
    assert not watch.events, watch.events
    ctx.close()


# ========================================================================================= full real-flow: teaching -> Paas -> freeze
@pytest.mark.parametrize("config", ["D"])
def test_live_full_p3_section_then_the_real_freeze_uses_the_pinned_bank(browser, live, config):
    teaching, bank = CONFIGS[config]
    ctx, page, watch, sid = operator_launch(browser, live, config, pedagogy="P3")
    pin = assert_pin(live, sid, config)
    begin(page)
    for move in range(20):
        before = stubs(page)
        page.wait_for_selector(NEXT, timeout=60000)
        page.click(NEXT)
        if move < 19:
            wait_stub(page, before + 1)
    # Wait for the PAAS screen itself. The previous predicate matched the bare word "effort", which the section's FINAL teaching move already shows in
    # its own button label ("Continue to effort rating"), so it could be satisfied by the page BEFORE the click's htmx swap arrived (Phase 4.6, D).
    page.wait_for_function("document.body.innerText.includes('TEACHING COMPLETE') && document.body.innerText.includes('Mental effort')", timeout=60000)
    shot(page, f"live_{config}_after_section")
    rows = c2_binding(live, sid)
    assert len(rows) == 4 and {r[0] for r in rows} == {pin["teaching"]["contract_id"]}
    assert "TEACHING COMPLETE" in body(page) and "Mental effort" in body(page)                          # the real flow: teaching -> PAAS -> assessment
    page.check("input[type=radio] >> nth=4")
    page.click("button:has-text('Continue to assessment')")
    page.wait_for_function("document.body.innerText.includes('Answer all four questions')", timeout=60000)
    meta = live.query("select frozen_metadata_snapshot from assessment_instances where session_id = %s", (sid,))[0][0]
    assert meta["assessment_bank_version"] == bank and meta["assessment_set_id"].startswith("C2B2-SET-") and meta["research_configuration_id"] == config
    assert len(page.query_selector_all(".assessment-option-grid")) == 4
    assert pin_of(live, sid) == pin and not watch.events, watch.events
    ctx.close()


def test_the_audit_log_recorded_every_experimental_launch_and_its_chain_is_intact(live):
    ok, count, message = rv.verify_audit_chain(live.research_dir)
    assert ok and count >= 2, message
    lines = [json.loads(x) for x in (live.research_dir / rv.AUDIT_FILE).read_text().splitlines()]
    assert {x["outcome"] for x in lines} <= {"ACCEPTED", "SESSION_PINNED", "REJECTED"}
    assert all(x["environment"] == "development" and x["operator"]["channel"] == "master_console" for x in lines)
    assert not any("secret" in json.dumps(x).lower() for x in lines)
