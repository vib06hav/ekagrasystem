"""C2 Phase 2: layout of the shared grid in a real browser (desktop and 390 px; light and dark).

Each visual is rendered through the real Jinja templates and placed inside a page that carries the application's own inline CSS
(templates/session.html) plus the component's styles, so alignment, overlap, overflow and the no-answer rule are measured on
real layout rather than guessed from markup.  Skipped when Playwright/Chrome is unavailable.  No server, database or provider.
"""
import re
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from solo_harness.runtime.controlled_executor import contract, visual_descriptor

sync_api = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "src/solo_harness/templates"
ENV = Environment(loader=FileSystemLoader(str(TEMPLATES)), undefined=StrictUndefined, autoescape=True)
PAGE_CSS = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", (TEMPLATES / "session.html").read_text(), re.S))
GRID_CSS = (TEMPLATES / "partials/session/parity_grid_styles.html").read_text()
MOVES = [m for cell in contract("C2")["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t]
# side padding calibrated against the real page: the grid's usable width there is 280 px at a 390 px viewport and 250 px at 360 px
VARIANTS = {"desktop-light": ({"width": 1280, "height": 900}, "light", 40), "desktop-dark": ({"width": 1280, "height": 900}, "dark", 40),
            "mobile390-light": ({"width": 390, "height": 844}, "light", 13), "mobile390-dark": ({"width": 390, "height": 844}, "dark", 13),
            "mobile360-light": ({"width": 360, "height": 780}, "light", 13), "mobile360-dark": ({"width": 360, "height": 780}, "dark", 13)}

MEASURE = """() => {
  const fig = document.querySelector('figure.pg-figure'); const vw = innerWidth; const b = fig.getBoundingClientRect(); const out = {};
  out.in_viewport = b.left >= -1 && b.right <= vw + 1; out.page_overflow = document.documentElement.scrollWidth > document.documentElement.clientWidth;
  const hit = (a, c) => a.left < c.right - 1 && c.left < a.right - 1 && a.top < c.bottom - 1 && c.top < a.bottom - 1;
  out.tables = [...fig.querySelectorAll('table.pg-table')].map(t => {
    const cells = [...t.querySelectorAll('td.pg-cell')], rects = cells.map(c => c.getBoundingClientRect());
    let overlap = 0; for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) if (hit(rects[i], rects[j])) overlap++;
    const rows = [...t.querySelectorAll('tbody tr')].map(tr => [...tr.querySelectorAll('td.pg-cell')].map(c => Math.round(c.getBoundingClientRect().top)));
    const heads = [...t.querySelectorAll('thead th.pg-head:not(.is-check)')].map(h => { const x = h.getBoundingClientRect(); return x.left + x.width / 2 });
    const first = t.querySelector('tbody tr'); const cx = first ? [...first.querySelectorAll('td.pg-cell')].map(c => { const x = c.getBoundingClientRect(); return x.left + x.width / 2 }) : [];
    const sc = t.closest('.pg-scroll'); const widths = new Set(rects.map(r => Math.round(r.width)));
    const heights = new Set(rects.map(r => Math.round(r.height)));
    return {overlap, uniform: widths.size === 1 && heights.size === 1, rowAligned: rows.every(r => r.every(v => Math.abs(v - r[0]) <= 1)),
            colAligned: cx.length > 0 && cx.every((v, i) => Math.abs(v - heads[i]) <= 2), clipped: sc.scrollWidth > sc.clientWidth + 1, cells: cells.length}});
  out.frames = [...fig.querySelectorAll('ol.pg-frame')].map(f => { const r = [...f.children].map(c => c.getBoundingClientRect()); let o = 0;
    for (let i = 0; i < r.length; i++) for (let j = i + 1; j < r.length; j++) if (hit(r[i], r[j])) o++; return o});
  out.compare_clipped = [...fig.querySelectorAll('table.pg-compare')].map(t => { const s = t.closest('.pg-scroll'); return s.scrollWidth > s.clientWidth + 1 });
  out.tiny_text = [...fig.querySelectorAll('*')].filter(e => !e.classList.contains('pg-sr') && e.children.length === 0 && e.textContent.trim()
        && parseFloat(getComputedStyle(e).fontSize) < 9.5).length;
  out.answer_markers = fig.querySelectorAll('.is-located, .is-corrected, .is-changed').length;
  out.hidden_text_leak = /located|corrected/i.test(fig.innerText);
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
                pytest.skip(f"no browser available: {exc}")
        yield b
        b.close()


def _html(move, stage, theme, pad):
    descriptor = visual_descriptor({k: v for k, v in move.items() if k != "exact_delivery"}, {}, stage)
    figure = ENV.get_template("partials/session/controlled_c11_visual.html").render(item={"visual": descriptor})
    return (f'<!doctype html><html lang="en" data-theme="{theme}"><head><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<style>{PAGE_CSS}</style>{GRID_CSS}</head><body><div style=\"padding:0 {pad}px\"><div class=\"conversation\">"
            f'<article class="message tutor">{figure}</article></div></div></body></html>')


def _jobs():
    for move in MOVES:
        yield move, "complete"
        if "-P2-" in move["id"]:
            yield move, "prompt"


@pytest.mark.parametrize("variant", list(VARIANTS))
def test_every_c2_visual_lays_out_cleanly(browser, variant):
    viewport, theme, pad = VARIANTS[variant]
    page = browser.new_context(viewport=viewport).new_page()
    problems = []
    try:
        for move, stage in _jobs():
            page.set_content(_html(move, stage, theme, pad))
            m = page.evaluate(MEASURE)
            tag = f"{move['id']}/{stage}"
            if not m["in_viewport"] or m["page_overflow"]:
                problems.append((tag, "overflows the viewport"))
            for t in m["tables"]:
                if t["overlap"] or not t["uniform"] or not t["rowAligned"] or not t["colAligned"] or t["clipped"]:
                    problems.append((tag, "grid", t))
            if any(m["frames"]) or any(m["compare_clipped"]):
                problems.append((tag, "frame/table"))
            if m["tiny_text"]:
                problems.append((tag, "unreadably small text"))
            if "-P2-" in move["id"] and stage == "prompt" and move["id"].startswith("C2.3"):
                if m["answer_markers"] and not move["id"].endswith("M04"):
                    problems.append((tag, "answer marker visible at question stage"))
                if m["hidden_text_leak"]:
                    problems.append((tag, "answer wording visible at question stage"))
        assert not problems, problems[:6]
    finally:
        page.context.close()


def test_c2_3_question_stage_has_no_visible_answer_on_real_layout(browser):
    page = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
    try:
        for move_id in ("C2.3-P2-M02", "C2.3-P2-M03", "C2.3-P2-M05"):
            move = next(m for m in MOVES if m["id"] == move_id)
            page.set_content(_html(move, "prompt", "light", 40))
            m = page.evaluate(MEASURE)
            assert m["answer_markers"] == 0 and not m["hidden_text_leak"], move_id
    finally:
        page.context.close()
