"""Research export privacy boundary for count-driven C1/C2 assessments.

The default (PUBLIC) export must keep every learner response, MCQ result, per-question Judge finding, hold and retry
record, and must never contain the private snapshot (answer keys, score anchors, oracle data, contracts) or raw
assessment Judge prompts. The separate FULL_PRIVATE mode is CLI-only and needs an explicit authorization.
No real LLM calls; SQLite stands in for PostgreSQL.
"""
import io
import json
import stat
import uuid
import zipfile
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from solo_harness import cli, research_export
from solo_harness.db.models import (
    AssessmentInstance, AssessmentResponse, LLMCall, Session, StudyVersion, V04Evaluation,
)
from solo_harness.research_export import (
    ASSESSMENT_INSTANCE_EXPORTED, ASSESSMENT_INSTANCE_WITHHELD, EXPORT_MODE_FULL_PRIVATE, EXPORT_MODE_PUBLIC,
    LLM_CALL_EXPORTED_ASSESSMENT, LLM_CALL_WITHHELD_ASSESSMENT, PRIVATE_EXPORT_AUTHORIZATION_ENV,
    build_session_export, write_session_export,
)
from solo_harness.runtime.assessment_snapshot import PRIVATE_KEYS

import test_count_driven_c1_c2 as base
from test_count_driven_c1_c2 import env, frozen, full_post, launch, post  # noqa: F401  (fixtures and helpers)
from test_count_driven_c1_c2 import JudgeLLM, _ok

SENTINELS = ("PRIVSENT-ANCHOR-0", "PRIVSENT-ANCHOR-1", "PRIVSENT-ANCHOR-2", "PRIVSENT-ORACLE", "PRIVSENT-CASE",
             "PRIVSENT-INSTRUCTION")
# Structural private keys. "solo" is a public-safe metadata key (progression endpoints). "audit" is the call-audit block
# that the export keeps on purpose; its sub-keys are restricted to an allowlist (see test_audit_block_is_allowlisted).
FORBIDDEN_KEYS = {key for key in PRIVATE_KEYS if key not in ("solo", "audit")}
# Names that only ever occur in private answer-key / rubric structures; checked across the whole export.
HARD_MARKERS = {"correct_option_id", "correct_answer", "score_anchor", "oracle", "option_feedback", "subjective_resolved",
                "verified_case", "judge_instruction", "mapped_locked_subsections"}
HOLD = {"subjective_points": None, "reason": "held for review"}


@pytest.fixture
def bank_dir(tmp_path):
    """The shared synthetic bank, with distinctive text planted in every private field."""
    directory = tmp_path / "banks"
    directory.mkdir()
    for section in base.cd.SECTION_STRUCTURE:
        bank = base.make_bank(section)
        for data in bank["sets"].values():
            for n, mcq in enumerate(data["private"]["mcqs"], 1):
                mcq["oracle"] = {"n": n, "secret": "PRIVSENT-ORACLE"}
            for sub in data["private"]["subjectives_resolved"]:
                sub["case"] = {"fact": "PRIVSENT-CASE"}
                sub["contract"]["score_anchor"] = {"0": "PRIVSENT-ANCHOR-0", "1": "PRIVSENT-ANCHOR-1", "2": "PRIVSENT-ANCHOR-2"}
                sub["contract"]["judge_instruction"] = "PRIVSENT-INSTRUCTION"
        (directory / f"EKAGRAAI_{section}_ASSESSMENT_BANK_A_B_C_TEST_CONTENT_CANDIDATE.json").write_text(json.dumps(bank))
    return directory


def db_url(env):
    return f"sqlite+pysqlite:///{env.engine.url.database}"


def keys_anywhere(value, found=None):
    found = set() if found is None else found
    if isinstance(value, dict):
        for key, item in value.items():
            found.add(str(key).lower())
            keys_anywhere(item, found)
    elif isinstance(value, list):
        for item in value:
            keys_anywhere(item, found)
    return found


def assessment_linked(data):
    """Every export section that can carry assessment material."""
    return {
        "assessment_instances": data["assessment_instances"],
        "assessment_responses": data["assessment_responses"],
        "assessment_evaluations": data["assessment_evaluations"],
        "assessment_llm_calls": [c for c in data["llm_calls"] if c["assessment_instance_id"]],
    }


