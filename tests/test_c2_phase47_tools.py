"""Phase 4.7: effective-mode rule, rehearsal preflight/audit tool, materials generator and the scripted authored-text Tutor (all offline; no provider)."""
import csv
import json
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

import tests.test_unified_c1_c4_sqlite_runtime as rt
from tests.test_c2_phase45_runtime_gating import _fake
import solo_harness.research_export as export
from solo_harness.db.models import Session
from solo_harness.runtime import controlled_executor as ce
from solo_harness.runtime import tutor_claims as tc

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/research"))
import build_c2_phase47_materials as materials  # noqa: E402
import c2_rehearsal_preflight as pre  # noqa: E402
import c2_scripted_tutor_stub as scripted  # noqa: E402
import c2_rehearsal_report as report  # noqa: E402
import audit_c2_functional_exposure as exposure  # noqa: E402
import hashlib


@pytest.mark.parametrize("env,mode,valid", [
    ({}, "enforce", True), ({tc.ENV_MODE: "observe"}, "observe", True), ({tc.ENV_MODE: " Observe "}, "observe", True), ({tc.ENV_MODE: "ENFORCE"}, "enforce", True),
    ({tc.ENV_MODE: "off"}, "off", True), ({tc.ENV_MODE: "observed"}, "off", False), ({tc.ENV_MODE: ""}, "off", False)])
def test_effective_mode_rule(env, mode, valid):
    eff = tc.effective_mode(env)
    assert eff["mode"] == mode and eff["valid"] is valid


def test_unrecognised_mode_is_refused_by_preflight_not_silently_accepted(monkeypatch):
    monkeypatch.setenv(tc.ENV_MODE, "observed")
    rows, _ = pre.static("observe")
    failed = [r for r in rows if r["status"] == "FAIL"]
    assert [r["check"] for r in failed] == ["effective validation mode in THIS environment"]
    monkeypatch.setenv(tc.ENV_MODE, "observe")
    assert all(r["status"] == "PASS" for r in pre.static("observe")[0])
    monkeypatch.delenv(tc.ENV_MODE)
    assert any(r["status"] == "FAIL" for r in pre.static("observe")[0])          # the code default is enforce: an unset variable must not pass an observe rehearsal


@pytest.fixture
def db():
    d = rt._db()
    yield d
    rt._close_db(d)


def export_file(db, monkeypatch, tmp_path):
    sid = db.scalar(select(Session.id))
    engine = db.get_bind()
    monkeypatch.setattr(export, "make_engine", lambda url: engine)
    path = tmp_path / "export.json"
    path.write_text(json.dumps(export.build_session_export("sqlite://", sid), default=str))
    return path


def test_audit_export_passes_a_clean_observe_session_and_fails_a_mode_mismatch(db, monkeypatch, tmp_path):
    monkeypatch.setenv(tc.ENV_MODE, "observe")
    cls = _fake("persistent")                                                  # bad text is produced, but observe must never block it
    monkeypatch.setattr(rt, "_ScriptedLLM", cls)
    rt._run_complete_study(db, "P1")
    path = export_file(db, monkeypatch, tmp_path)
    rows, summary = pre.audit_export(path, "observe", None, None, None)
    failed = [r["check"] for r in rows if r["status"] == "FAIL"]
    assert failed == ["session is pinned to a research configuration"]          # the harness session is unpinned; everything else passes
    assert summary["dispositions"] == {"OBSERVE_ONLY": summary["validated_calls"]} and summary["blocking_claims_in_observe"] > 0
    rows, _ = pre.audit_export(path, "enforce", None, None, None)
    assert any(r["status"] == "FAIL" and "enforce" in r["check"] for r in rows)   # an export of an observe run must not pass an enforce expectation


def test_audit_export_flags_a_session_with_no_validation_record(db, monkeypatch, tmp_path):
    monkeypatch.setenv(tc.ENV_MODE, "off")
    monkeypatch.setattr(rt, "_ScriptedLLM", _fake("clean"))
    rt._run_complete_study(db, "P1")
    rows, _ = pre.audit_export(export_file(db, monkeypatch, tmp_path), "observe", None, None, None)
    assert [r["status"] for r in rows if r["check"].startswith("export has a tutor_claim_validation")] == ["FAIL"]


