"""Research tools versus the schema 1.6 export modes: PUBLIC withholds request_body_text, FULL_PRIVATE keeps it.

The tools are scripts (not a package), so they are loaded from their paths. No providers, no database.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools" / "research"


def load(name, monkeypatch=None):
    spec = importlib.util.spec_from_file_location(f"research_tool_{name}", TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def judge_live_comparison(monkeypatch):
    # The tool imports two Judge helpers that the current runtime no longer defines (a pre-existing breakage that is
    # independent of the export schema); stub them so the export-mode guard can be tested on its own.
    import solo_harness.runtime.ai as ai
    monkeypatch.setattr(ai, "JudgeOutput", object, raising=False)
    monkeypatch.setattr(ai, "_decode_json_text", lambda text: {}, raising=False)
    return load("judge_live_comparison")


PUBLIC = {"export_schema_version": "1.6", "export_mode": "PUBLIC"}
FULL = {"export_schema_version": "1.6", "export_mode": "FULL_PRIVATE"}
LEGACY = {"export_schema_version": "1.5"}
PUBLIC_CALL = {"id": "call-1", "purpose": "JUDGE", "status": "INVALID_OUTPUT", "retry_number": 0}      # no request_body_text


def test_judge_live_comparison_rejects_a_public_export_with_an_actionable_message(judge_live_comparison):
    with pytest.raises(RuntimeError) as error:
        judge_live_comparison.require_request_body(PUBLIC, PUBLIC_CALL)
    message = str(error.value)
    assert "request_body_text" in message and "call-1" in message and "export_mode=PUBLIC" in message
    assert "--include-private-assessment-data" in message and "FULL_PRIVATE" in message
    assert "EKAGRA_PRIVATE_EXPORT_AUTHORIZED=yes" in message


def test_judge_live_comparison_names_a_legacy_export_without_a_mode(judge_live_comparison):
    with pytest.raises(RuntimeError, match="legacy"):
        judge_live_comparison.require_request_body(LEGACY, PUBLIC_CALL)


@pytest.mark.parametrize("export", [FULL, LEGACY])
def test_judge_live_comparison_accepts_exports_that_carry_the_body(judge_live_comparison, export):
    call = {**PUBLIC_CALL, "request_body_text": '{"messages": []}'}
    assert judge_live_comparison.require_request_body(export, call) == '{"messages": []}'


def test_judge_live_comparison_main_stops_with_the_message_not_a_keyerror(judge_live_comparison, tmp_path, monkeypatch):
    import asyncio
    export = {**PUBLIC, "data": {"llm_calls": [{**PUBLIC_CALL, "model": "m"}]}}
    path = tmp_path / "public.json"
    path.write_text(json.dumps(export))
    monkeypatch.setattr(sys, "argv", ["x", "--export", str(path), "--output", str(tmp_path / "out.json")])
    monkeypatch.setattr(judge_live_comparison, "get_settings", lambda: pytest.fail("must stop before settings are used"))
    with pytest.raises(RuntimeError, match="FULL_PRIVATE"):
        asyncio.run(judge_live_comparison.main())


def test_evidence_package_documents_its_requirements_and_fails_clearly(tmp_path, monkeypatch):
    tool = load("build_judge_evidence_package")
    doc = " ".join(tool.__doc__.split())
    for phrase in ("historical", "request_body_text", "FULL_PRIVATE", "not part of the repository"):
        assert phrase in doc
    args = ["x", "--output", str(tmp_path / "o"), "--test-output", str(tmp_path / "t"), "--test-command", "pytest"]
    monkeypatch.setattr(sys, "argv", args)
    monkeypatch.setattr(tool, "LIVE", tmp_path / "missing-run")
    with pytest.raises(FileNotFoundError, match="historical export"):
        tool.main()
    # a historical-path file that lacks request_body_text (what a PUBLIC 1.6 export looks like) is explained, not a KeyError
    live = tmp_path / "run"
    live.mkdir()
    calls = [{"purpose": "JUDGE", "status": "INVALID_OUTPUT", "retry_number": n} for n in range(5)]
    (live / "session_export_partial.json").write_text(json.dumps({"data": {"llm_calls": calls}}))
    monkeypatch.setattr(tool, "LIVE", live)
    with pytest.raises(RuntimeError, match="FULL_PRIVATE export is required"):
        tool.main()


def test_dossier_reads_the_export_key_assessment_evaluations_with_a_phase2_fallback():
    source = (TOOLS / "build_network_parity_review_dossier.py").read_text(encoding="utf-8")
    assert 'data.get("assessment_evaluations", data.get("phase2_evaluations", []))' in source
    assert 'data.get("phase2_evaluations", [])' not in source.replace(
        'data.get("assessment_evaluations", data.get("phase2_evaluations", []))', "")


def test_dossier_end_to_end_uses_exported_evaluations(tmp_path):
    pytest.importorskip("docx", reason="python-docx is not installed; the dossier tool cannot run")
    tool = load("build_network_parity_review_dossier")
    attempt = {"id": "a1", "assigned_at": "2026-01-01", "sequence_in_transition": 1, "transition_id": "C1", "pedagogy_id": "P1"}
    instance = {"id": "i1", "attempt_id": "a1", "frozen_public_snapshot": {}, "assessment_form_id": "C1-SET-A"}
    response = {"id": "r1", "assessment_instance_id": "i1"}
    evaluation = {"assessment_response_id": "r1", "status": "FINALIZED", "mcq_score": 5}
    data = {"session": {"id": "s1", "study_version_id": "v"}, "attempts": [attempt], "messages": [], "assessment_instances": [instance],
            "assessment_responses": [response], "assessment_evaluations": [evaluation], "llm_calls": [], "protocol_events": []}
    source = tmp_path / "e.json"
    source.write_text(json.dumps({"data": data, "data_sha256": "x"}))
    out = tmp_path / "d.docx"
    old = sys.argv
    sys.argv = ["x", str(source), str(out)]
    try:
        assert tool.main() == 0
    finally:
        sys.argv = old
    from docx import Document
    assert '"mcq_score": 5' in "\n".join(p.text for p in Document(str(out)).paragraphs)
