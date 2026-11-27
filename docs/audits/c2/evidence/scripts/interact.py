import sys, json
sys.path.insert(0, "/Users/arghjain/Desktop/ILGC MAIN PROJECT/Code/ekagra-c1-phase4/tests/e2e")
from c1_e2e_support import ui
from playwright.sync_api import sync_playwright
BASE="http://127.0.0.1:8790"; R={}
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome",headless=True); ctx=b.new_context(viewport={"width":1280,"height":900}); page=ctx.new_page()
    errs=[]; page.on("pageerror",lambda e: errs.append(str(e)[:150]))
    page.goto(BASE+"/internal/master"); page.check("input[name=section][value=C2]"); page.check("input[name=pedagogy][value=P2]"); page.check("input[name=mode][value=teaching]")
    page.click("button[type=submit]"); page.wait_for_url("**/session"); page.wait_for_load_state("networkidle"); ui.begin(page)
    n0=ui.tutor_count(page); page.reload(); page.wait_for_load_state("networkidle")
    R["reload_at_question_keeps_transcript"]=ui.tutor_count(page)==n0
    R["composer_present_at_question"]=page.query_selector(ui.COMPOSER) is not None and page.query_selector(ui.NEXT) is None
    # empty answer
    page.fill(ui.COMPOSER,""); sendbtn=page.query_selector(ui.SEND); R["send_disabled_or_blocked_when_empty"]=(sendbtn.is_disabled() if sendbtn else None)
    ui.send(page,"I think it fails because the count is odd.")
    page.reload(); page.wait_for_load_state("networkidle")
    R["reload_after_answer_has_next"]=page.query_selector(ui.NEXT) is not None; R["learner_msg_persisted"]="count is odd" in ui.body(page)
    # post-approval doubt before Next
    before=ui.tutor_count(page); page.fill(ui.COMPOSER,"Why can't it tell me which bit changed?"); page.click(ui.SEND); page.wait_for_timeout(5000)
    R["doubt_gets_reply"]=ui.tutor_count(page)>before; R["next_after_doubt"]=page.query_selector(ui.NEXT) is not None
    # double click Next
    c=ui.tutor_count(page); page.wait_for_selector(ui.NEXT,timeout=60000); page.dblclick(ui.NEXT); page.wait_for_timeout(5000)
    R["double_click_next_adds_exactly_one_tutor_msg"]=ui.tutor_count(page)-c
    # sidebar: section 1 (skipped) / section 2 / locked 3
    links=page.evaluate("()=>[...document.querySelectorAll('.section-link')].map(e=>({t:e.innerText.trim().replace(/\\n/g,' '),cls:e.className,tag:e.tagName,aria:e.getAttribute('aria-disabled')}))")
    R["sections"]=links; R["pageerrors"]=errs
    # rapid typing & very long answer
    page.wait_for_timeout(500)
    b.close()
print(json.dumps(R,indent=1))
