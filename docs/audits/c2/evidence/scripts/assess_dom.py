import sys, json
from playwright.sync_api import sync_playwright
BASE="http://127.0.0.1:8790"
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome",headless=True)
    for theme,vp in (("light",{"width":1280,"height":900}),("dark",{"width":1280,"height":900}),("mobile",{"width":390,"height":844})):
        ctx=b.new_context(viewport=vp); page=ctx.new_page()
        page.goto(BASE+"/internal/master"); page.check("input[name=section][value=C2]"); page.check("input[name=pedagogy][value=P1]"); page.check("input[name=mode][value=assessment]"); page.select_option("#assessment-set","A")
        page.click("button[type=submit]"); page.wait_for_url("**/session"); page.wait_for_load_state("networkidle")
        if theme=="dark": page.evaluate("document.documentElement.setAttribute('data-theme','dark')")
        form=page.query_selector("form[hx-post='/session/actions/assessment-response']")
        form.scroll_into_view_if_needed(); page.wait_for_timeout(300)
        form.screenshot(path=f"assess/setA_form_{theme}.png")
        if theme=="light":
            info=page.evaluate("""()=>{const out={};
              const ps=[...document.querySelectorAll('form[hx-post*=assessment] *')].filter(e=>/rightmost column/.test(e.textContent)&&e.children.length===0||/rightmost column/.test(e.innerText)&&e.tagName==='P');
              const el=ps[ps.length-1]; if(el){const cs=getComputedStyle(el); out.tag=el.tagName; out.cls=el.className; out.whiteSpace=cs.whiteSpace; out.rawHasNewlines=el.textContent.includes('\\n'); out.sample=JSON.stringify(el.textContent.slice(200,330));}
              const g=document.querySelector('form[hx-post*=assessment] .assessment-grid, form[hx-post*=assessment] pre, form[hx-post*=assessment] code'); out.gridEl=g?g.outerHTML.slice(0,200):null; return out;}""")
            print("subjective prompt element:", json.dumps(info, indent=1)[:900])
        ctx.close()
    b.close()
