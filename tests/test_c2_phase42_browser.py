"""C2 Phase 4.2 (Workstream E): V4 visuals, the C2_BANK_V2 MCQ3 option grids and the hint-ladder conversation in a REAL Chromium.

Method (honest scope): every page is produced by the application's real Jinja templates and carries the application's own inline CSS
(templates/session.html) plus the component stylesheets, then measured by the browser's layout engine at desktop, 390 px and 360 px in the
light and dark themes.  V4 is inactive, so no live session can be bound to it without activating it; this is therefore a component-level
browser check on real templates and real CSS, not a walk through a running session.  Skipped when no browser is installed.
No server, database or provider.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from solo_harness.runtime.controlled_executor import contract, visual_descriptor
from solo_harness.runtime.fixed_assessment import C2_BANK_V2, construct_fixed_assessment

sync_api = pytest.importorskip("playwright.sync_api")
from test_c2_visual_layout_browser import MEASURE, VARIANTS  # noqa: E402  (the Phase 2 measurement, reused unchanged)

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "src/solo_harness/templates"
V4 = "EKAGRAAI_CONTROLLED_C2_V4"
STRICT = Environment(loader=FileSystemLoader(str(TEMPLATES)), undefined=StrictUndefined, autoescape=True)
LOOSE = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=select_autoescape(["html"]))
PAGE_CSS = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", (TEMPLATES / "session.html").read_text(), re.S))
GRID_CSS = (TEMPLATES / "partials/session/parity_grid_styles.html").read_text()
V4_MOVES = [{**m, "contract_id": V4} for cell in contract("C2", V4)["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t]
SHOT_DIR = None   # set by tools/research/capture_c2_phase42_screens.py


def shell(body, theme, pad, extra_css=""):
    return (f'<!doctype html><html lang="en" data-theme="{theme}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<style>{PAGE_CSS}</style>{GRID_CSS}{extra_css}</head><body><div style=\"padding:0 {pad}px\">{body}</div></body></html>")


def visual_page(move, stage, theme, pad):
    descriptor = visual_descriptor({k: v for k, v in move.items() if k != "exact_delivery"}, {}, stage)
    figure = STRICT.get_template("partials/session/controlled_c11_visual.html").render(item={"visual": descriptor})
    return shell(f'<div class="conversation"><article class="message tutor">{figure}</article></div>', theme, pad)


def assessment_page(package, theme, pad):
    from test_v051_frontend import _view
    view = _view(phase="ASSESSMENT_ACTIVE", f1_public_assessment=package["public"])
    body = LOOSE.get_template("partials/session_main.html").render(view=view, new_key="t", settings=None)
    return shell(f'<main class="shell"><section id="session-main-host">{body}</section></main>', theme, pad)


def conversation_page(messages, theme, pad):
    from markupsafe import Markup
    macros = LOOSE.get_template("partials/session/macros.html").module
    timeline = [{"kind": "message", "role": role, "sequence_no": i, "timestamp": datetime(2026, 1, 1, 10, i, tzinfo=timezone.utc), "content": Markup(f"<p>{text}</p>")}
                for i, (role, text) in enumerate(messages, 1)]
    return shell(str(macros.timeline({"timeline": timeline})), theme, pad)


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


def open_page(browser, variant):
    viewport, theme, pad = VARIANTS[variant]
    context = browser.new_context(viewport=viewport)
    page = context.new_page()
    errors = []
    page.on("console", lambda m: errors.append(("console", m.text)) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(("pageerror", str(e))))
    return context, page, theme, pad, errors


def shot(page, name):
    if SHOT_DIR:
        SHOT_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(SHOT_DIR / f"{name}.png"), full_page=True)


# ======================================================================================================================== V4 visuals
@pytest.mark.parametrize("variant", list(VARIANTS))
def test_every_v4_visual_lays_out_cleanly_and_p3_is_non_interactive(browser, variant):
    context, page, theme, pad, errors = open_page(browser, variant)
    problems, counted = [], 0
    try:
        for move in V4_MOVES:
            for stage in (("complete", "prompt") if "-P2-" in move["id"] else ("complete",)):
                page.set_content(visual_page(move, stage, theme, pad))
                m = page.evaluate(MEASURE)
                tag, counted = f"{move['id']}/{stage}", counted + 1
                if not m["in_viewport"] or m["page_overflow"]:
                    problems.append((tag, "overflows the viewport"))
                for t in m["tables"]:
                    if t["overlap"] or not t["uniform"] or not t["rowAligned"] or not t["colAligned"] or t["clipped"]:
                        problems.append((tag, "grid", t))
                if any(m["frames"]) or any(m["compare_clipped"]) or m["tiny_text"]:
                    problems.append((tag, "frame / clipped table / tiny text"))
                if "-P3-" in move["id"] and page.locator("figure input, figure button, figure textarea, figure select, figure a[href]").count():
                    problems.append((tag, "P3 visual contains a control"))
                if stage == "prompt" and move["id"].startswith("C2.3") and (m["answer_markers"] or m["hidden_text_leak"]) and not move["id"].endswith("M04"):
                    problems.append((tag, "answer visible at question stage"))
        assert counted == 60 + 20 and not problems, problems[:6]
        assert not errors, errors[:3]
    finally:
        context.close()


@pytest.mark.parametrize("variant", ["desktop-light", "mobile360-dark"])
def test_v4_demonstration_note_is_visible_exactly_where_v4_adds_it(browser, variant):
    context, page, theme, pad, errors = open_page(browser, variant)
    try:
        for move in V4_MOVES:
            if not move["id"].startswith("C2.4"):
                continue
            for stage in (("complete", "prompt") if "-P2-" in move["id"] else ("complete",)):
                page.set_content(visual_page(move, stage, theme, pad))
                text = page.inner_text("figure")
                has = "same failed groups would also appear if R1C2 and R2C1" in text
                expected = stage == "complete" and (move["id"] in ("C2.4-P1-M04", "C2.4-P2-M04", "C2.4-P3-M03"))
                assert has == expected, (move["id"], stage, has)
        assert not errors
    finally:
        context.close()


@pytest.mark.parametrize("variant", ["desktop-light", "mobile390-dark"])
def test_2d_grid_failed_group_indicators_and_corner_cell_are_present_and_visible(browser, variant):
    context, page, theme, pad, errors = open_page(browser, variant)
    try:
        move = next(m for m in V4_MOVES if m["id"] == "C2.3-P1-M02")                     # received grid: failed row 2 and failed column 3
        page.set_content(visual_page(move, "complete", theme, pad))
        assert page.locator("figure td.pg-cell").count() >= 12
        assert page.locator("figure .is-fail, figure .is-fail-line").count() >= 2
        shot(page, f"v4_C2.3-P1-M02_{variant}")
        corner = next(m for m in V4_MOVES if m["id"] == "C2.2-P1-M04")                    # corner parity cell
        page.set_content(visual_page(corner, "complete", theme, pad))
        assert page.locator("figure .pg-corner, figure td.pg-cell.is-parity").count() >= 1
        assert page.locator("figure").bounding_box()["width"] <= VARIANTS[variant][0]["width"]
        shot(page, f"v4_C2.2-P1-M04_{variant}")
        for mid in ("C2.4-P2-M04", "C2.4-P1-M05", "C2.4-P3-M03"):
            m = next(x for x in V4_MOVES if x["id"] == mid)
            page.set_content(visual_page(m, "complete", theme, pad))
            shot(page, f"v4_{mid}_{variant}")
        assert not errors
    finally:
        context.close()


# ================================================================================================================ MCQ3 option grids
OPTION_MEASURE = """() => {
  const vw = innerWidth, num = s => { const m = s.match(/[\\d.]+/g).map(Number); return m.slice(0, 3) };
  const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4) }); return .2126 * r + .7152 * g + .0722 * b };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05) };
  const grids = [...document.querySelectorAll('.assessment-option-grid')];
  return {count: grids.length, page_overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
    grids: grids.map(g => { const r = g.getBoundingClientRect(), lab = g.closest('label').getBoundingClientRect();
      const rows = [...g.querySelectorAll('.assessment-option-grid-row')], rr = rows.map(x => x.getBoundingClientRect());
      const cs = getComputedStyle(rows[0]), bg = getComputedStyle(g).backgroundColor;
      return {in_view: r.left >= -1 && r.right <= vw + 1, in_label: r.left >= lab.left - 1 && r.right <= lab.right + 1, rows: rows.length,
        same_left: new Set(rr.map(x => Math.round(x.left))).size === 1, same_width: new Set(rr.map(x => Math.round(x.width))).size === 1,
        stacked: rr.every((x, i) => i === 0 || x.top >= rr[i - 1].bottom - 1), clipped: g.scrollWidth > g.clientWidth + 1,
        font: parseFloat(cs.fontSize), contrast: ratio(num(cs.color), num(bg))} }) } }"""


def v2_package(set_id):
    from solo_harness.studies.scientific_v051 import load_scientific_v051
    from solo_harness.studies.v051_native_compiler import compile_v051
    compiled = compile_v051(load_scientific_v051(ROOT / "studies/networks_error_detection_parity_f1/v0.5"))
    base = next(f for f in compiled.assessment_families["C2"]["forms"] if f["fixed_bank_set_id"] == set_id)
    return construct_fixed_assessment(compiled, {**base, "assessment_bank_version": C2_BANK_V2})


@pytest.fixture(scope="module")
def packages():
    return {s: v2_package(s) for s in "ABC"}


@pytest.mark.parametrize("variant", list(VARIANTS))
def test_mcq3_option_grids_are_legible_aligned_contained_and_accessible(browser, packages, variant):
    context, page, theme, pad, errors = open_page(browser, variant)
    try:
        for set_id, package in packages.items():
            page.set_content(assessment_page(package, theme, pad))
            m = page.evaluate(OPTION_MEASURE)
            assert m["count"] == 4 and not m["page_overflow"], (set_id, m["count"], m["page_overflow"])
            for g in m["grids"]:
                assert g["in_view"] and g["in_label"] and g["rows"] == 3 and g["same_left"] and g["same_width"] and g["stacked"] and not g["clipped"], (set_id, g)
                assert g["font"] >= 14 and g["contrast"] >= 4.5, (set_id, g)
            # every option is reachable by its accessible name (the label text contains its three rows)
            for option in package["public"]["mcqs"][2]["options"]:
                rows = [r.strip() for r in option["text"].split(" / ")]
                pattern = re.compile(r".*".join(re.escape(r) for r in rows))
                assert page.get_by_role("radio", name=pattern).count() == 1, (set_id, option)
            shot(page, f"assessment_mcq3_set{set_id}_{variant}")
        assert not errors, errors[:3]
    finally:
        context.close()


@pytest.mark.parametrize("variant", ["desktop-light", "mobile390-dark"])
def test_mcq3_is_usable_from_the_keyboard_and_with_the_pointer(browser, packages, variant):
    context, page, theme, pad, errors = open_page(browser, variant)
    try:
        page.set_content(assessment_page(packages["A"], theme, pad))
        radios = page.locator('input[name="mcq3_answer"]')
        assert radios.count() == 4
        radios.first.focus()
        page.keyboard.press("Space")
        assert page.evaluate("document.querySelector('input[name=mcq3_answer]:checked').value") == "A"
        page.keyboard.press("ArrowDown")
        assert page.evaluate("document.querySelector('input[name=mcq3_answer]:checked').value") == "B"
        page.locator(".assessment-option-grid").nth(3).click()                               # clicking the grid itself selects its option
        assert page.evaluate("document.querySelector('input[name=mcq3_answer]:checked').value") == "D"
        focused = page.evaluate("document.activeElement && document.activeElement.name")
        assert focused in ("mcq3_answer", None, "")
        assert not errors
    finally:
        context.close()


@pytest.mark.parametrize("variant", ["desktop-dark", "mobile360-light"])
def test_the_other_assessment_items_still_render_normally(browser, packages, variant):
    context, page, theme, pad, errors = open_page(browser, variant)
    try:
        page.set_content(assessment_page(packages["B"], theme, pad))
        assert page.locator("fieldset.mcq").count() == 3 and page.locator('input[type="radio"]').count() == 12
        assert page.locator("pre.assessment-bit-grid").count() >= 1                              # MCQ2's received grid is still a bit-grid block
        assert not page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
        assert page.locator("#assessment-response").count() == 1                                 # SUB1 textarea present
        shot(page, f"assessment_full_setB_{variant}")
        assert not errors
    finally:
        context.close()


# ============================================================================================================ hint ladder presentation
@pytest.mark.parametrize("variant", list(VARIANTS))
def test_all_44_hint_levels_present_cleanly_inside_the_real_conversation(browser, variant):
    context, page, theme, pad, errors = open_page(browser, variant)
    try:
        for move in V4_MOVES:
            ladder = move.get("hint_ladder")
            if not ladder:
                continue
            messages = [("TUTOR", "Question for this move.")]
            for level in ladder["levels"]:
                messages += [("LEARNER", "I am not sure."), ("TUTOR", level["text"])]
            page.set_content(conversation_page(messages, theme, pad))
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"), move["id"]
            assert page.locator("article.message.tutor").count() == 1 + len(ladder["levels"])
            for text in [lv["text"] for lv in ladder["levels"]]:
                box = page.locator("article.message.tutor", has_text=text).bounding_box()
                assert box and box["x"] >= -1 and box["x"] + box["width"] <= VARIANTS[variant][0]["width"] + 1, (move["id"], text)
            if move["id"] == "C2.4-P2-M05":
                shot(page, f"hints_C2.4-P2-M05_{variant}")
        assert not errors
    finally:
        context.close()
