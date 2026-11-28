"""C2 Phase 2: markup of the shared 2-D parity visual, rendered through the real Jinja templates (strict undefined)."""
import re
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from solo_harness.runtime.controlled_executor import contract, visual_descriptor

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "src/solo_harness/templates"
MOVES = {m["id"]: m for cell in contract("C2")["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t}
ENV = Environment(loader=FileSystemLoader(str(TEMPLATES)), undefined=StrictUndefined, autoescape=True)


def render(move_id, stage="complete"):
    move = {k: x for k, x in MOVES[move_id].items() if k != "exact_delivery"}
    return ENV.get_template("partials/session/controlled_c11_visual.html").render(item={"visual": visual_descriptor(move, {}, stage)})


def count(html, cls):
    return len(re.findall(r'class="[^"]*\b' + re.escape(cls) + r'\b[^"]*"', html))


def sr_text(html):
    return " ".join(re.findall(r'<span class="pg-sr">(.*?)</span>', html, re.S)).lower()


@pytest.mark.parametrize("move_id", list(MOVES))
@pytest.mark.parametrize("stage", ["prompt", "complete"])
def test_every_move_renders_the_shared_component_at_both_stages(move_id, stage):
    html = render(move_id, stage)
    assert 'class="controlled-c11-visual unified-check-visual pg-figure"' in html and f'data-visual-stage="{stage}"' in html
    assert "<script" not in html and "exact_delivery" not in html
    assert html.count("<figure") == 1 and "<figcaption>" in html


def test_complete_matrix_is_a_real_table_with_the_right_cell_counts_and_roles():
    html = render("C2.2-P1-M04")
    assert html.count("<table") == 1 and "data-pg-grid" in html
    assert count(html, "pg-cell") == 12
    assert (count(html, "pg-data"), count(html, "pg-row_parity"), count(html, "pg-col_parity"), count(html, "pg-corner")) == (6, 2, 3, 1)
    assert len(re.findall(r'<th scope="col"', html)) == 5 and len(re.findall(r'<th scope="row"', html)) == 4      # C1-C3, Row parity, Row check / R1 R2 Column parity, Column check
    assert "Column parity" in html and "Row parity" in html and "<caption" in html
    assert len(re.findall(r'class="pg-chip is-pass"', html)) == 7                                              # all seven groups pass


def test_cells_appear_in_row_major_reading_order_with_the_contract_values():
    html = render("C2.2-P1-M04")
    values = re.findall(r'<span class="pg-val">(\d)</span>', html)
    assert "".join(values) == "101001011111"                                                                  # 1010 / 0101 / 1111


def test_one_column_demo_and_data_only_grid_have_the_right_shape():
    assert count(render("C2.2-P1-M01"), "pg-cell") == 6 and "Row check" not in render("C2.2-P1-M01")
    demo = render("C2.2-P3-M03")
    assert demo.count("<table") == 2 and count(demo, "pg-cell") == 6
    assert count(render("C2.2-P1-M03"), "pg-slot") == 1                                                       # the corner is not part of the figure yet


def test_state_highlighting():
    assert count(render("C2.2-P1-M05"), "is-changed") == 1                                                    # error introduced
    m03 = render("C2.3-P1-M03")
    assert count(m03, "is-located") == 1 and count(m03, "is-changed") == 0 and "◎" in m03 and count(m03, "in-fail-col") == 3
    assert 'class="pg-chip is-fail"' in m03 and "is-fail-line" in m03
    m04 = render("C2.3-P1-M04")
    assert count(m04, "is-corrected") == 1 and count(m04, "is-located") == 1 and m04.count("<table") == 2    # before / after
    for move_id, rows, cols in (("C2.4-P1-M02", 0, 2), ("C2.4-P1-M03", 2, 0), ("C2.4-P1-M04", 2, 2)):
        html = render(move_id)
        received = html.split("Received:", 1)[1]
        assert count(received, "is-changed") == 2
        assert received.count('class="pg-chip is-fail"') == rows + cols, move_id


def test_comparison_layouts_render_both_sides():
    for move_id, panels in (("C2.2-P3-M04", 2), ("C2.1-P3-M02", 2), ("C2.4-P3-M02", 2), ("C2.4-P3-M03", 3), ("C2.3-P3-M04", 2)):
        html = render(move_id)
        assert count(html, "pg-panel") == panels and "pg-side" in html, move_id
    assert "pg-stack" in render("C2.2-P1-M04") and "pg-single" in render("C2.2-P1-M03")


def test_frame_panels_show_positions_parity_cell_and_result():
    html = render("C2.1-P1-M02")
    assert html.count("<ol") == 2 and count(html, "pg-row_parity") == 2 and "FAIL" in html and "3 ones (odd)" in html
    assert count(html, "is-changed") == 1 and "position 3" in html


# ----------------------------------------------------------------------------------------------------------- hidden answers
@pytest.mark.parametrize("move_id", ["C2.3-P2-M01", "C2.3-P2-M02", "C2.3-P2-M03", "C2.3-P2-M05"])
def test_c2_3_question_stage_markup_contains_no_answer_marker(move_id):
    html = render(move_id, "prompt")
    for marker in ("is-located", "is-changed", "is-corrected", "◎", "Δ", "data-state"):
        assert marker not in html, (move_id, marker)
    text = sr_text(html)
    for word in ("located", "changed", "corrected"):
        assert word not in text, (move_id, word)
    assert "cross at" not in html and "intersect" not in html.lower().replace("intersection", "")


def test_c2_3_correction_prompt_only_marks_the_cell_the_question_names_and_hides_the_result():
    html = render("C2.3-P2-M04", "prompt")
    assert count(html, "is-selected") == 1 and count(html, "is-corrected") == 0 and html.count("<table") == 1
    assert "given in the question" in sr_text(html) and "corrected" not in sr_text(html)


def test_pending_values_show_as_question_marks_with_accessible_text():
    html = render("C2.2-P2-M04", "prompt")
    assert len(re.findall(r'<td class="pg-cell[^"]*\bis-pending\b', html)) == 1 and 'class="pg-val">?</span>' in html
    assert html.count('class="pg-chip is-pending"') == 2                                  # the bottom-row and rightmost-column checks wait too
    assert "value hidden until you answer" in sr_text(html) and "result shown after your answer" in sr_text(html)
    assert render("C2.2-P2-M04", "complete").count('>?</span>') == 0


# ----------------------------------------------------------------------------------------------------------- accessibility
@pytest.mark.parametrize("move_id", ["C2.2-P1-M04", "C2.3-P1-M03", "C2.4-P1-M02", "C2.2-P3-M04"])
def test_tables_are_semantic_and_every_state_has_text_not_only_colour(move_id):
    html = render(move_id)
    assert "<caption" in html and '<th scope="col"' in html and '<th scope="row"' in html
    assert 'role="region" tabindex="0" aria-label=' in html                           # keyboard-scrollable, named
    text = sr_text(html)
    assert "data bit" in text and "row-parity bit" in text and "column-parity bit" in text
    for chip in re.findall(r'<span class="pg-chip[^"]*">(.*?)</span></span>', html, re.S):
        assert "pg-sr" in chip                                                        # symbol + count + hidden sentence
    for state_class, symbol in (("is-changed", "Δ"), ("is-located", "◎"), ("is-corrected", "✓")):
        if state_class in html:
            assert symbol in html


def test_chip_text_gives_ones_parity_and_verdict():
    text = sr_text(render("C2.3-P1-M02"))
    assert "row 2 check: 3 ones, odd, fail" in text and "column 3 check: 3 ones, odd, fail" in text           # V3 example: R2C3
    assert "row 1 check: 2 ones, even, pass" in text
    assert "1 ones" not in text


def test_legend_lists_only_states_that_are_used():
    assert "Δ changed bit" in render("C2.2-P1-M05") and "located" not in render("C2.2-P1-M05")
    assert "◎ located cell" in render("C2.3-P1-M03") and "corrected" not in render("C2.3-P1-M03")


# ------------------------------------------------------------------------------------- other sections / older records
def test_older_c2_descriptors_without_a_grid_model_are_rejected_not_rendered():
    # Phase 4.5 (supersedes the Phase 2 compatibility rule): the facts-driven "Checking groups" card is the source of the reported
    # stale-visual mismatch, so a C2 descriptor without the version-aware model renders nothing visible and leaves an integrity marker.
    move = {k: x for k, x in MOVES["C2.2-P1-M04"].items() if k != "exact_delivery"}
    from solo_harness.runtime.controlled_unified_prompts import _selected_facts
    legacy = {"component": "parity_grid", "mode": "complete_grid", "stage": "complete", "subsection_id": "C2.2", "fixed_cases": _selected_facts(move)}
    html = ENV.get_template("partials/session/controlled_c11_visual.html").render(item={"visual": legacy})
    assert "Checking groups" not in html and "unified-check-visual" not in html and "pg-figure" not in html
    assert 'data-visual-integrity="obsolete-c2-fallback-rejected"' in html


@pytest.mark.parametrize("section", ["C3", "C4"])
def test_c3_and_c4_visuals_are_unchanged(section):
    move = next(m for cell in contract(section)["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t if m.get("visual"))
    d = visual_descriptor({k: x for k, x in move.items() if k != "exact_delivery"}, {}, "complete")
    html = ENV.get_template("partials/session/controlled_c11_visual.html").render(item={"visual": d})
    assert "pg-figure" not in html and "unified-check-visual" in html


def test_c1_visual_markup_is_untouched():
    c1 = ENV.get_template("partials/session/controlled_c11_visual.html").render(item={"visual": {
        "component": "mapping", "mode": "m", "stage": "complete", "rule": {"Yes": 1, "No": 0}, "cases": [], "bit_sequence": "110", "answers": ["Yes", "Yes", "No"]}})
    assert "pg-figure" not in c1


def test_styles_are_emitted_once_per_page_and_only_when_a_grid_is_present():
    environment = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=True)
    environment.filters["tutor_markdown"] = lambda text: text           # stand-ins for the app's registered filters/globals
    environment.globals["asset_url"] = lambda path: "/static/" + path
    from test_v051_frontend import _view
    base = _view(phase="INTERVENTION_ACTIVE")
    def page(timeline):
        view = dict(base) if isinstance(base, dict) else base
        view = type(base)(**{**vars(base), "timeline": timeline}) if not isinstance(base, dict) else {**base, "timeline": timeline}
        return environment.get_template("partials/session_main.html").render(view=view, new_key="t", settings=None)
    move = {k: x for k, x in MOVES["C2.2-P1-M04"].items() if k != "exact_delivery"}
    d = visual_descriptor(move, {}, "complete")
    from datetime import datetime
    item = {"kind": "message", "role": "TUTOR", "content": "x", "sequence_no": 1, "timestamp": datetime(2026, 1, 1, 12, 0), "visual": d}
    with_grid = page([item, {**item, "sequence_no": 2}])
    marker = ".pg-sr{position:absolute"                                    # appears exactly once per emitted style block
    assert with_grid.count(marker) == 1 and with_grid.count('data-pg-version="c2.parity_visual.v2"') == 2     # two figures, one style block
    assert marker not in page([{**item, "visual": None}])


# ------------------------------------------------------------------------------------------------------------------ contrast
def _luminance(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _ratio(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_semantic_colours_meet_wcag_aa_contrast_in_light_and_dark():
    css = (TEMPLATES / "partials/session/parity_grid_styles.html").read_text()
    def palette(block):
        return dict(re.findall(r"--pg-([a-z-]+):(#[0-9a-fA-F]{6})", block))
    light = palette(re.search(r"\.pg-figure\{[^}]*\}", css).group(0))
    dark = palette(re.search(r":root\[data-theme=dark\] \.pg-figure\{[^}]*\}", css).group(0))
    media = palette(re.search(r"@media \(prefers-color-scheme: dark\)\{.*?\}\}", css, re.S).group(0))
    assert dark == media, "system-dark and explicit-dark palettes must match"
    page = {"light": {"panel": "#ffffff", "soft": "#f7f7f8", "ink": "#0d0d0d", "muted": "#5d5d5d"},
            "dark": {"panel": "#121212", "soft": "#1b1b1b", "ink": "#ececec", "muted": "#a6a6a6"}}
    for name, colours in (("light", light), ("dark", dark)):
        for fg, bg in (("ok", "ok-bg"), ("bad", "bad-bg"), ("chg", "chg-bg"), ("loc", "loc-bg"), ("warn", "warn-bg")):
            assert _ratio(colours[fg], colours[bg]) >= 4.5, (name, fg, _ratio(colours[fg], colours[bg]))
        for fg in ("ok", "bad", "chg", "loc"):                                             # text drawn directly on the card background
            assert _ratio(colours[fg], page[name]["panel"]) >= 4.5, (name, fg, "on panel")
        assert _ratio(page[name]["muted"], page[name]["panel"]) >= 4.5 and _ratio(page[name]["muted"], page[name]["soft"]) >= 4.0


def test_steps_and_differs_markup():
    steps = render("C2.2-P1-M04")
    assert 'class="pg-steps"' in steps and steps.count('class="pg-step-n"') == 3 and "Why the corner is 1" in steps
    differs = render("C2.2-P3-M04")
    assert count(differs, "is-differs") == 2 and "≠" in differs and "not equal: the checking bit that differs between the two cases" in sr_text(differs)
    assert "≠ (not equal to): the checking bit that differs" in differs                     # the symbol is always explained in plain language
    assert "pg-steps" not in render("C2.2-P2-M04", "prompt")                                    # nothing explained before the learner replies
