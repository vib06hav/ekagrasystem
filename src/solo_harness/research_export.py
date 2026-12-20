"""Read-only researcher inspection and versioned Session export."""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from solo_harness.db.engine import make_engine, make_session_factory
from solo_harness.db.models import (
    AssessmentInstance,
    AssessmentResponse,
    Attempt,
    ConversationJudgeDecision,
    SubsectionProgress,
    IdempotencyRecord,
    Judgment,
    LearnerHistorySnapshot,
    LLMCall,
    Message,
    PaasResponse,
    ParticipantUIEvent,
    ProtocolEvent,
    RubricEvaluation,
    V04Evaluation,
    Session,
    StudyVersion,
)
from solo_harness.research_time import RESEARCH_TIMEZONE_NAME, in_research_timezone
from solo_harness.runtime.assessment_snapshot import PRIVATE_KEYS

# 1.6: assessment_instances and assessment-linked llm_calls are exported through an explicit allowlist by
# default (answer keys, rubrics and raw Judge prompts are excluded); see "Assessment privacy boundary" below.
EXPORT_SCHEMA_VERSION = "1.6"
EXPORT_MODE_PUBLIC = "PUBLIC"
EXPORT_MODE_FULL_PRIVATE = "FULL_PRIVATE"
# The full-private mode is never reachable from the participant app or the dev trace route. The CLI additionally
# requires this environment variable to be set to "yes" by the person running it.
PRIVATE_EXPORT_AUTHORIZATION_ENV = "EKAGRA_PRIVATE_EXPORT_AUTHORIZED"


def _derived_transition_outcomes(events) -> dict[str, str]:
    """Derived only from persisted section-completion event payloads; unknown stays unknown."""
    result = {}
    for event in events:
        if event.event_type == "SECTION_COMPLETED" and event.payload.get("transition_id"):
            outcome = event.payload.get("scientific_outcome")
            if outcome in {"PASSED", "UNRESOLVED"}:
                result[event.payload["transition_id"]] = outcome
    return result


def _json_value(value: Any, field_name: str | None = None) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (datetime, date)):
        if isinstance(value, datetime) and not (field_name or "").endswith("_utc"):
            value = in_research_timezone(value)
        return value.isoformat()
    if isinstance(value, bytes):
        return value.decode("utf-8")
    if isinstance(value, tuple):
        return [_json_value(item) for item in value]
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_value(item, str(key)) for key, item in value.items()}
    return value


def _row(instance, *, omit: set[str] | None = None) -> dict[str, Any]:
    omitted = omit or set()
    return {
        column.name: _json_value(getattr(instance, column.name), column.name)
        for column in instance.__table__.columns
        if column.name not in omitted
    }


# --------------------------------------------------------------------------- assessment privacy boundary
# Allowlists, not denylists: a column added to the model later is NOT exported until it is added here
# (tests/test_research_export_privacy.py fails until every column is classified).
ASSESSMENT_INSTANCE_EXPORTED = (
    "id", "session_id", "attempt_id", "transition_id", "assessment_family_id", "assessment_form_id", "status",
    "candidate_form_ids", "selection_method", "selection_audit", "blueprint_snapshot", "resolved_component_ids",
    "generation_llm_call_id", "prompt_snapshot", "frozen_public_snapshot", "frozen_metadata_snapshot",
    "frozen_package_fingerprint", "frozen_schema_version", "delivery_status", "frozen_at", "selected_at",
    "submitted_at", "closed_at",
)
ASSESSMENT_INSTANCE_WITHHELD = ("frozen_private_snapshot", "hidden_scoring_context_snapshot")

