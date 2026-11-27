import json, re, sys
from pathlib import Path
sys.path.insert(0, "/Users/arghjain/Desktop/ILGC MAIN PROJECT/Code/ekagra-c1-phase4/tests/e2e")
from c1_e2e_support import ui
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8790"; FIG = "figure.pg-figure"
ped, mode, out = sys.argv[1], sys.argv[2], Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
vp = {"width": 360, "height": 780} if mode == "mobile360" else ({"width": 390, "height": 844} if mode == "mobile" else {"width": 1280, "height": 900})
CHECK = """(fig)=>{const r={};const vw=innerWidth;const b=fig.getBoundingClientRect();
 r.figure_in_viewport = b.left>=-1 && b.right<=vw+1; r.page_overflow = document.documentElement.scrollWidth>document.documentElement.clientWidth;
 r.tables=[...fig.querySelectorAll('table.pg-table')].map(t=>{const cells=[...t.querySelectorAll('td.pg-cell')];const rects=cells.map(c=>c.getBoundingClientRect());
   const w=rects.map(x=>Math.round(x.width)); let overlap=0; for(let i=0;i<rects.length;i++)for(let j=i+1;j<rects.length;j++){const a=rects[i],c=rects[j]; if(a.left<c.right-1&&c.left<a.right-1&&a.top<c.bottom-1&&c.top<a.bottom-1)overlap++}
   const rows=[...t.querySelectorAll('tbody tr')].map(tr=>[...tr.querySelectorAll('td.pg-cell')].map(c=>Math.round(c.getBoundingClientRect().top)));
   const rowAligned=rows.every(r=>r.every(v=>Math.abs(v-r[0])<=1));
   const heads=[...t.querySelectorAll('thead th.pg-head:not(.is-check)')].map(h=>{const x=h.getBoundingClientRect();return Math.round(x.left+x.width/2)});
   const first=[...t.querySelectorAll('tbody tr')][0]; const colx=first?[...first.querySelectorAll('td.pg-cell')].map(c=>{const x=c.getBoundingClientRect();return Math.round(x.left+x.width/2)}):[];
   const colAligned=colx.length>0&&colx.every((v,i)=>Math.abs(v-heads[i])<=2);
   const scroller=t.closest('.pg-scroll'); return {cells:cells.length,uniform:new Set(w).size===1,overlap,rowAligned,colAligned,clipped:scroller.scrollWidth>scroller.clientWidth+1}});
 r.frames=[...fig.querySelectorAll('ol.pg-frame')].map(f=>{const rects=[...f.children].map(c=>c.getBoundingClientRect());let overlap=0;for(let i=0;i<rects.length;i++)for(let j=i+1;j<rects.length;j++){const a=rects[i],c=rects[j];if(a.left<c.right-1&&c.left<a.right-1&&a.top<c.bottom-1&&c.top<a.bottom-1)overlap++}return {cells:rects.length,overlap}});
 r.avail=[...fig.querySelectorAll('.pg-scroll')].map(x=>[x.clientWidth,x.scrollWidth]); r.flags=[...new Set([...fig.querySelectorAll('.pg-cell')].flatMap(c=>[...c.classList].filter(k=>/^is-/.test(k))))];
 r.text=fig.innerText; r.stage=fig.getAttribute('data-visual-stage'); r.mode=fig.getAttribute('data-visual-mode'); return r}"""
log = {"moves": [], "console": [], "pageerrors": []}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True); ctx = b.new_context(viewport=vp); page = ctx.new_page()
    page.on("console", lambda m: log["console"].append(m.text[:160]) if m.type == "error" and "favicon" not in m.text and "404" not in m.text else None)
    page.on("pageerror", lambda e: log["pageerrors"].append(str(e)[:160]))
    page.goto(BASE + "/internal/master"); page.check("input[name=section][value=C2]"); page.check(f"input[name=pedagogy][value={ped}]"); page.check("input[name=mode][value=teaching]")
    page.click("button[type=submit]"); page.wait_for_url("**/session"); page.wait_for_load_state("networkidle")
    if mode == "dark": page.evaluate("document.documentElement.setAttribute('data-theme','dark')")
    ui.begin(page)
    for n in range(1, 25):
        page.wait_for_timeout(500)
        mid = (re.findall(r"C2\.\d-P\d-M\d\d", page.content()) or [None])[-1]
        figs = page.query_selector_all(FIG); rec = {"n": n, "move": mid, "figures_on_page": len(figs)}
        if figs:
            fig = figs[-1]; fig.scroll_into_view_if_needed(); page.wait_for_timeout(150)
            rec["first"] = fig.evaluate(CHECK); fig.screenshot(path=str(out / f"m{n:02d}_{mid}_a.png"))
        if page.query_selector(ui.NEXT) is None:
            ui.send(page, "I think the failed row and column both matter here."); page.wait_for_timeout(600)
            figs = page.query_selector_all(FIG)
            if figs:
                fig = figs[-1]; fig.scroll_into_view_if_needed(); page.wait_for_timeout(150); rec["after"] = fig.evaluate(CHECK); fig.screenshot(path=str(out / f"m{n:02d}_{mid}_b.png"))
        label = ui.click_next(page); rec["next"] = label; log["moves"].append(rec)
        if label == ui.EFFORT_LABEL: break
    b.close()
(out / "walk.json").write_text(json.dumps(log, indent=1, ensure_ascii=False))
bad = []
for m in log["moves"]:
    for k in ("first", "after"):
        r = m.get(k)
        if not r: continue
        if not r["figure_in_viewport"] or r["page_overflow"]: bad.append((m["move"], k, "overflow"))
        for t in r["tables"]:
            if not (t["uniform"] and t["overlap"] == 0 and t["rowAligned"] and t["colAligned"] and not t["clipped"]): bad.append((m["move"], k, "table", t))
        for f in r["frames"]:
            if f["overlap"]: bad.append((m["move"], k, "frame overlap"))
print(ped, mode, "moves:", len(log["moves"]), "| with figure:", sum(1 for m in log["moves"] if m.get("first")), "| layout problems:", len(bad), bad[:3], "| console:", log["console"][:2], "| pageerrors:", log["pageerrors"][:2])