def scenario(env, holds=None, wrong=("MCQ2",), retry=True):
    """C1 set A: SUB1 scored 2; SUB2 held once, then (optionally) retried to a real 0."""
    session = launch(env)
    item = frozen(env, session)
    env.state.llm = JudgeLLM({"SUB1": [_ok(2)], "SUB2": [HOLD, _ok(0)] if holds is None else holds})
    post(env, full_post(env, item, wrong=wrong))
    if retry:
        env.client.post("/session/actions/retry", data={"idempotency_key": str(uuid.uuid4())})
    return session, build_session_export(db_url(env), session.id, research_data_root=env.settings.research_data_dir)


# --------------------------------------------------------------------------- what researchers must still get
def test_public_export_keeps_every_learner_response_and_identifiers(env):
    session, export = scenario(env)
    data = export["data"]
    assert export["export_mode"] == EXPORT_MODE_PUBLIC and export["contains_private_assessment_data"] is False
    response = data["assessment_responses"][0]
    assert response["structured_response"]["mcq_answers"].keys() == {f"MCQ{n}" for n in range(1, 7)}
    assert response["structured_response"]["subjective_responses"] == {
        "SUB1": "RESP-SUB1 the learner explains the reasoning.", "SUB2": "RESP-SUB2 the learner explains the reasoning."}
    assert response["submitted_at"] and response["client_action_id"] and response["response_schema_version"]
    instance = data["assessment_instances"][0]
    assert (instance["session_id"], instance["transition_id"], instance["assessment_form_id"]) == (str(session.id), "C1", "C1-SET-A")
    assert instance["attempt_id"] == data["attempts"][0]["id"] and instance["candidate_form_ids"] == ["C1-SET-A", "C1-SET-B", "C1-SET-C"]
    meta = instance["frozen_metadata_snapshot"]
    assert (meta["fixed_set_id"], meta["bank_version"], meta["bank_approved"]) == ("A", "C1_TEST_6PLUS2", False)
    assert len(meta["fixed_bank_source_hash"]) == 64
    assert instance["frozen_package_fingerprint"] and instance["frozen_schema_version"] == "v051.fixed.2"
    for stamp in ("frozen_at", "selected_at", "submitted_at"):
        assert instance[stamp], stamp
    assert instance["closed_at"] is None                                   # unchanged lifecycle: no progression


def test_public_snapshot_is_exported_unchanged_and_complete(env):
    session, export = scenario(env)
    stored = frozen(env, session)
    exported = export["data"]["assessment_instances"][0]["frozen_public_snapshot"]
    assert exported == stored.frozen_public_snapshot
    assert [q["id"] for q in exported["questions"]] == [f"MCQ{n}" for n in range(1, 7)] + ["SUB1", "SUB2"]
    assert all(len(q["options"]) == 4 for q in exported["questions"] if q["type"] == "MCQ")


def test_public_export_keeps_mcq_results_and_scores(env):
    _, export = scenario(env)
    evaluation = export["data"]["assessment_evaluations"][0]
    assert evaluation["mcq_score"] == 5 and evaluation["mcq_results"]["points"] == 5 and evaluation["mcq_results"]["possible"] == 6
    assert [(i["id"], i["correct"]) for i in evaluation["mcq_results"]["items"]] == [(f"MCQ{n}", n != 2) for n in range(1, 7)]
    assert all(i["selected_option_id"] in "ABCD" for i in evaluation["mcq_results"]["items"])
    assert evaluation["passed"] is None and evaluation["judge_findings"]["pass_fail"] == "NOT_DETERMINED"


def test_public_export_keeps_individual_subjective_findings(env):
    _, export = scenario(env)
    evaluation = export["data"]["assessment_evaluations"][0]
    items = {i["id"]: i for i in evaluation["judge_findings"]["items"]}
    assert (items["SUB1"]["status"], items["SUB1"]["points"], items["SUB1"]["reason"]) == ("SCORED", 2, "scripted 2")
    assert (items["SUB2"]["status"], items["SUB2"]["points"], items["SUB2"]["judge_attempts"]) == ("SCORED", 0, 2)
    assert evaluation["subjective_score"] == 2 and evaluation["status"] == "FINALIZED" and evaluation["finalized_at"]
    judge = {c["request_payload"]["audit"]["subjective_item_id"]: c for c in export["data"]["llm_calls"]
             if c["purpose"] == "JUDGE" and c["retry_number"] == 0 and c["error_class"] != "REVIEW_HOLD"}
    assert judge["SUB1"]["parsed_response"] == {"subjective_points": 2, "reason": "scripted 2"}