LLM_CALL_EXPORTED_ASSESSMENT = (
    "id", "session_id", "attempt_id", "assessment_instance_id", "purpose", "status", "retry_group_id", "retry_number",
    "provider", "model", "provider_request_id", "generation_parameters", "error_class",
    "input_tokens", "output_tokens", "total_tokens", "latency_ms", "started_at", "completed_at",
)
# Replaced by a SHA-256 of the stored value (integrity without content) for assessment-linked calls.
# ``error_message`` is withheld too: it is free text that can echo a provider response body or a model output, and on
# a review hold it duplicates the Judge reason (which is exported once, as ``parsed_response.reason``). The safe
# classification stays: ``status``, ``error_class`` (REVIEW_HOLD / RETRY_EXHAUSTED / VALIDATION_FAILURE / ...) and
# ``retry_number``; the SHA-256 of the withheld text is recorded in ``export_privacy.error_message_sha256``.
LLM_CALL_WITHHELD_ASSESSMENT = (
    "request_payload", "request_body_text", "compiled_prompt_text", "raw_response_text", "response_payload",
    "parsed_response", "error_message",
)
_SAFE_AUDIT_KEYS = ("subjective_item_id", "count_driven", "v051_blind", "isolation")
_SAFE_REQUEST_EXTRAS = ("retry_of", "retry_reason", "authorized_requeue", "automatic_transport_retries")
# "solo" only names the section's progression endpoints in metadata; every other private structural key is stripped.
_STRIP_KEYS = (frozenset(PRIVATE_KEYS) - {"solo"}) | {"judge_instruction", "mapped_locked_subsections"}


def _strip_private(value: Any, removed: list | None = None) -> Any:
    """Copy of ``value`` without any private structural key at any depth (counted in ``removed``)."""
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if str(key).lower() in _STRIP_KEYS:
                if removed is not None:
                    removed.append(str(key))
                continue
            result[key] = _strip_private(item, removed)
        return result
    if isinstance(value, (list, tuple)):
        return [_strip_private(item, removed) for item in value]
    return value


def _sha256_json(value: Any) -> str | None:
    if value is None:
        return None
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                                     default=str).encode("utf-8")).hexdigest()


def _sha256_text(value: str | None) -> str | None:
    return None if value is None else hashlib.sha256(value.encode("utf-8")).hexdigest()


def _assessment_instance_row(item, include_private: bool) -> dict[str, Any]:
    if include_private:
        return {**_row(item), "export_privacy": {"mode": EXPORT_MODE_FULL_PRIVATE}}
    removed: list[str] = []
    row = {name: _json_value(_strip_private(getattr(item, name), removed), name) for name in ASSESSMENT_INSTANCE_EXPORTED}
    row["export_privacy"] = {
        "mode": EXPORT_MODE_PUBLIC,
        "withheld_columns": list(ASSESSMENT_INSTANCE_WITHHELD),
        "frozen_private_snapshot_present": item.frozen_private_snapshot is not None,
        # Lets an authorized holder of the private data verify it without the export containing it.
        "frozen_private_snapshot_sha256": _sha256_json(item.frozen_private_snapshot),
        "stripped_private_key_count": len(removed),
    }
    return row


def _llm_call_row(call, include_private: bool) -> dict[str, Any]:
    # Teaching (Tutor / conversation Judge) calls are not assessment calls: unchanged.
    if include_private or call.assessment_instance_id is None:
        return _row(call)
    row = {name: _json_value(getattr(call, name), name) for name in LLM_CALL_EXPORTED_ASSESSMENT}
    payload = call.request_payload or {}
    audit = payload.get("audit") or {}
    row["request_payload"] = {
        "audit": {key: audit[key] for key in _SAFE_AUDIT_KEYS if key in audit},
        **{key: _strip_private(payload[key]) for key in _SAFE_REQUEST_EXTRAS if key in payload},
    }
    # The Judge's own verdict (points / reason) is research data; other assessment calls (e.g. a generated
    # assessment build) carry the private package in their output, so only the hash is exported for them.
    row["parsed_response"] = _strip_private(call.parsed_response) if call.purpose == "JUDGE" else None
    row["export_privacy"] = {
        "mode": EXPORT_MODE_PUBLIC,
        "withheld_columns": [name for name in LLM_CALL_WITHHELD_ASSESSMENT if name not in ("request_payload", "parsed_response")]
                            + ["request_payload.messages", "request_payload.schema"]
                            + ([] if call.purpose == "JUDGE" else ["parsed_response"]),
        "error_message_present": call.error_message is not None,
        "error_message_sha256": _sha256_text(call.error_message),
        "request_body_sha256": _sha256_text(call.request_body_text),
        "compiled_prompt_sha256": _sha256_text(call.compiled_prompt_text),
        "raw_response_sha256": _sha256_text(call.raw_response_text),
        "response_payload_sha256": _sha256_json(call.response_payload),
        "parsed_response_sha256": _sha256_json(call.parsed_response),
    }
    return row


