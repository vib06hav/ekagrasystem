"""Phase 4.7 / Objective D: the zero-cost CANARY that a real-model rehearsal must pass first.  It proves, against the REAL server process, that the mode you set
in the server's environment is the mode the sessions actually ran in, and that the pinned identity is the one you chose - using only the scripted Tutor.
No model, no provider, no credential.  The point: a configuration file or a shell variable is not evidence; the EXPORT of a live session is."""
import json
import os
import re
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools" / "research")]
import c2_rehearsal_preflight as pre  # noqa: E402
import solo_harness.research_export as export  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

ADMIN_ENV = "EKAGRA_E2E_PG_ADMIN_URL"


def norm(text):
    return re.sub(r"\s+", " ", text).strip()


def run_session(browser, live, pedagogy="P2"):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    page.goto(live.base_url + "/internal/master")
    page.check("input[name=teaching_version][value=V4]")
    page.check("input[name=assessment_bank][value=C2_BANK_V2]")
    page.check("input[name=section][value=C2]")
    page.check(f"input[name=pedagogy][value={pedagogy}]")
    page.check("input[name=mode][value=teaching]")
    page.click("button:has-text('Launch')")
    page.wait_for_url("**/session")
    page.wait_for_load_state("networkidle")
    sid = str(live.query("select id from sessions order by created_at desc limit 1")[0][0])
    page.click("text=Begin study")
    page.wait_for_function("() => document.body.innerText.length > 400", timeout=40000)
    page.fill("#learner-text", "I am not sure")
    page.click("button:has-text('Send')")
    page.wait_for_function("() => document.body.innerText.includes('Think about what the receiver actually holds')", timeout=40000)
    ctx.close()
    return sid


def export_to(live, sid, tmp_path):
    url = make_url(os.environ[ADMIN_ENV]).set(database=live.db_name).render_as_string(hide_password=False)
    path = tmp_path / f"{sid}.json"
    path.write_text(json.dumps(export.build_session_export(url, uuid.UUID(sid)), default=str))
    return path


def test_server_started_in_observe_mode_is_proven_by_the_export_of_its_own_session(browser, live_scripted_observe, tmp_path):
    sid = run_session(browser, live_scripted_observe)
    path = export_to(live_scripted_observe, sid, tmp_path)
    rows, summary = pre.audit_export(path, "observe", "D", "V4", "C2_BANK_V2")
    failed = [r for r in rows if r["status"] == "FAIL"]
    assert failed == [], failed                                       # mode, coverage, pinned identity (config D = V4 + C2_BANK_V2), no hold/correction
    assert summary["dispositions"] == {"OBSERVE_ONLY": summary["validated_calls"]} and summary["validated_calls"] >= 2


def test_server_started_without_the_variable_is_enforce_and_the_audit_refuses_it_for_an_observe_rehearsal(browser, live_scripted, tmp_path):
    sid = run_session(browser, live_scripted)
    rows, _ = pre.audit_export(export_to(live_scripted, sid, tmp_path), "observe", "D", "V4", "C2_BANK_V2")
    failed = {r["check"] for r in rows if r["status"] == "FAIL"}
    assert "every call ran in mode 'observe'" in failed               # the code default is enforce: an unset variable must never pass an observe rehearsal
    rows_enforce, _ = pre.audit_export(export_to(live_scripted, sid, tmp_path), "enforce", "D", "V4", "C2_BANK_V2")
    assert [r for r in rows_enforce if r["status"] == "FAIL"] == []   # the same export is consistent with what it really was
