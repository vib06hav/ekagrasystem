import json, re, sys, time
from pathlib import Path
sys.path.insert(0, "/Users/arghjain/Desktop/ILGC MAIN PROJECT/Code/ekagra-c1-phase4/tests/e2e")
from c1_e2e_support import ui
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8790"; OUT = Path(sys.argv[2]); ped = sys.argv[1]; OUT.mkdir(parents=True, exist_ok=True)
FIG = "figure.controlled-c11-visual"
def fig(page):
    es = page.query_selector_all(FIG)
    if not es: return None
    e = es[-1]
    return {"count": len(es), "mode": e.get_attribute("data-visual-mode"), "stage": e.get_attribute("data-visual-stage"), "text": e.inner_text(), "html": e.inner_html()}
def move_id(page):
    ids = re.findall(r"C2\.\d-P\d-M\d\d", page.content()); return ids[-1] if ids else None
log = {"console": [], "http_errors": [], "moves": []}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    ctx = b.new_context(viewport={"width": 1280, "height": 900}); page = ctx.new_page()
    ctx.on("response", lambda r: log["http_errors"].append((r.status, r.url[:140])) if r.status >= 400 else None)
    page.on("console", lambda m: log["console"].append((m.type, m.text[:200])) if m.type in ("error", "warning") else None)
    page.goto(BASE + "/internal/master"); page.check("input[name=section][value=C2]"); page.check(f"input[name=pedagogy][value={ped}]"); page.check("input[name=mode][value=teaching]")
    page.click("button[type=submit]"); page.wait_for_url("**/session"); page.wait_for_load_state("networkidle")
    log["overview"] = ui.body(page)[:600]
    page.screenshot(path=str(OUT / "00_overview.png"), full_page=True)
    ui.begin(page)
    for n in range(1, 25):
        page.wait_for_timeout(700)
        rec = {"n": n, "tutor_text": ui.tutor_texts(page)[-1], "move": move_id(page), "has_next": page.query_selector(ui.NEXT) is not None}
        rec["visual_first"] = fig(page)
        page.screenshot(path=str(OUT / f"m{n:02d}_a.png"), full_page=True)
        e = page.query_selector_all(FIG)
        if e: e[-1].screenshot(path=str(OUT / f"m{n:02d}_a_fig.png"))
        if not rec["has_next"]:                       # guided: learner must answer first
            ui.send(page, "I think the row and column checks both matter here.")
            page.wait_for_timeout(700)
            rec["tutor_after_answer"] = ui.tutor_texts(page)[-1]
            rec["visual_after"] = fig(page)
            page.screenshot(path=str(OUT / f"m{n:02d}_b.png"), full_page=True)
            e = page.query_selector_all(FIG)
            if e: e[-1].screenshot(path=str(OUT / f"m{n:02d}_b_fig.png"))
        label = ui.click_next(page); rec["next_label"] = label
        log["moves"].append(rec); print(ped, n, rec["move"], label, flush=True)
        if label == ui.EFFORT_LABEL: break
    log["final_body"] = ui.body(page)[:500]
    b.close()
(OUT / "walk.json").write_text(json.dumps(log, indent=1, ensure_ascii=False))
print("DONE", ped, "moves:", len(log["moves"]), "console:", len(log["console"]), "http_errors:", len(log["http_errors"]))
