"""Browser-only answer drafts for the count-driven assessment form.

Server side: the shared form carries the identifiers the draft is keyed on, only while the assessment is active, and
only for count-driven sections (the legacy form is untouched); submission still works; a rejected
submission is a 409 (which HTMX does not swap, so the browser keeps the draft). Client side: the behaviour of
static/assessment_draft.js is covered by tests/js/assessment_draft_test.js (run through node here when available).
No provider is called.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).parent))
from test_count_driven_c1_c2 import JudgeLLM, _ok, env, evaluation, frozen, full_post, launch, post   # noqa: F401
from test_c3_contract_driven import C3_FILE, bank_dir, needs_c3                                           # noqa: F401

from solo_harness.db.models import AssessmentResponse

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "src" / "solo_harness" / "static" / "assessment_draft.js"
FORM_TAG = re.compile(r'<form [^>]*hx-post="/session/actions/assessment-response"[^>]*>')


def _form_tag(html):
    tags = FORM_TAG.findall(html)
    assert len(tags) == 1
    return tags[0]


def _attr(tag, name):
    found = re.search(rf'\b{name}="([^"]*)"', tag)
    return found.group(1) if found else None


def _launch(env, section, set_id="A"):
    if section == "C3":
        env.settings.count_driven_optin_sections = "C3"
    return launch(env, section, set_id)


SECTIONS = ["C1", "C2", pytest.param("C3", marks=needs_c3)]


@pytest.mark.parametrize("section", SECTIONS)
def test_form_carries_the_session_and_assessment_ids_the_draft_is_keyed_on(env, section):
    session = _launch(env, section)
    item = frozen(env, session)
    html = env.client.get("/session").text
    tag = _form_tag(html)
    assert _attr(tag, "data-assessment-draft") == "1"
    assert _attr(tag, "data-session-id") == str(session.id)
    assert _attr(tag, "data-assessment-id") == str(item.id)
    assert f'<div id="session-main" data-session-id="{session.id}"' in html
    assert "assessment_draft.js" in html and html.count("assessment_draft.js") == 1
    # identifiers only: no answer text, option ids or private data is rendered into the attributes
    assert "data-draft" not in tag.replace("data-assessment-draft", "")


def test_two_launches_never_share_a_key(env):
    _launch(env, "C1", "A")
    first_tag = _form_tag(env.client.get("/session").text)
    _launch(env, "C1", "B")
    second_tag = _form_tag(env.client.get("/session").text)
    first = (_attr(first_tag, "data-session-id"), _attr(first_tag, "data-assessment-id"))
    second = (_attr(second_tag, "data-session-id"), _attr(second_tag, "data-assessment-id"))
    assert all(first) and all(second)
    assert first[0] != second[0] and first[1] != second[1]          # another session AND another assessment instance


@pytest.mark.parametrize("section", ["C1", "C2"])
def test_submission_still_works_and_the_draft_form_is_gone_afterwards(env, section):
    session = _launch(env, section)
    item = frozen(env, session)
    env.state.llm = JudgeLLM({"SUB1": [_ok(2)], "SUB2": [_ok(1)]})
    response = post(env, full_post(env, item))
    assert response.status_code == 200
    assert env.db.scalar(select(AssessmentResponse.id).where(AssessmentResponse.assessment_instance_id == item.id))
    html = env.client.get("/session").text
    assert "data-assessment-draft" not in html                      # nothing to restore into once submitted
    assert f'<div id="session-main" data-session-id="{session.id}"' in html   # lets the browser prune this session's stale draft


def test_a_rejected_submission_is_a_409_and_keeps_the_form_so_the_browser_keeps_the_draft(env):
    session = _launch(env, "C1")
    item = frozen(env, session)
    data = full_post(env, item)
    data.pop("mcq1_answer")
    response = post(env, data)
    assert response.status_code == 409                              # HTMX does not swap 4xx: htmx:responseError => draft kept
    assert "data-assessment-draft" in env.client.get("/session").text
    assert not env.db.scalar(select(AssessmentResponse.id).where(AssessmentResponse.assessment_instance_id == item.id))


@pytest.mark.parametrize("section", ["C3", "C4"])
def test_legacy_and_c4_forms_get_no_draft_markup_when_not_count_driven(env, section):
    # Without the count-driven opt-in, C3 and C4 render the legacy 3+1 form.
    session = launch(env, section, "A")
    html = env.client.get("/session").text
    assert "Answer all four questions" in html
    assert "data-assessment-draft" not in html


def test_session_main_marks_current_vs_earlier_sections_so_only_the_current_page_may_prune(env):
    from starlette.requests import Request
    session = _launch(env, "C2")
    current = env.client.get("/session").text
    assert f'<div id="session-main" data-session-id="{session.id}" data-current="1"' in current
    assert "data-assessment-draft" in current
    # Master-console sessions cannot open earlier sections (the server redirects them to the current one), so render the
    # real template with the view an earlier, read-only section produces: not current, and without the active assessment.
    view = env.backend.view(session.id)
    assert view["is_current"] is True and view["active_assessment_id"]
    earlier = {**view, "is_current": False, "is_read_only": True, "active_assessment_id": None, "f1_public_assessment": None,
               "count_driven": None, "phase": "SECTION_COMPLETE", "transition_summary": None}
    request = Request({"type": "http", "method": "GET", "path": "/session/sections/1", "headers": [], "query_string": b"",
                       "scheme": "http", "server": ("test", 80), "app": env.client.app})
    html = env.backend.render_main(request, session.id, view=earlier).body.decode()
    assert f'<div id="session-main" data-session-id="{session.id}" data-current="0"' in html
    assert "data-assessment-draft" not in html


def test_draft_script_is_browser_only_and_private():
    code = SCRIPT.read_text(encoding="utf-8")
    assert "sessionStorage" in code
    for forbidden in ("localStorage", "document.cookie", "fetch(", "XMLHttpRequest", "sendBeacon", "console.", "location.", "history."):
        assert forbidden not in code, forbidden
    assert "v' + VERSION" in code or "draft.v" in code            # versioned format


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_client_draft_behaviour_under_node():
    result = subprocess.run(["node", str(ROOT / "tests" / "js" / "assessment_draft_test.js")], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
