"""C4 V2.0 learner page: four-part response box for both part delimiters ("Part 4 - " in C3, "Part 4. " in C4), the
System 1 / System 2 arrangements, draft-persistence markup, and no private data. Server-rendered markup only: this does
not exercise a browser (layout, autosize and draft restore run in JS and are covered separately)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader, select_autoescape

sys.path.insert(0, str(Path(__file__).parent))
from private_banks import NO_BANKS                                              # noqa: E402
from test_c4_contract_driven_runtime import C4_FILE, bank_dir, _launch_c4   # noqa: F401,E402  (bank_dir is a fixture)
from test_count_driven_c1_c2 import env                                       # noqa: F401,E402  (env is a fixture)
from test_v051_frontend import _view                                          # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
needs_bank = pytest.mark.skipif(not C4_FILE.is_file(), reason=NO_BANKS)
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
def _page(env, set_id):
    session, item = _launch_c4(env, set_id)
    html = re.sub(r"<style.*?</style>", "", env.client.get("/session").text, flags=re.S)
    return html, item


def _arrangements(html):
    return re.findall(r'<div class="assessment-arrangement" aria-label="([^"]+)">(.*?)</div>\s*</div>\s*</div>', html, re.S)


@needs_bank
@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_each_set_renders_guide_three_mcqs_and_the_five_part_written_question(env, set_id):
    html, item = _page(env, set_id)
    public = item.frozen_public_snapshot
    assert 'class="assessment-notation assessment-guide"' in html and "<li>Tables show the sequence as sent.</li>" in html
    assert re.findall(r'data-question-id="(\w+)" data-question-type="(\w+)"', html) == [("MCQ1", "MCQ"), ("MCQ2", "MCQ"), ("MCQ3", "MCQ"), ("SUB1", "SUBJECTIVE")]
    prompt = public["questions"][3]["prompt"]
    for head in ("Part 1. ", "Part 2. ", "Part 3. ", "Part 4. ", "(a) ", "(b) "):
        assert prompt.count(head) == 1
    body = re.sub(r"&#34;", '"', html)
    assert prompt in body                                                       # shown verbatim, line breaks kept (pre-wrap)
    assert all(attr in _textarea(html) for attr in MULTIPART)
    assert len(re.findall(r'type="radio"', html)) == 12


@needs_bank
@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_arrangements_align_labels_with_bits_and_use_the_right_system(env, set_id):
    html, item = _page(env, set_id)
    questions = item.frozen_public_snapshot["questions"]
    found = _arrangements(html)
    assert [label for label, _ in found] == ["System 1", "System 1", "System 1", "System 2"]
    for (label, block), question in zip(found, questions):
        arrangement = question["arrangement"]
        heads = re.findall(r'<th scope="col">(P\d)</th>', block)
        bits = re.findall(r"<td>([01])</td>", block)
        assert heads == arrangement["positions"] == [f"P{n}" for n in range(1, 8)]        # P8 is never shown in a table
        assert bits == [str(b) for b in arrangement["sent_sequence"]] and len(bits) == len(heads)
        assert "<caption>Sent sequence</caption>" in block
        groups = re.findall(r"<strong>(G\d)</strong> = \{ ([^}]*) \}", block)
        assert groups == [(g, ", ".join(m)) for g, m in arrangement["groups"].items()] and [g for g, _ in groups] == ["G1", "G2", "G3"]
        for name, members in groups:                                            # every group's parity holds on the sent sequence
            assert sum(int(bits[heads.index(p)]) for p in members.split(", ")) % 2 == 0, (label, name)
    assert "G4" not in "".join(block for _, block in found)                     # G4 and P8 appear only where a prompt introduces them
    g4_text = [q.get("stem") or q.get("prompt") for q in questions if "G4" in (q.get("stem") or q.get("prompt"))]
    assert [q["id"] for q in questions if "G4" in (q.get("stem") or q.get("prompt"))] == ["MCQ3", "SUB1"]
    assert all("P8" in text for text in g4_text)


@needs_bank
@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_page_carries_draft_markup_and_no_private_data(env, set_id):
    html, item = _page(env, set_id)
    form = re.search(r"<form [^>]*>", html).group(0)
    assert 'data-assessment-draft="1"' in form and f'data-assessment-id="{item.id}"' in form and "data-session-id=" in form
    bank = json.loads(C4_FILE.read_bytes())["sets"][set_id]["private"]
    for word in ("correct_option", "answer_key", "fixed_corruption_f", "accepted_part3", "accepted_part4b", "contract", "oracle",
                 "true_options", "scoring_rule", "C4-R1", "subjectives_resolved", "reference_answer", "part1_flips"):
        assert word not in html, word
    case = bank["subjectives_resolved"][0]["case"]
    sub = bank["subjectives_resolved"][0]
    for value in (json.dumps(case), json.dumps(sub.get("contract", {}))):
        assert value not in html


def test_autosize_and_draft_scripts_are_loaded_and_the_multipart_box_is_responsive():
    css = (ROOT / "src/solo_harness/static/css/session.css").read_text()
    session = (ROOT / "src/solo_harness/templates/session.html").read_text()
    assert "assessment_autosize.js" in session and "assessment_draft.js" in session
    assert "@media(max-width:600px){textarea.response-multipart" in session + css
    assert not re.search(r"(href|asset_url)[^>]*session\.css", session)                                   # that file is never loaded: the inline <style> must carry the rules
    for rule in (".assessment-arrangement{", ".assessment-position-table{", ".assessment-position-table th,.assessment-position-table td{"):
        assert rule in session and rule in css
    assert ".assessment-arrangement-scroll{max-width:100%;overflow-x:auto}" in session                    # wide tables scroll, page does not
    assert "overflow-wrap:anywhere" in session.split(".assessment-group-membership{", 1)[1].split("}", 1)[0]
    assert ".assessment-subjective-prompt{" not in session                    # C3's written-question look is deliberately left unchanged
