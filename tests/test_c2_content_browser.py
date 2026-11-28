"""Real-browser content validation of ALL 60 V4 moves: the values the learner actually SEES (read back from the rendered DOM) are re-derived with the
integrity suite's independent arithmetic and compared with what the page claims (ones, PASS/FAIL chips, changed marks, failed rows/columns).
Method: the app's real Jinja templates + real inline CSS in Chrome (component level, as in Phase 4.2; V4 is inactive so no live V4 session exists
without activation).  Also checks the panel titles against the number of changed marks (the screenshot defect) and writes screenshots when SHOT_DIR is set."""
import os
import re
import sys
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/research"))
import c2_content_integrity as ci  # noqa: E402
from test_c2_phase42_browser import V4_MOVES, VARIANTS, visual_page  # noqa: E402

SHOT_DIR = Path(os.environ["C2_CONTENT_SHOTS"]) if os.environ.get("C2_CONTENT_SHOTS") else None
VALID_GRID = ci.build_2d(["101", "010"])
BASE = "101101"

EXTRACT = """() => {
  const out = {frames: [], grids: [], tables: [], titles: []};
  document.querySelectorAll('figure .pg-panel').forEach(panel => {
    const title = (panel.querySelector('.pg-title') || {}).textContent || '';
    out.titles.push(title.trim());
    const frame = panel.querySelector('ol.pg-frame');
    if (frame) {
      const cells = [...frame.querySelectorAll('li.pg-cell')];
      out.frames.push({title: title.trim(), bits: cells.map(c => ((c.querySelector('.pg-val') || {textContent: '?'}).textContent || '?').trim()).join(''),
        changed: cells.map((c, i) => c.classList.contains('is-changed') ? i + 1 : 0).filter(x => x),
        result: (panel.querySelector('.pg-result') || {}).textContent || '', resultFail: !!panel.querySelector('.pg-result.is-fail'), resultPass: !!panel.querySelector('.pg-result.is-pass')});
    }
    const table = panel.querySelector('table[data-pg-grid]');
    if (table) {
      const rows = [...table.querySelectorAll('tbody tr')];
      const vals = rows.map(r => [...r.querySelectorAll('td.pg-cell')].map(c => ((c.querySelector('.pg-val') || {textContent: '?'}).textContent || '?').trim()));
      const changed = [];
      rows.forEach((r, i) => [...r.querySelectorAll('td.pg-cell')].forEach((c, j) => { if (c.classList.contains('is-changed')) changed.push('R' + (i + 1) + 'C' + (j + 1)); }));
      const chips = [...table.querySelectorAll('.pg-chip')].map(c => ({cls: c.className, text: (c.querySelector('.pg-sr') || {}).textContent || ''}));
      out.grids.push({title: title.trim(), vals, changed, chips});
    }
  });
  return out; }"""


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch(channel="chrome")
        except Exception:
            try:
                b = p.chromium.launch()
            except Exception as exc:
                pytest.skip(f"no browser: {exc}")
        yield b
        b.close()


