import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE="http://127.0.0.1:8790"; out=Path(sys.argv[1]); out.mkdir(exist_ok=True)
bank=json.load(open("/Users/arghjain/Desktop/ILGC MAIN PROJECT/Code/ekagra-c1-console/studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json"))
res={}
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome",headless=True)
    for sid in "ABC":
        ctx=b.new_context(viewport={"width":1280,"height":900}); page=ctx.new_page(); errs=[]
        page.on("console",lambda m,e=errs: e.append(m.text[:160]) if m.type=="error" else None)
        page.goto(BASE+"/internal/master"); page.check("input[name=section][value=C2]"); page.check("input[name=pedagogy][value=P1]"); page.check("input[name=mode][value=assessment]")
        page.select_option("#assessment-set", sid); page.click("button[type=submit]"); page.wait_for_url("**/session"); page.wait_for_load_state("networkidle")
        txt=page.inner_text("body"); page.screenshot(path=str(out/f"set{sid}_page.png"),full_page=True)
        res[sid]={"has_grid_notation":"1110" in txt or "1100" in txt or "0100" in txt,"len":len(txt),"errs":errs[:2]}
        key={m["id"]:m["correct_option_id"] for m in bank["sets"][sid]["private"]["mcqs"]}
        form=page.query_selector("form[hx-post='/session/actions/assessment-response']")
        res[sid]["form"]=form is not None
        # answer all three correctly (radio inputs), write a strong subjective answer, submit
        radios=page.query_selector_all("form[hx-post='/session/actions/assessment-response'] input[type=radio]")
        res[sid]["radio_count"]=len(radios); res[sid]["radio_names"]=sorted({r.get_attribute("name") for r in radios})
        ans_text={m["id"]:m["correct_answer"] for m in bank["sets"][sid]["private"]["mcqs"]}
        shown=[]
        for r in radios:
            qid=r.get_attribute("name").split("_")[0].upper()
            label=page.evaluate("e=>e.closest('label')?e.closest('label').innerText:e.parentElement.innerText",r).strip()
            shown.append((qid,r.get_attribute("value"),label[:60]))
            if ans_text[qid] in label: r.check()
        res[sid]["displayed_options_Q1"]=[x for x in shown if x[0]=="MCQ1"]
        ta=page.query_selector("form[hx-post='/session/actions/assessment-response'] textarea"); res[sid]["textarea"]=ta is not None
        if ta:
            ta.fill("Same row: row passes, both columns fail. Same column: column passes, both rows fail. Different: both rows and columns fail. All detected, but detection does not guarantee unique correction.")
            page.screenshot(path=str(out/f"set{sid}_filled.png"),full_page=True)
            page.click("form[hx-post='/session/actions/assessment-response'] button[type=submit], form[hx-post='/session/actions/assessment-response'] button")
            page.wait_for_timeout(6000); page.wait_for_load_state("networkidle")
            after=page.inner_text("body"); res[sid]["after_submit_head"]=after[:400].replace("\n"," | ")
            page.screenshot(path=str(out/f"set{sid}_after.png"),full_page=True)
        ctx.close()
    b.close()
print(json.dumps(res,indent=1))
