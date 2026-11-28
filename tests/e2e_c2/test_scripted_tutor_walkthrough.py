"""Phase 4.7 / Objective B: the beginner-readability protocol must be executable with a SCRIPTED, NON-MODEL Tutor.  Real app + real Chrome + disposable
PostgreSQL (same safety model as the other e2e_c2 tests) with the provider stand-in speaking the AUTHORED text of each move.  No model, no real provider."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from solo_harness.runtime import controlled_executor as ce  # noqa: E402

NEXT = "form[hx-post='/session/actions/c11-next'] button"
V4 = "EKAGRAAI_CONTROLLED_C2_V4"


def norm(text):
    return re.sub(r"\s+", " ", text).strip()


def move(mid):
    return next(m for c in ce.contract("C2", V4)["subsections"].values() for ped in c["moves_by_pedagogy"].values() for m in ped if m["id"] == mid)


def launch(browser, live, pedagogy):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    page.goto(live.base_url + "/internal/master")
    page.check("input[name=teaching_version][value=V4]")
    page.check("input[name=assessment_bank][value=C2_BANK_V2]")
    page.check("input[name=section][value=C2]")
    page.check(f"input[name=pedagogy][value={pedagogy}]")
    page.check("input[name=mode][value=teaching]")
    page.click("button:has-text('Launch')")
    page.wait_for_url("**/session")
    page.wait_for_load_state("networkidle")
    return ctx, page, str(live.query("select id from sessions order by created_at desc limit 1")[0][0])


def wait_text(page, snippet, timeout=40000):
    page.wait_for_function("s => document.body.innerText.replace(/\\s+/g,' ').includes(s)", arg=norm(snippet), timeout=timeout)


def test_p1_learner_sees_the_authored_sentences_in_order_and_nothing_is_held(browser, live_scripted):
    ctx, page, sid = launch(browser, live_scripted, "P1")
    page.click("text=Begin study")
    first = norm(move("C2.1-P1-M01")["exact_delivery"])
    wait_text(page, first[:90])
    assert first in norm(page.inner_text("body")) and "[stub]" not in page.inner_text("body")
    page.wait_for_selector(NEXT, timeout=40000)
    page.click(NEXT)
    wait_text(page, norm(move("C2.1-P1-M02")["exact_delivery"])[:90])
    rows = live_scripted.query("select status, error_class from llm_calls where session_id = %s and purpose = 'TUTOR'", (sid,))
    assert rows and all(status == "SUCCEEDED" and err is None for status, err in rows)          # authored text passes the runtime validator even in enforce mode: no hold
    ctx.close()


def test_p2_learner_sees_the_authored_question_then_the_authored_hint(browser, live_scripted):
    ctx, page, sid = launch(browser, live_scripted, "P2")
    page.click("text=Begin study")
    question = re.search(r"Ask(?: ONCE)?\s*:\s*[“\"']?(.*?)[”\"']?\s*(?=Hint|Follow through|Fallback|$)", move("C2.1-P2-M01")["exact_delivery"], re.S).group(1).strip()
    wait_text(page, question[:80])
    page.fill("#learner-text", "I am not sure")
    page.click("button:has-text('Send')")
    hint1 = move("C2.1-P2-M01")["hint_ladder"]["levels"][0]["text"]
    wait_text(page, hint1[:60])
    assert page.query_selector(".controlled-c11-visual, figure.pg-figure") is not None           # the visual accompanies the scripted move
    rows = live_scripted.query("select status, error_class from llm_calls where session_id = %s and purpose = 'TUTOR'", (sid,))
    assert rows and all(status == "SUCCEEDED" and err is None for status, err in rows)
    ctx.close()