def check_dom(move_id, stage, dom, problems):
    for f in dom["frames"]:
        if "?" in f["bits"]:
            continue
        if not f["result"].strip():                                   # a panel that makes no pass/fail claim (the baseline): it must still be the valid even frame
            if re.search(r"valid|original|intact|sent|baseline", f["title"], re.I) and not ci.even_ok(f["bits"]):
                problems.append((move_id, stage, "baseline frame is not even-parity", f))
            continue
        m = re.search(r"(\d+) ones? \((odd|even)\)", f["result"])
        if not m or int(m.group(1)) != ci.ones(f["bits"]) or (m.group(2) == "even") != ci.even_ok(f["bits"]):
            problems.append((move_id, stage, "frame result text", f))
        if f["resultFail"] == ci.even_ok(f["bits"]) or f["resultPass"] != ci.even_ok(f["bits"]):
            problems.append((move_id, stage, "frame result colour class", f))
        if f["changed"] and set(f["changed"]) != set(ci.diff_positions(BASE, f["bits"])):
            problems.append((move_id, stage, "changed marks vs bits", f))
        w = re.match(r"(One|Two|Three) flips?", f["title"])
        if w and len(f["changed"]) != {"One": 1, "Two": 2, "Three": 3}[w.group(1)]:
            problems.append((move_id, stage, "panel title vs changed marks", f))
    for g in dom["grids"]:
        rows = ["".join(r) for r in g["vals"]]
        if len(rows) != 3 or {len(r) for r in rows} != {4} or any("?" in r for r in rows):
            continue
        fr, fc = ci.grid_failed(rows)
        for chip in g["chips"]:
            m = re.match(r"(Row|Column) (\d) check: (\d+) ones, (odd|even), (PASS|FAIL)", chip["text"])
            if not m:
                continue
            line = rows[int(m.group(2)) - 1] if m.group(1) == "Row" else "".join(r[int(m.group(2)) - 1] for r in rows)
            expected_fail = (int(m.group(2)) in fr) if m.group(1) == "Row" else (int(m.group(2)) in fc)
            if int(m.group(3)) != ci.ones(line) or (m.group(5) == "FAIL") != expected_fail or ("is-fail" in chip["cls"]) != expected_fail:
                problems.append((move_id, stage, "grid check chip", chip["text"]))
        if g["changed"]:
            diff = {f"R{i + 1}C{j + 1}" for i, r in enumerate(rows) for j, ch in enumerate(r) if ch != VALID_GRID[i][j]}
            if set(g["changed"]) != diff and "Before correction" not in g["title"]:
                problems.append((move_id, stage, "grid changed marks vs cells", {"title": g["title"], "changed": g["changed"], "diff": sorted(diff)}))


@pytest.mark.parametrize("variant", ["desktop-light", "mobile360-dark"])
def test_every_v4_move_displays_what_the_independent_arithmetic_says(browser, variant):
    viewport, scheme = VARIANTS[variant][0], VARIANTS[variant][1]
    context = browser.new_context(viewport=viewport)
    page = context.new_page()
    errors, problems, grids_read, frames_read = [], [], 0, 0
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        for move in V4_MOVES:
            for stage in ("complete", "prompt") if "-P2-" in move["id"] else ("complete",):
                page.set_content(visual_page(move, stage, scheme, VARIANTS[variant][2]))
                dom = page.evaluate(EXTRACT)
                check_dom(move["id"], stage, dom, problems)
                grids_read += len(dom["grids"])
                frames_read += len(dom["frames"])
        assert not problems, problems[:5]
        assert not errors, errors[:3]
        assert grids_read >= 70 and frames_read >= 30
    finally:
        context.close()


def test_the_corrected_c2_1_p3_m02_in_the_browser_shows_one_flip_versus_two_flips(browser):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    try:
        move = next(m for m in V4_MOVES if m["id"] == "C2.1-P3-M02")
        page.set_content(visual_page(move, "complete", "light", 40))
        dom = page.evaluate(EXTRACT)
        assert [(f["title"], f["bits"], f["changed"]) for f in dom["frames"]] == [("One flip", "100101", [3]), ("Two flips", "111111", [2, 5])]
        assert "FAIL" in dom["frames"][0]["result"] and "PASS" in dom["frames"][1]["result"]
        text = page.inner_text("figure")
        assert "alternative" not in text.lower() and "001101" not in text
    finally:
        context.close()


KEY_MOVES = ["C2.1-P3-M02", "C2.1-P1-M03", "C2.2-P1-M04", "C2.2-P3-M04", "C2.3-P1-M02", "C2.3-P1-M04", "C2.3-P3-M01", "C2.4-P1-M04", "C2.4-P3-M03", "C2.4-P1-M05"]


@pytest.mark.parametrize("variant", list(VARIANTS))
def test_key_visuals_have_no_overflow_and_are_captured(browser, variant):
    from test_c2_visual_layout_browser import MEASURE
    viewport, scheme, pad = VARIANTS[variant]
    context = browser.new_context(viewport=viewport)
    page = context.new_page()
    try:
        for mid in KEY_MOVES:
            move = next(m for m in V4_MOVES if m["id"] == mid)
            page.set_content(visual_page(move, "complete", scheme, pad))
            m = page.evaluate(MEASURE)
            assert m["in_viewport"] and not m["page_overflow"] and not any(t["clipped"] or t["overlap"] for t in m["tables"]), (mid, variant)
            if SHOT_DIR:
                SHOT_DIR.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(SHOT_DIR / f"{mid}_{variant}.png"), full_page=True)
    finally:
        context.close()