def test_review_hold_is_distinguishable_from_a_zero_score(env):
    _, held = scenario(env, retry=False)
    evaluation = held["data"]["assessment_evaluations"][0]
    items = {i["id"]: i for i in evaluation["judge_findings"]["items"]}
    assert items["SUB2"]["status"] == "REVIEW_HOLD" and items["SUB2"]["points"] is None
    assert evaluation["status"] == "REVIEW_HOLD" and evaluation["subjective_score"] is None and evaluation["finalized_at"] is None
    assert evaluation["judge_findings"]["held"] == ["SUB2"]
    hold_call = next(c for c in held["data"]["llm_calls"] if c["request_payload"]["audit"].get("subjective_item_id") == "SUB2")
    assert hold_call["error_class"] == "REVIEW_HOLD" and hold_call["parsed_response"]["subjective_points"] is None
    assert hold_call["parsed_response"]["reason"] == "held for review"


def test_a_real_zero_is_exported_as_zero_not_as_a_hold(env):
    _, export = scenario(env, holds=[_ok(0)], retry=False)
    items = {i["id"]: i for i in export["data"]["assessment_evaluations"][0]["judge_findings"]["items"]}
    assert items["SUB2"]["status"] == "SCORED" and items["SUB2"]["points"] == 0
    call = next(c for c in export["data"]["llm_calls"] if c["request_payload"]["audit"].get("subjective_item_id") == "SUB2")
    assert call["error_class"] is None and call["parsed_response"]["subjective_points"] == 0


def test_retry_history_is_reconstructable_from_the_public_export(env):
    _, export = scenario(env)
    calls = [c for c in export["data"]["llm_calls"] if c["purpose"] == "JUDGE"]
    by_question = {}
    for call in calls:
        by_question.setdefault(call["request_payload"]["audit"]["subjective_item_id"], []).append(call)
    assert [c["retry_number"] for c in by_question["SUB1"]] == [0]                 # scored question never re-judged
    first, second = sorted(by_question["SUB2"], key=lambda c: c["retry_number"])
    assert (first["retry_number"], second["retry_number"]) == (0, 1) and first["retry_group_id"] == second["retry_group_id"]
    assert (first["status"], first["error_class"], first["parsed_response"]["subjective_points"]) == ("SUCCEEDED", "REVIEW_HOLD", None)
    assert (second["status"], second["error_class"], second["parsed_response"]["subjective_points"]) == ("SUCCEEDED", None, 0)
    assert second["request_payload"]["retry_of"] == first["id"] and second["request_payload"]["retry_reason"] == "REVIEW_HOLD"
    assert first["started_at"] and first["completed_at"] and second["started_at"] >= first["started_at"]   # (SQLite stamps started_at with 1 s precision)
    assert all(c["assessment_instance_id"] == export["data"]["assessment_instances"][0]["id"] and c["attempt_id"] for c in calls)
    assert all(c["provider"] and c["model"] and c["generation_parameters"] is not None for c in calls)


# --------------------------------------------------------------------------- what must never be exported
def test_private_snapshot_and_hidden_context_are_not_exported_but_their_presence_is_recorded(env):
    session, export = scenario(env)
    row = export["data"]["assessment_instances"][0]
    for column in ASSESSMENT_INSTANCE_WITHHELD:
        assert column not in row
    stored = frozen(env, session)
    privacy = row["export_privacy"]
    assert privacy["mode"] == EXPORT_MODE_PUBLIC and privacy["frozen_private_snapshot_present"] is True
    assert privacy["withheld_columns"] == list(ASSESSMENT_INSTANCE_WITHHELD)
    assert privacy["frozen_private_snapshot_sha256"] == research_export._sha256_json(stored.frozen_private_snapshot)
    assert privacy["frozen_private_snapshot_sha256"] not in json.dumps(stored.frozen_private_snapshot)


