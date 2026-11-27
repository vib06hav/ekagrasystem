"""C2 Phase 1 (C2-003): the structured parts of a fixed assessment must actually be styled on the live page.

Root cause: the grid / notation / multi-line prompt rules lived only in static/css/session.css, which no template links, so
`white-space: pre-wrap` never applied and the 3x4 grid collapsed into one sentence. The earlier test checked class *names* only.
These tests check that every structural class has a rule in a stylesheet that is really delivered with the page, and that
the grid keeps its rows. Prompts without structure (all of C1) must render exactly as before.
"""
import re
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader, select_autoescape

from solo_harness.runtime.fixed_assessment import construct_fixed_assessment
from solo_harness.studies.scientific_v051 import load_scientific_v051
from solo_harness.studies.v051_native_compiler import compile_v051

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "src/solo_harness/templates"
STRUCTURAL = ("assessment-notation", "assessment-bit-grid", "assessment-arrangement", "assessment-arrangement-title",
              "assessment-arrangement-scroll", "assessment-position-table", "assessment-group-membership",
              "assessment-subjective-prompt", "assessment-subjective-text")


def _compiled():
    return compile_v051(load_scientific_v051(ROOT / "studies/networks_error_detection_parity_f1/v0.5"))


def _render(section, form_index=0):
    environment = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=select_autoescape(["html"]))
    compiled = _compiled()
    package = construct_fixed_assessment(compiled, compiled.assessment_families[section]["forms"][form_index])
    from test_v051_frontend import _view
    view = _view(phase="ASSESSMENT_ACTIVE", f1_public_assessment=package["public"])
    return environment.get_template("partials/session_main.html").render(view=view, new_key="test", settings=None), package["public"]


def _markup(html):
    """The rendered page without its <style> blocks (so assertions about markup are not satisfied by CSS text)."""
    return re.sub(r"<style>.*?</style>", "", html, flags=re.S)


def _delivered_css():
    """CSS that really reaches the page: the page's own inline styles plus the style partial the assessment includes."""
    return ((TEMPLATES / "session.html").read_text() + (TEMPLATES / "partials/session/assessment_styles.html").read_text())


@pytest.mark.parametrize("section", ["C2", "C3", "C4"])
def test_structured_assessment_delivers_its_own_styles(section):
    html, _ = _render(section)
    assert "<style>" in html and ".assessment-bit-grid" in html, "the assessment styles are not part of the rendered page"


def test_every_structural_class_has_a_rule_in_delivered_css():
    css = _delivered_css()
    missing = [c for c in STRUCTURAL if not re.search(r"\." + re.escape(c) + r"(?![\w-])[^{]*\{", css)]
    assert not missing, f"classes with no rule in any delivered stylesheet: {missing}"


def test_c2_subjective_grid_keeps_its_rows_and_cases_stay_separate():
    for index in range(3):
        html, public = _render("C2", index)
        prompt = public["subjective"]["prompt"]
        grid_rows = [r for r in prompt.split("\n\n")[1].split("\n")]
        assert len(grid_rows) == 3
        # the grid is its own monospaced <pre> containing exactly the three authored rows
        match = re.search(r'<pre class="assessment-bit-grid" aria-label="Transmitted parity grid">(.*?)</pre>', html, re.S)
        assert match and match.group(1).split("\n") == grid_rows
        assert 'class="assessment-subjective-prompt is-structured"' in html
        assert html.count('class="assessment-subjective-text"') == 3          # intro, numbered cases, final question
        assert "1. Same row:\n" not in html and "1. Same row" in html
        # numbered cases stay on separate lines in one pre-wrapped block
        case_block = re.search(r'<p class="assessment-subjective-text">(Consider three.*?)</p>', html, re.S).group(1)
        assert case_block.count("\n") == 3 and "\n1. Same row" in case_block and "\n3. Different rows" in case_block


def test_c2_mcq_grid_is_a_pre_block_and_text_is_escaped():
    html, public = _render("C2")
    markup = _markup(html)
    assert markup.count('<pre class="assessment-bit-grid"') == 2               # MCQ2's grid + the subjective prompt's grid
    assert '<pre class="assessment-bit-grid" aria-label="Received or transmitted parity grid">' in markup
    assert "<script" not in markup


@pytest.mark.parametrize("section", ["C3", "C4"])
def test_c3_c4_structured_prompts_also_render_as_blocks(section):
    html, public = _render(section)
    assert 'class="assessment-subjective-prompt is-structured"' in html
    assert "\n" in public["subjective"]["prompt"]


def test_c1_assessment_markup_is_unchanged():
    """C1 prompts have no newline: no modifier class, no block markup, and the prompt text is emitted exactly as before."""
    for index in range(3):
        html, public = _render("C1", index)
        markup = _markup(html)
        prompt = public["subjective"]["prompt"]
        assert "\n" not in prompt
        assert re.search(r'<div class="assessment-subjective-prompt">[^<]+</div>', markup)       # plain div, no modifier, no children
        assert "is-structured" not in markup and "assessment-subjective-text" not in markup and "assessment-bit-grid" not in markup
