import sys, json
sys.path.insert(0, "/Users/arghjain/Desktop/ILGC MAIN PROJECT/Code/ekagra-c1-phase4/tests/e2e")
from c1_e2e_support import ui
from playwright.sync_api import sync_playwright
BASE="http://127.0.0.1:8790"; FIG="figure.controlled-c11-visual"
def launch(page,section):
    page.goto(BASE+"/internal/master"); page.check(f"input[name=section][value={section}]"); page.check("input[name=pedagogy][value=P1]"); page.check("input[name=mode][value=teaching]")
    page.click("button[type=submit]"); page.wait_for_url("**/session"); page.wait_for_load_state("networkidle"); ui.begin(page)
def advance(page,n):
    for _ in range(n): ui.click_next(page)
def shot(page,name):
    page.wait_for_timeout(500); els=page.query_selector_all(FIG)
    if els: els[-1].scroll_into_view_if_needed(); els[-1].screenshot(path=f"themes/{name}.png")
import os; os.makedirs("themes",exist_ok=True)
rep={}
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome",headless=True)
    # C1 reference (light)
    ctx=b.new_context(viewport={"width":1280,"height":900}); page=ctx.new_page(); launch(page,"C1"); advance(page,1); shot(page,"C1_reference_light"); ctx.close()
    for label,vp,dark in (("dark",{"width":1280,"height":900},True),("mobile",{"width":390,"height":844},False)):
        ctx=b.new_context(viewport=vp); page=ctx.new_page(); launch(page,"C2")
        if dark: page.evaluate("document.documentElement.setAttribute('data-theme','dark')")
        advance(page,5); advance(page,3)           # now at C2.2-M04 (complete grid)
        if dark: page.evaluate("document.documentElement.setAttribute('data-theme','dark')")
        shot(page,f"C2_2_M04_{label}")
        rep[label]={"overflow_x":page.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth")}
        advance(page,1); advance(page,5); advance(page,2)  # C2.3-M03
        shot(page,f"C2_3_M03_{label}")
        ctx.close()
    b.close()
print(json.dumps(rep))