def test_no_private_key_or_planted_secret_appears_anywhere_recursively(env):
    _, export = scenario(env)
    for name, rows in assessment_linked(export["data"]).items():
        leaked = keys_anywhere(rows) & FORBIDDEN_KEYS
        assert not leaked, f"{name} exposes private keys {sorted(leaked)}"
        dumped = json.dumps(rows, ensure_ascii=False)
        for sentinel in SENTINELS:
            assert sentinel not in dumped, f"{name} exposes {sentinel}"
    whole = json.dumps(export, ensure_ascii=False)
    for sentinel in SENTINELS:
        assert sentinel not in whole
    # hard markers must be absent from the ENTIRE export (study version, prompts, events, ...), not just assessment tables
    assert not (keys_anywhere(export["data"]) & HARD_MARKERS)
    for key in sorted(HARD_MARKERS):
        assert f'"{key}"' not in whole, key        # also as text, e.g. inside an opaque serialized blob


def test_hold_state_and_unretried_export_are_also_free_of_private_data(env):
    _, export = scenario(env, holds=[HOLD], retry=False)
    whole = json.dumps(export, ensure_ascii=False)
    assert not any(sentinel in whole for sentinel in SENTINELS)
    assert not (keys_anywhere(assessment_linked(export["data"])) & FORBIDDEN_KEYS)


def test_raw_assessment_judge_prompts_and_responses_are_excluded_but_hashed(env):
    session, export = scenario(env)
    stored = {str(c.id): c for c in env.db.scalars(select(LLMCall).where(LLMCall.assessment_instance_id.is_not(None))).all()}
    exported = assessment_linked(export["data"])["assessment_llm_calls"]
    assert len(exported) == len(stored) == 3
    for row in exported:
        for column in ("request_body_text", "compiled_prompt_text", "raw_response_text", "response_payload"):
            assert column not in row
        assert set(row["request_payload"]) <= {"audit", "retry_of", "retry_reason", "authorized_requeue", "automatic_transport_retries"}
        assert "messages" not in row["request_payload"] and "schema" not in row["request_payload"]
        call = stored[row["id"]]
        privacy = row["export_privacy"]
        assert privacy["request_body_sha256"] == research_export._sha256_text(call.request_body_text)
        assert privacy["compiled_prompt_sha256"] == research_export._sha256_text(call.compiled_prompt_text)
        assert privacy["raw_response_sha256"] == research_export._sha256_text(call.raw_response_text)
        # the prompt really did contain the rubric and the learner text: the export must not
        assert "PRIVSENT-ANCHOR-2" in call.compiled_prompt_text and "PRIVSENT-ANCHOR-2" in json.dumps(call.request_payload)
    dumped = json.dumps(exported)
    assert "RESP-SUB" not in dumped and "learner explains" not in dumped        # learner text lives in assessment_responses only


def test_study_version_row_no_longer_carries_the_authored_answer_keys(env):
    session, export = scenario(env)
    row = export["data"]["study_version"]
    stored = env.db.get(StudyVersion, session.study_version_id)
    # identity and reproducibility fields are preserved verbatim
    for field in ("id", "study_id", "content_version", "content_hash", "snapshot_hash", "snapshot_schema_version",
                  "compiler_contract_version", "created_at"):
        assert field in row, field
    assert row["content_hash"] == stored.content_hash and row["snapshot_hash"] == stored.snapshot_hash
    assert row["compiled_snapshot"]["protocol"] == stored.compiled_snapshot["protocol"]          # what reconstruct_session reads
    assert row["compiled_snapshot"]["authored"]["v051"]["prompts"] == stored.compiled_snapshot["authored"]["v051"]["prompts"]
    banks = row["compiled_snapshot"]["authored"]["v051"]["fixed_assessment_banks"]
    for section, bank in banks.items():
        for set_id, data in bank["sets"].items():
            assert data["private"]["withheld"] is True and len(data["private"]["sha256"]) == 64, (section, set_id)
            assert "public" in data                                                                # learner-visible content kept
    blob = row["canonical_authored_definition"]
    assert blob["withheld"] is True and blob["size_bytes"] > 0 and len(blob["sha256"]) == 64
    assert row["export_privacy"]["mode"] == EXPORT_MODE_PUBLIC and row["export_privacy"]["withheld"]
    assert "correct_option_id" in json.dumps(stored.compiled_snapshot)                              # the stored row itself is untouched


def test_audit_block_is_allowlisted(env):
    _, export = scenario(env)
    for call in assessment_linked(export["data"])["assessment_llm_calls"]:
        assert set(call["request_payload"]["audit"]) <= {"subjective_item_id", "count_driven", "v051_blind", "isolation"}


