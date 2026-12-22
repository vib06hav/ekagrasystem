"""Multipart response markup."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader, select_autoescape

sys.path.insert(0, str(Path(__file__).parent))
from test_v051_frontend import _view                                          # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = Environment(loader=FileSystemLoader(str(ROOT / "src/solo_harness/templates")),
                       autoescape=select_autoescape(["html"])).get_template("partials/session_main.html")
MULTIPART = ('class="response-multipart"', 'data-autosize="1"', 'rows="9"', 'placeholder="Label each answer: Part 1, Part 2, Part 3, Part 4"')
SYSTEM = {"label": "System X", "positions": ["P1", "P2", "P3"], "sent_sequence": [1, 0, 1], "groups": {"G1": ["P1", "P2"]}}


def _render(prompt, arrangement=None):
    question = {"id": "SUB1", "type": "SUBJECTIVE", "prompt": prompt}
    if arrangement:
        question["arrangement"] = arrangement
    view = _view(phase="ASSESSMENT_ACTIVE", f1_public_assessment={"questions": [question], "notation": ""})
    return TEMPLATE.render(view=view, new_key="k", settings=None)


def _textarea(html):
    areas = re.findall(r"<textarea [^>]*>", html)
    assert len(areas) == 1
    return areas[0]


# ===================================================================================================== four-part trigger
@pytest.mark.parametrize("prompt", ["Part 1 - a\nPart 2 - b\nPart 3 - c\nPart 4 - d",            # C3 V1.7 delimiter
                                    "Part 1. a\nPart 2. b\nPart 3. c\nPart 4. A new group.\n(a) x\n(b) y"])  # C4 V2.0 delimiter
def test_both_part_delimiters_give_the_four_part_response_box(prompt):
    tag = _textarea(_render(prompt))
    assert all(attr in tag for attr in MULTIPART), tag
    assert 'name="sub1_response"' in tag and 'maxlength="12000"' in tag and "required" in tag


@pytest.mark.parametrize("prompt", ["Explain your answer.", "Part 4 is about x", "Part 4, then", "Part 4- x", "Part 4.5 x", "part 4. lower case"])
def test_other_prompts_keep_the_ordinary_response_box(prompt):
    tag = _textarea(_render(prompt))
    assert "response-multipart" not in tag and "data-autosize" not in tag and "placeholder" not in tag


def test_count_driven_arrangement_caption_is_sent_sequence_and_legacy_caption_is_unchanged():
    html = _render("Explain.", SYSTEM)
    assert "<caption>Sent sequence</caption>" in html and "instructor" not in html
    source = (ROOT / "src/solo_harness/templates/partials/session_main.html").read_text()
    assert source.count('assessment_arrangement(question.arrangement, "Sent sequence")') == 2          # count-driven MCQ + written
    assert "assessment_arrangement(view.f1_public_assessment.subjective.arrangement)" in source         # legacy path: default caption


# ===================================================================================================== real C4 pages