def test_materials_generator_produces_complete_blank_instruments(tmp_path):
    assert materials.main(["--out", str(tmp_path)]) == 0
    expert = list(csv.reader(open(tmp_path / "expert_review_per_move.csv")))
    assert len(expert) == 61 and {r[1] for r in expert[1:]} == {"C2.1", "C2.2", "C2.3", "C2.4"} and all(r[7] == "" and r[9] == "" for r in expert[1:])   # blank: no reviewer, no decision
    assert any("visual note(s) shown to learner" in r[6] for r in expert[1:])
    for slot in ("A", "B"):
        p1 = list(csv.reader(open(tmp_path / f"hint_review_pass1_blind_{slot}.csv")))
        assert len(p1) == 45 and all(r[4] == "" and r[5] == "" for r in p1[1:])                         # 44 hints, blank
        blind = " ".join(" ".join(r[:4]) for r in p1[1:]) + " ".join(p1[0])
        for leak in ("derived", "orientation", "withheld", "rationale", "level"):
            assert leak not in blind.lower()
        assert all(len(r[0]) == 6 and not r[0].startswith("H") for r in p1[1:])                         # opaque ids: no level/move information
    a_order = [r[0] for r in list(csv.reader(open(tmp_path / "hint_review_pass1_blind_A.csv")))[1:]]
    b_order = [r[0] for r in list(csv.reader(open(tmp_path / "hint_review_pass1_blind_B.csv")))[1:]]
    assert sorted(a_order) == sorted(b_order) and a_order != b_order                                    # same hints, independent orders
    key = json.loads((tmp_path / "COORDINATOR_ONLY" / "hint_review_coordinator_key.json").read_text())
    assert key["coordinator_only"] and key["levels"] == 44 and {i["opaque"] for i in key["items"]} == set(a_order)
    p2 = list(csv.reader(open(tmp_path / "hint_review_pass2_ordered.csv")))
    assert len(p2) == 45 and all(r[5] == "" for r in p2[1:])
    refs = list(csv.reader(open(tmp_path / "hint_reference_answers_for_reviewers.csv")))
    assert len(refs) == 21
    assert len(list(csv.reader(open(tmp_path / "final_decisions.csv")))) == 61
    assert len(list(csv.reader(open(tmp_path / "rehearsal_persona_bank.csv")))) == 13
    for name in ("reviewer_register.csv", "findings_log.csv"):
        assert len(list(csv.reader(open(tmp_path / name)))) == 1                   # headers only


def test_scripted_tutor_returns_authored_text_for_every_move_and_never_a_model_call():
    for cid in ce.CONTRACT_FILES["C2"]:
        spec = ce.contract("C2", cid)
        for cell in spec["subsections"].values():
            for ped in cell["moves_by_pedagogy"].values():
                for mv in ped:
                    first, ready1 = scripted.authored_turn(mv, first_guided_question_turn=True, hint_text=None, response_mode="MOVE")
                    second, ready2 = scripted.authored_turn(mv, first_guided_question_turn=False, hint_text=None, response_mode="MOVE")
                    assert first and second
                    if mv["learner_response_policy"] == "guided":
                        assert ready1 is False and ready2 is True and "Fallback" not in second and "Ask:" not in first
                    else:
                        assert ready1 is True and first == mv["exact_delivery"]
    v4 = ce.contract("C2", "EKAGRAAI_CONTROLLED_C2_V4")
    residue = {m["id"] for c in v4["subsections"].values() for m in c["moves_by_pedagogy"]["P2"] if scripted.residual_spec_phrasing(m)}
    assert {"C2.1-P2-M04", "C2.2-P2-M01", "C2.3-P2-M04", "C2.3-P2-M05"} <= residue       # documented: these scripted explanations still read like specification text


def test_rehearsal_report_lists_every_c2_tutor_call_with_blank_human_columns(db, monkeypatch, tmp_path):
    monkeypatch.setenv(tc.ENV_MODE, "observe")
    monkeypatch.setattr(rt, "_ScriptedLLM", _fake("persistent"))
    rt._run_complete_study(db, "P1")
    export_path = export_file(db, monkeypatch, tmp_path)
    out = tmp_path / "rep"
    assert report.main(["--export", str(export_path), "--out", str(out)]) == 0
    turns = list(csv.DictReader(open(out / "rehearsal_turns.csv")))
    claims = list(csv.DictReader(open(out / "rehearsal_claims.csv")))
    summary = json.loads((out / "rehearsal_summary.json").read_text())
    assert len(turns) == summary["tutor_calls_c2"] > 0 and summary["not_validated"] == 0 and summary["technical_holds"] == 0
    assert all(t["validation_mode"] == "observe" and t["disposition"] == "OBSERVE_ONLY" and t["delivered_text"] for t in turns)
    assert any(t["would_have_been_blocked_at_first_attempt"] == "True" for t in turns) and summary["would_block_turns"] > 0
    assert all(t["human_reveals_answer(Y/N)"] == "" and t["human_note"] == "" for t in turns)
    assert claims and all(c["human_validator_verdict_correct(Y/N/unclear)"] == "" for c in claims) and any(c["sentence"] for c in claims)
    assert "NOT accuracy" in summary["note"]


def test_functional_exposure_audit_matches_the_memo_and_changes_nothing(tmp_path):
    banks = [exposure.ORIGINAL, exposure.CANDIDATE]
    before = [hashlib.sha256(b.read_bytes()).hexdigest() for b in banks]
    assert exposure.main(["--out", str(tmp_path)]) == 0
    assert [hashlib.sha256(b.read_bytes()).hexdigest() for b in banks] == before
    rep = json.loads((tmp_path / "functional_exposure.json").read_text())
    def replays(bank):
        return sorted(r["item"] for r in rep["rows"] if r["bank"] == bank and r["contract"].endswith("V4") and r["set"] == "A" and r["item"].startswith("MCQ") and r["functional_reuse"].startswith("SAME_"))
    assert replays("original") == ["MCQ1", "MCQ2", "MCQ3"]                       # Set A of the original bank: all three MCQs replay a taught case
    assert replays("C2_BANK_V2") == []                                           # no MCQ of the V2 bank replays a taught case
    sub1 = [r for r in rep["rows"] if r["contract"].endswith("V4") and r["item"].startswith("SUB1") and r["functional_reuse"].startswith("SAME_")]
    assert sorted((r["bank"], r["set"], r["item"]) for r in sub1) == [("C2_BANK_V2", "C", "SUB1:Same column"), ("original", "C", "SUB1:Same column")]