def _study_version_row(version, include_private: bool) -> dict[str, Any]:
    """The study version row embeds the study's authored fixed assessment banks, answer keys included.

    PUBLIC mode keeps the study identity (content_hash, snapshot_hash, versions, protocol, prompts, ...) but replaces
    the private part of each authored bank set, private keys in the authored assessment-family copy, and the opaque
    canonical authored blob (which contains the same banks) with SHA-256 stubs.
    """
    row = _row(version)
    if include_private:
        return row
    withheld: list[str] = []
    snapshot = json.loads(json.dumps(version.compiled_snapshot))      # private copy: never mutate the ORM value
    v051 = ((snapshot.get("authored") or {}).get("v051") or {})
    for section, bank in sorted((v051.get("fixed_assessment_banks") or {}).items()):
        for set_id, data in sorted(((bank or {}).get("sets") or {}).items()):
            if isinstance(data, dict) and "private" in data:
                data["private"] = {"withheld": True, "sha256": _sha256_json(data["private"])}
                withheld.append(f"compiled_snapshot.authored.v051.fixed_assessment_banks.{section}.sets.{set_id}.private")
    scientific = v051.get("scientific") or {}
    for name in sorted(scientific):
        if "assessment_families" in str(name):      # e.g. the authored file copy "assessment_families.yaml"
            removed: list[str] = []
            scientific[name] = _strip_private(scientific[name], removed)
            if removed:
                withheld.append(f"compiled_snapshot.authored.v051.scientific[{name}] ({len(removed)} private keys stripped)")
    row["compiled_snapshot"] = _json_value(snapshot, "compiled_snapshot")
    blob = version.canonical_authored_definition
    row["canonical_authored_definition"] = {"withheld": True, "size_bytes": len(blob or b""),
                                            "sha256": hashlib.sha256(blob or b"").hexdigest()}
    withheld.append("canonical_authored_definition")
    row["export_privacy"] = {"mode": EXPORT_MODE_PUBLIC, "withheld": withheld}
    return row


def _evaluation_row(item, include_private: bool) -> dict[str, Any]:
    row = _row(item)
    if not include_private:
        for name in ("mcq_results", "judge_findings"):
            row[name] = _strip_private(row[name])
    return row


def _ordered(db: DbSession, model, criterion, *order_columns):
    statement = select(model).where(criterion)
    if order_columns:
        statement = statement.order_by(*order_columns)
    return list(db.scalars(statement).all())


def inspect_session(database_url: str, session_id: uuid.UUID) -> dict[str, Any]:
    factory = make_session_factory(database_url)
    with factory() as db:
        session = db.get(Session, session_id)
        if session is None:
            raise ValueError(f"Session {session_id} was not found")
        attempts = _ordered(db, Attempt, Attempt.session_id == session_id, Attempt.assigned_at, Attempt.id)
        calls = _ordered(db, LLMCall, LLMCall.session_id == session_id, LLMCall.started_at, LLMCall.id)
        return {
            "session_id": str(session.id),
            "study_version_id": str(session.study_version_id),
            "status": session.status,
            "phase": session.phase,
            "formal_state_id": session.formal_state_id,
            "current_transition_id": session.current_transition_id,
            "current_attempt_number": session.current_attempt_number,
            "terminal_reason": session.terminal_reason,
            "attempt_count": len(attempts),
            "llm_call_counts": {
                status: sum(call.status == status for call in calls)
                for status in sorted({call.status for call in calls})
            },
            "last_event_sequence": session.last_event_sequence,
            "created_at": _json_value(session.created_at, "created_at"),
            "updated_at": _json_value(session.updated_at, "updated_at"),
        }


