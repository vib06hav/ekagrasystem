"""C3 V1.7 learner-facing clarity revision: shorter introduction, rewritten MCQ stems, restructured four-part written question and a larger,
auto-growing response box. Offline; no provider is called. The mathematics and scoring are covered by test_c3_v17.py (brute-force keys,
wording-only invariants) and the R2 tests; this file checks what the learner sees and that nothing private or scoring-related leaks."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).parent))
from test_count_driven_c1_c2 import JudgeLLM, env, evaluation, frozen, full_post, launch, post   # noqa: F401  (env is a fixture)
from test_c3_v17 import PRE, V17_FILE, bank, bank_dir, needs_v17                                  # noqa: F401  (fixtures)

from solo_harness.db.models import AssessmentResponse
from solo_harness.runtime import c3_contract_judge as c3

ROOT = Path(__file__).resolve().parents[1]
BANKS = ROOT / "local-artifacts" / "assessment_banks"


def page(env, section, set_id):
    if section == "C3":
        env.settings.count_driven_optin_sections = "C3"
    launch(env, section, set_id)
    return re.sub(r"<style.*?</style>", "", env.client.get("/session").text, flags=re.S)        # markup only: the inline stylesheet legitimately names the classes


def text_of(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


# ===================================================================================================== introduction
@needs_v17
def test_the_introduction_is_much_shorter_and_keeps_only_what_the_questions_need(bank):
    new = bank["sets"]["A"]["public"]["notation"]
    assert len(new) <= 500
    if PRE.is_file():
        old = json.loads(PRE.read_bytes())["sets"]["A"]["public"]["notation"]
        assert len(new) <= 0.45 * len(old) and len(old) > 1800
    assert new.split("\n") == ["A quick guide", "", "- Each grid has 3 rows and 4 columns.", "- Cells are named by row and column. For example, R1C2 means row 1, column 2.",
                                "- A parity check passes when the number of 1s is even and fails when it is odd.", "- A flipped bit changes from 0 to 1 or from 1 to 0.",
                                "- The receiver sees the received grid and failed checks, but not the original grid."]
    assert "A quick guide -" not in new and not new.startswith("A quick guide-")
    for dropped in ("Data bits and checking bits", "Who knows what", "checking bits are", "R3C4 does this", "Transmission."):
        assert dropped not in new
    assert all(bank["sets"][sid]["public"]["notation"] == new for sid in "ABC")             # one shared guide, no per-set drift


@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_the_guide_renders_as_a_short_list_and_c1_c2_notation_is_untouched(env, bank, sid):
    html = page(env, "C3", sid)
    guide = re.search(r'<div class="assessment-notation assessment-guide">(.*?)</div>', html, re.S).group(1)
    assert "A quick guide" in guide and guide.count("<li>") == 5 and "<li>Each grid has 3 rows and 4 columns.</li>" in guide and guide.count("<ul>") == 1
    assert "Answer all 5 questions" in html and html.count("assessment-guide") >= 1


@pytest.mark.parametrize("section", ["C1", "C2"])
def test_c1_c2_notation_renders_exactly_as_before(env, section):
    other = page(env, section, "A")
    assert "assessment-guide" not in other
    assert ('<p class="assessment-notation">Bits are counted from the left.</p>' in other) == (section == "C1")      # the test C1 bank has a one-line notation, C2 has none


# ===================================================================================================== MCQs
@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_all_four_mcqs_render_with_four_options_and_the_new_wording(env, bank, sid):
    html = page(env, "C3", sid); body = text_of(html)
    for i in range(1, 5):
        assert len(re.findall(rf'<input type="radio" name="mcq{i}_answer"', html)) == 4
    assert "Based only on these failed checks, what can the receiver conclude about the flipped bits?" in body
    assert "Starting with the same sent grid, the instructor considers two separate cases:" in body and "Case 1:" in body and "Case 2:" in body
    assert "Each history below describes a possible set of flipped bits. A history is valid if applying those flips to the original grid produces exactly the failed checks shown above." in body
    assert "Which statement is supported by the evidence?" in body
    assert "The instructor tells the receiver that exactly three bits were flipped, but does not reveal which ones." in body
    for old in ("A history is a list of the bits that flipped", "Which statement about the flipped bits is justified by this evidence alone", "justified by the failed checks together with this fact"):
        assert old not in body


@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_c3_mcqs_do_not_end_with_a_multiple_choice_label_but_c1_c2_keep_theirs(env, bank, sid):
    html = page(env, "C3", sid)
    assert "(Multiple choice)" not in html and "question-kind" not in re.sub(r"<style.*?</style>", "", html, flags=re.S)
    assert len(re.findall(r'data-question-type="MCQ"', html)) == 4
    assert "Written explanation" in html


@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_the_rendered_grids_and_failed_checks_are_the_banks_for_that_set_only(env, bank, sid):
    body = text_of(page(env, "C3", sid)); pub = bank["sets"][sid]["public"]
    for mcq in pub["mcqs"]:
        assert re.search(r"[01]{4} / [01]{4} / [01]{4}", mcq["stem"]) is None or re.search(r"[01]{4} / [01]{4} / [01]{4}", mcq["stem"]).group(0) in body
    assert re.search(r"[01]{4} / [01]{4} / [01]{4}", pub["subjectives"][0]["prompt"]).group(0) in body
    for other in "ABC":
        if other != sid:
            grid = re.search(r"received grid:\n\n(.+?)\n", json.dumps(bank["sets"][other]["private"]["mcqs"][0]["oracle"]["received_grid"]) and "x") if False else None
            sub_grid = re.search(r"[01]{4} / [01]{4} / [01]{4}", bank["sets"][other]["public"]["subjectives"][0]["prompt"]).group(0)
            assert sub_grid not in body                                                       # no other set's written-question grid


@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_no_answer_key_rationale_oracle_or_scoring_text_reaches_the_page(env, bank, sid):
    html = page(env, "C3", sid)
    for secret in ("correct_option_id", "rationale", "oracle", "option_feedback", "judge_instruction", "score_anchor", "scoring_rule", "element_scoring_anchors",
                   "offline_test_fixtures", "mcq_correct_minimum", "Minimal-history trap"):
        assert secret not in html, secret
    private = bank["sets"][sid]["private"]
    assert private["mcqs"][0]["rationale"][:60] not in html and "calibration" not in html.lower()


# ===================================================================================================== written question
@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_the_written_question_shows_all_four_parts_in_order_and_one_response_box(env, bank, sid):
    html = page(env, "C3", sid); body = text_of(html)
    heads = ["Part 1 - Interpret the evidence", "Part 2 - Reason about the number of flips", "Part 3 - Consider a different situation", "Part 4 - Explain why"]
    positions = [body.index(h) for h in heads]
    assert positions == sorted(positions)
    assert "start each answer with its part label" in body
    areas = re.findall(r"<textarea [^>]*>", html); assert len(areas) == 1
    tag = areas[0]
    assert 'name="sub1_response"' in tag and 'maxlength="12000"' in tag and "required" in tag
    assert 'class="response-multipart"' in tag and 'data-autosize="1"' in tag and 'rows="9"' in tag and "Part 1, Part 2, Part 3, Part 4" in tag


@pytest.mark.parametrize("section", ["C1", "C2"])
def test_other_sections_keep_the_ordinary_response_box(env, section):
    html = page(env, section, "A")
    assert "data-autosize" not in html and "response-multipart" not in html


@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_the_prompt_keeps_every_scored_evidence_demand_without_revealing_the_mechanism_or_adding_hints(bank, sid):
    prompt = bank["sets"][sid]["public"]["subjectives"][0]["prompt"]; low = prompt.lower()
    contract = bank["sets"][sid]["private"]["subjectives_resolved"][0]["contract"]
    r, c = re.search(r"Only row (R\d) and column (C\d) fail", prompt).groups()
    # E3a / E3b / E3c (Part 1), E1 (Part 2), E2 (Part 3), M and A (Part 4) each still have a direct question
    assert f"What do the failed checks {r} and {c} tell the receiver about the flipped bits?" in prompt
    assert "What information about the flipped bits remains unknown to the receiver? Name a specific cell, row or column of this grid." in prompt
    assert "What can the instructor learn by comparing the original and received grids that the receiver cannot?" in prompt
    assert "What can the receiver conclude about the number of flipped bits? Support your answer with a possible set of flipped cells that produces these failed checks" in prompt
    assert "Suppose every parity check had passed instead. What can the receiver conclude about whether any bit flipped? Give an example of a set of flipped cells that supports your answer." in prompt
    assert "What does one flipped bit do to the check of its own row and the check of its own column?" in prompt
    assert "Why can the flips you described in Part 3 leave every parity check passing, even though some bits have changed?" in prompt and "Use your own examples." in prompt
    for hint in ("cancel", "toggle", "undo", "odd number", "even number", "mechanism", "keyword", "score", "points", "at least one", "exactly one", "cannot determine", "not fixed"):
        assert hint not in low, hint                                                         # no wording that supplies a scored answer
    assert set(contract["prompt_alignment"]) == {"Part 1", "Part 2", "Part 3"}              # contract unchanged and still aligned


# ===================================================================================================== R2 compatibility / consolidated response
@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_the_r2_judge_request_carries_the_new_prompt_unchanged_and_still_validates(bank, sid):
    sub = bank["sets"][sid]["private"]["subjectives_resolved"][0]; prompt = bank["sets"][sid]["public"]["subjectives"][0]["prompt"]
    content = c3.judge_messages({}, sub, prompt, "Part 1: x")[0].content
    assert json.dumps(prompt, ensure_ascii=False)[1:-1] in content and "[R2_WORKING_PROCEDURE]" in content
    assert c3.check_item(sub["contract"], sub["case"]) == [] and sub["contract"]["scoring_rule"]["formula"] == c3.SCORING_FORMULA_R2


@needs_v17
def test_the_consolidated_response_is_stored_exactly_as_typed_in_the_single_field(env, bank):
    env.settings.count_driven_optin_sections = "C3"
    f = next(x for x in bank["sets"]["A"]["private"]["subjectives_resolved"][0]["offline_test_fixtures"] if x["id"] == "A-F03")
    session = launch(env, "C3", "A"); item = frozen(env, session)
    typed = "Part 1: " + f["response_text"] + "\nPart 2: second line"
    env.state.llm = JudgeLLM({"SUB1": [f["intended_judgment"]], "SUB2": []})
    assert post(env, full_post(env, item, extra={"sub1_response": typed})).status_code == 200
    row = env.db.scalar(select(AssessmentResponse).where(AssessmentResponse.assessment_instance_id == item.id))
    assert row.structured_response["subjective_responses"]["SUB1"] == typed and set(row.structured_response["subjective_responses"]) == {"SUB1"}


# ===================================================================================================== response box (CSS / JS)
def test_the_stylesheet_gives_the_multipart_box_a_desktop_height_of_about_200_to_240_px_and_a_mobile_rule():
    css = (ROOT / "src" / "solo_harness" / "templates" / "session.html").read_text()
    rule = re.search(r"textarea\.response-multipart\{([^}]*)\}", css).group(1)
    assert "min-height:13.5rem" in rule and "max-height:75vh" in rule and "line-height:1.65" in rule and "overflow-wrap:anywhere" in rule and "max-width:100%" in rule
    assert 13.5 * 16 == 216 and "@media(max-width:600px){textarea.response-multipart" in css           # 216 px at the default 16 px root size; responsive on small screens
    assert css.count("assessment_autosize.js") == 1


def test_the_autosize_script_is_presentation_only_and_leaves_draft_persistence_alone():
    js = (ROOT / "src" / "solo_harness" / "static" / "assessment_autosize.js").read_text()
    for forbidden in ("sessionStorage", "localStorage", "fetch(", "XMLHttpRequest", ".value =", "name ="):
        assert forbidden not in js
    assert "textarea[data-autosize]" in js and "style.height" in js
    draft = (ROOT / "src" / "solo_harness" / "static" / "assessment_draft.js")
    if draft.is_file():
        assert "autosize" not in draft.read_text()


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_autosize_behaviour_under_node():
    result = subprocess.run(["node", str(ROOT / "tests" / "js" / "assessment_autosize_test.js")], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