def test_non_assessment_calls_and_other_sections_are_unchanged(env):
    session, _ = scenario(env)
    tutor = LLMCall(session_id=session.id, attempt_id=session.current_attempt_id, assessment_instance_id=None, purpose="TUTOR",
                    status="SUCCEEDED", retry_group_id=uuid.uuid4(), retry_number=0, provider="p", model="m",
                    generation_parameters={}, request_payload={"messages": [{"role": "user", "content": "teach"}], "audit": {"k": 1}},
                    request_body_text="TUTOR-BODY", compiled_prompt_text="TUTOR-PROMPT", raw_response_text="TUTOR-RAW")
    env.db.add(tutor)
    env.db.commit()
    export = build_session_export(db_url(env), session.id)
    row = next(c for c in export["data"]["llm_calls"] if c["purpose"] == "TUTOR")
    assert (row["request_body_text"], row["compiled_prompt_text"], row["raw_response_text"]) == ("TUTOR-BODY", "TUTOR-PROMPT", "TUTOR-RAW")
    assert row["request_payload"]["messages"] == [{"role": "user", "content": "teach"}] and "export_privacy" not in row
    for section in ("session", "study_version", "attempts", "protocol_events", "paas_responses", "messages",
                    "conversation_judge_decisions", "subsection_progress", "idempotency_records", "research_artifacts"):
        assert section in export["data"], section


def test_assessment_evaluation_export_equals_the_stored_row(env):
    session, export = scenario(env)
    stored = env.db.scalar(select(V04Evaluation))
    row = export["data"]["assessment_evaluations"][0]
    assert row["mcq_results"] == stored.mcq_results and row["judge_findings"] == stored.judge_findings
    assert (row["mcq_score"], row["subjective_score"], row["passed"], row["status"]) == (
        stored.mcq_score, stored.subjective_score, stored.passed, stored.status)


# --------------------------------------------------------------------------- the allowlist cannot silently drift
def test_every_assessment_instance_and_llm_call_column_is_classified():
    instance_columns = {c.name for c in AssessmentInstance.__table__.columns}
    assert instance_columns == set(ASSESSMENT_INSTANCE_EXPORTED) | set(ASSESSMENT_INSTANCE_WITHHELD)
    assert not set(ASSESSMENT_INSTANCE_EXPORTED) & set(ASSESSMENT_INSTANCE_WITHHELD)
    call_columns = {c.name for c in LLMCall.__table__.columns}
    assert call_columns == set(LLM_CALL_EXPORTED_ASSESSMENT) | set(LLM_CALL_WITHHELD_ASSESSMENT)
    assert not set(LLM_CALL_EXPORTED_ASSESSMENT) & set(LLM_CALL_WITHHELD_ASSESSMENT)


def test_schema_version_marks_the_new_structure():
    assert research_export.EXPORT_SCHEMA_VERSION == "1.6"


def test_exporting_does_not_modify_the_database(env):
    session, _ = scenario(env)
    def snapshot():
        env.db.expire_all()
        return ([(r.status, r.mcq_score, r.subjective_score, r.passed) for r in env.db.scalars(select(V04Evaluation))],
                env.db.query(LLMCall).count(), frozen(env, session).frozen_private_snapshot)
    before = snapshot()
    build_session_export(db_url(env), session.id)
    build_session_export(db_url(env), session.id, include_private_assessment_data=True)
    assert snapshot() == before


# --------------------------------------------------------------------------- the separate, controlled private mode
def test_full_private_mode_contains_the_private_data_which_proves_the_scanner_can_see_it(env):
    session, _ = scenario(env)
    export = build_session_export(db_url(env), session.id, include_private_assessment_data=True)
    assert export["export_mode"] == EXPORT_MODE_FULL_PRIVATE and export["contains_private_assessment_data"] is True
    whole = json.dumps(export, ensure_ascii=False)
    assert all(sentinel in whole for sentinel in SENTINELS)
    assert keys_anywhere(export["data"]) & HARD_MARKERS
    assert export["data"]["study_version"]["canonical_authored_definition"] and "export_privacy" not in export["data"]["study_version"]
    assert keys_anywhere(assessment_linked(export["data"])) & FORBIDDEN_KEYS
    row = export["data"]["assessment_instances"][0]
    assert "frozen_private_snapshot" in row and row["export_privacy"]["mode"] == EXPORT_MODE_FULL_PRIVATE
    call = next(c for c in export["data"]["llm_calls"] if c["purpose"] == "JUDGE")
    assert call["request_body_text"] and call["request_payload"]["messages"]