def _artifact_index(root: Path | None, session_id: uuid.UUID, capture_run_id: uuid.UUID | None = None) -> dict[str, Any]:
    if root is None:
        return {"status": "ABSENT", "manifests": []}
    root = root.resolve()
    base = root / str(session_id)
    manifests = []
    for relative, kind in (("browser/manifest.json", "browser_telemetry"), ("capture/capture_manifest.json", "windows_capture")):
        path = base / relative
        if not path.is_file():
            continue
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
            manifests.append({"relative_path": str(Path("research-data") / str(session_id) / relative).replace("\\", "/"), "manifest_type": kind, "schema_version": document.get("schema_version"), "status": document.get("status", "PRESENT"), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        except (OSError, json.JSONDecodeError):
            manifests.append({"relative_path": str(Path("research-data") / str(session_id) / relative).replace("\\", "/"), "manifest_type": kind, "status": "UNREADABLE"})
    if capture_run_id:
        path = root / "capture-runs" / str(capture_run_id) / "capture_manifest.json"
        relative = Path("research-data") / "capture-runs" / str(capture_run_id) / "capture_manifest.json"
        if path.is_file():
            try:
                document = json.loads(path.read_text(encoding="utf-8"))
                manifests.append({"relative_path": str(relative).replace("\\", "/"), "manifest_type": "windows_capture", "schema_version": document.get("schema_version"), "status": document.get("status", "PRESENT"), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
            except (OSError, json.JSONDecodeError):
                manifests.append({"relative_path": str(relative).replace("\\", "/"), "manifest_type": "windows_capture", "status": "UNREADABLE"})
    return {"status": "PRESENT" if manifests else "ABSENT", "manifests": manifests}


def build_session_export(database_url: str, session_id: uuid.UUID, research_data_root: Path | None = None, *,
                         include_private_assessment_data: bool = False) -> dict[str, Any]:
    """Build a transactionally consistent export without mutating experiment state.

    By default (PUBLIC mode) the private assessment package (answer keys, score anchors, oracle data, rubrics,
    contracts) and raw assessment Judge prompts are withheld. ``include_private_assessment_data`` selects the
    separate FULL_PRIVATE mode; only the CLI exposes it, behind an explicit authorization (see
    ``write_session_export``).
    """
    private = include_private_assessment_data
    engine = make_engine(database_url)
    isolation = "REPEATABLE READ" if engine.dialect.name == "postgresql" else "SERIALIZABLE"
    with engine.connect().execution_options(isolation_level=isolation) as connection:
        with connection.begin():
            with DbSession(bind=connection, expire_on_commit=False) as db:
                session = db.get(Session, session_id)
                if session is None:
                    raise ValueError(f"Session {session_id} was not found")
                version = db.get(StudyVersion, session.study_version_id)
                attempts = _ordered(db, Attempt, Attempt.session_id == session_id, Attempt.assigned_at, Attempt.id)
                attempt_ids = [attempt.id for attempt in attempts]
                assessments = _ordered(db, AssessmentInstance, AssessmentInstance.session_id == session_id, AssessmentInstance.selected_at, AssessmentInstance.id)
                assessment_ids = [assessment.id for assessment in assessments]
                responses = _ordered(db, AssessmentResponse, AssessmentResponse.assessment_instance_id.in_(assessment_ids), AssessmentResponse.submitted_at, AssessmentResponse.id) if assessment_ids else []
                response_ids = [response.id for response in responses]
                judgments = _ordered(db, Judgment, Judgment.assessment_response_id.in_(response_ids), Judgment.created_at, Judgment.id) if response_ids else []
                judgment_ids = [judgment.id for judgment in judgments]
                protocol_events = _ordered(db, ProtocolEvent, ProtocolEvent.session_id == session_id, ProtocolEvent.sequence_no)
                data = {
                    "session": {
                        **_row(session, omit={"institutional_id"}),
                        "institutional_id_sha256": hashlib.sha256((session.institutional_id or "").encode("utf-8")).hexdigest() if session.institutional_id else None,
                    },
                    "study_version": _study_version_row(version, private),
                    "attempts": [_row(item) for item in attempts],
                    "subsection_progress": [_row(item) for item in _ordered(db, SubsectionProgress,
                        SubsectionProgress.session_id == session_id,
                        SubsectionProgress.attempt_id, SubsectionProgress.order_in_attempt)],
                    "conversation_judge_decisions": [_row(item) for item in _ordered(db,
                        ConversationJudgeDecision, ConversationJudgeDecision.session_id == session_id,
                        ConversationJudgeDecision.created_at, ConversationJudgeDecision.id)],
                    "learner_history_snapshots": [_row(item) for item in _ordered(db, LearnerHistorySnapshot, LearnerHistorySnapshot.session_id == session_id, LearnerHistorySnapshot.created_at, LearnerHistorySnapshot.id)],
                    "messages": [_row(item) for item in _ordered(db, Message, Message.attempt_id.in_(attempt_ids), Message.created_at, Message.attempt_id, Message.sequence_no)] if attempt_ids else [],
                    "paas_responses": [_row(item) for item in _ordered(db, PaasResponse, PaasResponse.session_id == session_id, PaasResponse.recorded_at, PaasResponse.id)],
                    "assessment_instances": [_assessment_instance_row(item, private) for item in assessments],
                    "assessment_responses": [_row(item) for item in responses],
                    "llm_calls": [_llm_call_row(item, private) for item in _ordered(db, LLMCall, LLMCall.session_id == session_id, LLMCall.started_at, LLMCall.id)],
                    "judgments": [_row(item) for item in judgments],
                    "assessment_evaluations": [_evaluation_row(item, private) for item in _ordered(
                        db, V04Evaluation, V04Evaluation.assessment_response_id.in_(response_ids),
                        V04Evaluation.finalized_at, V04Evaluation.id)] if response_ids else [],
                    "rubric_evaluations": [_row(item) for item in _ordered(db, RubricEvaluation, RubricEvaluation.judgment_id.in_(judgment_ids), RubricEvaluation.created_at, RubricEvaluation.id)] if judgment_ids else [],
                    "participant_ui_events": [_row(item) for item in _ordered(db, ParticipantUIEvent, ParticipantUIEvent.session_id == session_id, ParticipantUIEvent.server_received_at, ParticipantUIEvent.id)],
                    "protocol_events": [_row(item) for item in protocol_events],
                    "derived_transition_scientific_outcomes": _derived_transition_outcomes(protocol_events),
                    "idempotency_records": [_row(item, omit={"request_hash"}) for item in _ordered(db, IdempotencyRecord, IdempotencyRecord.session_id == session_id, IdempotencyRecord.created_at, IdempotencyRecord.id)],
                    "research_artifacts": _artifact_index(research_data_root, session_id, session.capture_run_id),
                }
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return {
        "export_schema_version": EXPORT_SCHEMA_VERSION,
        "time_representation": {
            "research_timezone": RESEARCH_TIMEZONE_NAME,
            "database_timestamp_storage": "timezone-aware UTC",
            "raw_telemetry_fields": "Fields explicitly suffixed _utc remain UTC compatibility values.",
        },
        "export_mode": EXPORT_MODE_FULL_PRIVATE if private else EXPORT_MODE_PUBLIC,
        "contains_private_assessment_data": private,
        "exported_at": in_research_timezone(datetime.now(timezone.utc)).isoformat(),
        "session_id": str(session_id),
        "data_sha256": hashlib.sha256(canonical).hexdigest(),
        "data": data,
    }


def write_session_export(database_url: str, session_id: uuid.UUID, output: Path, *, overwrite: bool = False, research_data_root: Path | None = None,
                         include_private_assessment_data: bool = False) -> dict[str, Any]:
    if include_private_assessment_data and os.environ.get(PRIVATE_EXPORT_AUTHORIZATION_ENV) != "yes":
        raise PermissionError(
            f"full private assessment export requires {PRIVATE_EXPORT_AUTHORIZATION_ENV}=yes in the environment of the person running it")
    output = output.expanduser().resolve()
    if output.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite existing export: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    document = build_session_export(database_url, session_id, research_data_root,
                                    include_private_assessment_data=include_private_assessment_data)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text(json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    if include_private_assessment_data:
        temporary.chmod(0o600)          # contains answer keys and rubrics: owner-only
    temporary.replace(output)
    return document