def test_write_session_export_defaults_to_public_and_private_needs_authorization(env, tmp_path, monkeypatch):
    session, _ = scenario(env)
    monkeypatch.delenv(PRIVATE_EXPORT_AUTHORIZATION_ENV, raising=False)
    public = tmp_path / "public.json"
    write_session_export(db_url(env), session.id, public)
    text = public.read_text(encoding="utf-8")
    assert json.loads(text)["export_mode"] == EXPORT_MODE_PUBLIC and not any(s in text for s in SENTINELS)
    private = tmp_path / "private.json"
    with pytest.raises(PermissionError):
        write_session_export(db_url(env), session.id, private, include_private_assessment_data=True)
    assert not private.exists()
    monkeypatch.setenv(PRIVATE_EXPORT_AUTHORIZATION_ENV, "true")                    # only the exact value "yes" authorizes
    with pytest.raises(PermissionError):
        write_session_export(db_url(env), session.id, private, include_private_assessment_data=True)
    monkeypatch.setenv(PRIVATE_EXPORT_AUTHORIZATION_ENV, "yes")
    write_session_export(db_url(env), session.id, private, include_private_assessment_data=True)
    assert json.loads(private.read_text(encoding="utf-8"))["export_mode"] == EXPORT_MODE_FULL_PRIVATE
    assert stat.S_IMODE(private.stat().st_mode) == 0o600


# --------------------------------------------------------------------------- consumers: CLI and trace route
def run_cli(monkeypatch, env, tmp_path, *extra):
    settings = SimpleNamespace(database_url=db_url(env), research_data_dir=tmp_path)
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    return settings


def test_cli_export_follows_the_privacy_contract(env, tmp_path, monkeypatch, capsys):
    session, _ = scenario(env)
    run_cli(monkeypatch, env, tmp_path)
    monkeypatch.delenv(PRIVATE_EXPORT_AUTHORIZATION_ENV, raising=False)
    out = tmp_path / "cli_public.json"
    monkeypatch.setattr("sys.argv", ["solo", "export-session", "--session-id", str(session.id), "--output", str(out)])
    cli.main()
    assert json.loads(capsys.readouterr().out)["export_mode"] == EXPORT_MODE_PUBLIC
    text = out.read_text(encoding="utf-8")
    assert not any(s in text for s in SENTINELS) and not (keys_anywhere(assessment_linked(json.loads(text)["data"])) & FORBIDDEN_KEYS)
    denied = tmp_path / "cli_private.json"
    monkeypatch.setattr("sys.argv", ["solo", "export-session", "--session-id", str(session.id), "--output", str(denied),
                                     "--include-private-assessment-data"])
    with pytest.raises(SystemExit) as refused:
        cli.main()
    assert PRIVATE_EXPORT_AUTHORIZATION_ENV in str(refused.value) and not denied.exists()
    monkeypatch.setenv(PRIVATE_EXPORT_AUTHORIZATION_ENV, "yes")
    cli.main()
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1])["export_mode"] == EXPORT_MODE_FULL_PRIVATE
    assert "PRIVSENT-ANCHOR-2" in denied.read_text(encoding="utf-8")


def test_dev_trace_route_is_always_public_even_if_asked_otherwise(env, tmp_path, monkeypatch):
    session, _ = scenario(env)
    monkeypatch.setenv(PRIVATE_EXPORT_AUTHORIZATION_ENV, "yes")                    # even with authorization in the environment
    env.settings.database_url = db_url(env)
    for query in ("", "?include_private_assessment_data=1", "?include_private=true"):
        response = env.client.get(f"/internal/master/trace/{session.id}{query}")
        assert response.status_code == 200
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            document = json.loads(archive.read("session_export.json"))
            everything = "".join(archive.read(name).decode("utf-8", "replace") for name in archive.namelist())
        assert document["export_mode"] == EXPORT_MODE_PUBLIC and document["contains_private_assessment_data"] is False
        assert not any(s in everything for s in SENTINELS)
        assert not (keys_anywhere(assessment_linked(document["data"])) & FORBIDDEN_KEYS)
        assert document["data"]["assessment_evaluations"] and document["data"]["assessment_responses"]


# --------------------------------------------------------------------------- existing downstream consumers
def test_research_tools_keep_the_fields_they_read(env):
    """tools/research/reconstruct_session.py reads these fields from the public export."""
    session, export = scenario(env)
    data = export["data"]
    instance = data["assessment_instances"][0]
    for field in ("id", "attempt_id", "prompt_snapshot", "assessment_form_id"):
        assert field in instance
    response = data["assessment_responses"][0]
    assert str(response["assessment_instance_id"]) == instance["id"] and "response_text" in response and "submitted_at" in response
    for call in data["llm_calls"]:
        for field in ("id", "purpose", "retry_number", "status", "started_at", "completed_at", "attempt_id", "latency_ms"):
            assert field in call
    assert research_export._json_value(session.id) == str(session.id)


# --------------------------------------------------------------------------- assessment error_message handling
PLANTED_ERROR = ("HTTP 400: schema rejected; request echo: score_anchor 2 = PRIVSENT-ANCHOR-2 / PRIVSENT-INSTRUCTION / "
                 "PRIVSENT-ORACLE / PRIVSENT-CASE")


def plant_error_messages(env, session):
    """Test-database only: put private text into error_message of every assessment-linked call, plus the other
    error classes the runtime writes (the ORM rows are changed, the Judge/runtime code is not)."""
    item = frozen(env, session)
    for call in env.db.scalars(select(LLMCall).where(LLMCall.assessment_instance_id == item.id)).all():
        call.error_message = PLANTED_ERROR
    group = uuid.uuid4()
    template = dict(session_id=session.id, attempt_id=item.attempt_id, assessment_instance_id=item.id, purpose="JUDGE",
                    retry_number=0, provider="p", model="m", generation_parameters={},
                    request_payload={"audit": {"subjective_item_id": "SUB2", "count_driven": True}}, request_body_text="{}")
    env.db.add_all([
        LLMCall(**template, retry_group_id=group, status="FAILED", error_class="PROVIDER_ERROR", error_message=PLANTED_ERROR),
        LLMCall(**{**template, "retry_number": 3}, retry_group_id=group, status="TECHNICAL_HOLD", error_class="RETRY_EXHAUSTED",
                error_message="Recovery retry limit exhausted; learner outcome remains unscored."),
        LLMCall(**template, retry_group_id=uuid.uuid4(), status="INVALID_OUTPUT", error_class="VALIDATION_FAILURE",
                error_message="1 validation error: input_value='" + PLANTED_ERROR + "'"),
    ])
    env.db.commit()


def test_assessment_error_message_text_never_appears_in_the_public_export(env):
    session, _ = scenario(env)
    plant_error_messages(env, session)
    export = build_session_export(db_url(env), session.id, research_data_root=env.settings.research_data_dir)
    whole = json.dumps(export, ensure_ascii=False)
    for sentinel in SENTINELS:
        assert sentinel not in whole, sentinel
    assert "schema rejected" not in whole and "request echo" not in whole and "validation error:" not in whole
    calls = assessment_linked(export["data"])["assessment_llm_calls"]
    assert len(calls) == 6
    stored = {str(c.id): c for c in env.db.scalars(select(LLMCall).where(LLMCall.assessment_instance_id.is_not(None))).all()}
    for row in calls:
        assert "error_message" not in row
        privacy = row["export_privacy"]
        assert "error_message" in privacy["withheld_columns"]
        assert privacy["error_message_present"] is True
        assert privacy["error_message_sha256"] == research_export._sha256_text(stored[row["id"]].error_message)
        assert row["status"] and "error_class" in row


def test_review_hold_and_retry_exhausted_stay_distinguishable_without_error_text(env):
    session, _ = scenario(env, retry=False)                        # SUB2 is held (REVIEW_HOLD), nothing retried
    plant_error_messages(env, session)
    calls = build_session_export(db_url(env), session.id)["data"]["llm_calls"]
    classes = {(c["status"], c["error_class"]) for c in calls if c["assessment_instance_id"]}
    assert ("SUCCEEDED", "REVIEW_HOLD") in classes                   # hold: a real, successful Judge call with a null score
    assert ("TECHNICAL_HOLD", "RETRY_EXHAUSTED") in classes          # exhausted retries: no verdict at all
    assert ("FAILED", "PROVIDER_ERROR") in classes and ("INVALID_OUTPUT", "VALIDATION_FAILURE") in classes
    hold = next(c for c in calls if c["error_class"] == "REVIEW_HOLD")
    exhausted = next(c for c in calls if c["error_class"] == "RETRY_EXHAUSTED")
    assert hold["parsed_response"]["subjective_points"] is None and hold["parsed_response"]["reason"] == "held for review"
    assert exhausted["parsed_response"] is None and exhausted["retry_number"] == 3 and exhausted["status"] == "TECHNICAL_HOLD"
    assert hold["export_privacy"]["error_message_sha256"] != exhausted["export_privacy"]["error_message_sha256"]


def test_teaching_call_error_messages_are_unchanged(env):
    session, _ = scenario(env)
    env.db.add(LLMCall(session_id=session.id, attempt_id=session.current_attempt_id, assessment_instance_id=None, purpose="TUTOR",
                       status="FAILED", error_class="PROVIDER_ERROR", error_message="HTTP 503: upstream unavailable",
                       retry_group_id=uuid.uuid4(), retry_number=0, provider="p", model="m", generation_parameters={},
                       request_payload={}, request_body_text="{}"))
    env.db.commit()
    rows = build_session_export(db_url(env), session.id)["data"]["llm_calls"]
    tutor = next(c for c in rows if c["purpose"] == "TUTOR")
    assert tutor["error_message"] == "HTTP 503: upstream unavailable" and "export_privacy" not in tutor


def test_full_private_mode_still_contains_the_error_message(env):
    session, _ = scenario(env)
    plant_error_messages(env, session)
    rows = build_session_export(db_url(env), session.id, include_private_assessment_data=True)["data"]["llm_calls"]
    assert any(c["error_message"] == PLANTED_ERROR for c in rows if c["assessment_instance_id"])


def test_the_database_keeps_error_messages_exactly_as_the_runtime_wrote_them(env):
    session, _ = scenario(env, retry=False)
    before = sorted((str(c.id), c.error_class, c.error_message) for c in env.db.scalars(select(LLMCall)))
    build_session_export(db_url(env), session.id)
    env.db.expire_all()
    assert before == sorted((str(c.id), c.error_class, c.error_message) for c in env.db.scalars(select(LLMCall)))
    assert any(c.error_class == "REVIEW_HOLD" and c.error_message == "held for review" for c in env.db.scalars(select(LLMCall)))


# --------------------------------------------------------------------------- Judge reason: characterization of the policy
def test_judge_reason_is_exported_verbatim_and_is_not_sanitized_or_shown_to_learners(env):
    """Evidence for the reason policy. The Judge sees the private score anchors (they are in its prompt) and the
    reason is free text, so nothing in the pipeline stops a reason from paraphrasing or quoting an anchor. The export
    keeps reasons (they are the research record); the learner view never shows them."""
    quoted = "Meets the top anchor: PRIVSENT-ANCHOR-2 because the learner links sender and receiver."
    session = launch(env)
    item = frozen(env, session)
    env.state.llm = JudgeLLM({"SUB1": [{"subjective_points": 2, "reason": quoted}], "SUB2": [_ok(1)]})
    post(env, full_post(env, item))
    # the channel exists: the private anchor is part of what the Judge was given
    stored = env.db.scalars(select(LLMCall).where(LLMCall.purpose == "JUDGE")).all()
    assert all("PRIVSENT-ANCHOR-2" in (c.compiled_prompt_text or "") for c in stored)
    # the pipeline accepts and stores the quoted anchor unchanged (no filtering at validation or persistence)
    assert any((c.parsed_response or {}).get("reason") == quoted for c in stored)
    export = build_session_export(db_url(env), session.id)
    data = export["data"]
    finding = next(i for i in data["assessment_evaluations"][0]["judge_findings"]["items"] if i["id"] == "SUB1")
    judge = next(c for c in data["llm_calls"] if c["purpose"] == "JUDGE" and c["request_payload"]["audit"]["subjective_item_id"] == "SUB1")
    assert finding["reason"] == quoted and judge["parsed_response"]["reason"] == quoted        # not silently removed
    # ...but nothing else carries it, and the learner never sees it
    holder = json.dumps(data, ensure_ascii=False)
    assert holder.count("PRIVSENT-ANCHOR-2") == 2                                                # exactly these two reason copies
    page = env.client.get("/session").text
    assert "PRIVSENT-ANCHOR-2" not in page and "Meets the top anchor" not in page
