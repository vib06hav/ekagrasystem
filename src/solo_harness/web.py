"""Participant-facing HTTP adapter for a trusted, single-participant installation."""
from __future__ import annotations

import hashlib
import io
import zipfile
import json
import logging
import re
import secrets
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Form, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response, StreamingResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from solo_harness.config import Settings
from solo_harness.capture_gate import inspect_active_capture
from solo_harness.db.engine import make_session_factory
from solo_harness.db.models import (
    AssessmentInstance,
    ActiveStudyVersion,
    Attempt,
    IdempotencyRecord,
    LLMCall,
    Message,
    ProtocolEvent,
    Session,
    StudyVersion,
    SubsectionProgress,
)
from solo_harness.runtime.ai import AIExecutionRuntime, OpenAICompatibleClient
from solo_harness.runtime.engine import SessionRuntime
from solo_harness.runtime import research_versions
from solo_harness.runtime.master_console import (
    PEDAGOGIES, SECTIONS, SETS, create_master_session, is_master_session,
)
from solo_harness.transition_summaries import post_pass_transition_summary
from solo_harness.teaching_render import render_tutor_markdown
from solo_harness.runtime.paas import instrument_snapshot, nasa_tlx_snapshot
from solo_harness.runtime import controlled_executor as _controlled  # CHANGED
from solo_harness.runtime.controlled_c1_prompt_context import conversation_context_snapshot_entry
from solo_harness.runtime import tutor_word_cap
from solo_harness.runtime.assessment_persistence import is_deliverable_f1, is_f1_frozen, is_f1_study, public_projection, submit_f1_response
from solo_harness.research_time import in_research_timezone
from solo_harness.telemetry import append_keyboard_batch, append_rrweb_batch, ensure_browser_manifest, record_ui_events

logger = logging.getLogger(__name__)

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
templates.env.filters["tutor_markdown"] = render_tutor_markdown


def project_move_visuals(messages) -> dict:
    """Presentation projection: sequence_no -> the one visual to render for each move.

    Persisted tutor traces are an audit record and stay untouched. A guided move
    stores a prompt-stage visual on its first Tutor message and, later, a
    complete-stage visual on a continuation; this shows a single card at the
    first message and upgrades it to the (already server-verified) complete
    stage only if such a persisted descriptor exists.
    """
    shown: dict = {}
    owner: dict = {}
    for message in sorted((m for m in messages if m.role == "TUTOR"), key=lambda m: m.sequence_no):
        trace = message.instructional_trace or {}
        visual = trace.get("pilot_visual")
        if not visual:
            continue
        move_id = trace.get("pilot_move_id")
        if not move_id:
            shown[message.sequence_no] = visual
            continue
        key = (move_id, visual.get("component"))
        if key not in owner:
            owner[key] = message.sequence_no
            shown[message.sequence_no] = visual
        elif visual.get("stage") == "complete":
            shown[owner[key]] = visual
    return shown

_STATIC_DIR = Path(__file__).parent / "static"
_asset_hashes: dict[str, tuple[int, str]] = {}


def asset_url(path: str) -> str:
    """Return /static/<path>?v=<content hash> so browsers never reuse a stale cached copy of a changed asset."""
    file = _STATIC_DIR / path
    try:
        mtime = file.stat().st_mtime_ns
        cached = _asset_hashes.get(path)
        if cached is None or cached[0] != mtime:
            cached = (mtime, hashlib.sha256(file.read_bytes()).hexdigest()[:12])
            _asset_hashes[path] = cached
    except OSError:
        return f"/static/{path}"
    return f"/static/{path}?v={cached[1]}"


templates.env.globals["asset_url"] = asset_url


def _v051_subsection_projection(compiled, attempt, progress_rows):
    """Participant-safe subsection labels from the persisted attempt ledger."""
    if not attempt or not SessionRuntime._v051(compiled):
        return []
    curriculum = compiled.authored["v051"]["scientific"]["curriculum.yaml"]
    titles = {item["id"]: item["title"] for item in curriculum["subsections"]}
    return [{"id": row.subsection_id, "title": titles[row.subsection_id],
             "order": row.order_in_attempt, "state": row.status}
            for row in sorted(progress_rows, key=lambda row: row.order_in_attempt)]


def _operation_refresh_required(pending, client_subsection_id, active_subsection_id):
    return not pending or client_subsection_id != active_subsection_id


def _master_console_enabled(settings) -> bool:
    """Expose local developer controls only in the explicit development environment."""
    return getattr(settings, "app_environment", "production") == "development"


def _master_console_csrf(request: Request) -> str:
    token = request.session.get("master_console_csrf")
    if not isinstance(token, str):
        token = secrets.token_urlsafe(24)
        request.session["master_console_csrf"] = token
    return token


def _master_console_csrf_valid(browser_session, value: str) -> bool:
    candidate = browser_session.get("master_console_csrf")
    return bool(isinstance(candidate, str) and isinstance(value, str)
                and secrets.compare_digest(candidate, value))


def _internal_v051_access_enabled(settings, presented_token):
    configured = getattr(settings, "v051_internal_testing_token", None)
    return bool(getattr(settings, "enable_v051_internal_testing", False) and configured and presented_token
                and secrets.compare_digest(configured.get_secret_value(), presented_token))


def _master_console_enabled(settings) -> bool:
    """Expose local developer controls only in the explicit development environment."""
    return getattr(settings, "app_environment", "production") == "development"


def _master_console_csrf(request: Request) -> str:
    token = request.session.get("master_console_csrf")
    if not isinstance(token, str):
        token = secrets.token_urlsafe(24)
        request.session["master_console_csrf"] = token
    return token


def _master_console_csrf_valid(browser_session, value: str) -> bool:
    candidate = browser_session.get("master_console_csrf")
    return bool(isinstance(candidate, str) and isinstance(value, str)
                and secrets.compare_digest(candidate, value))


_ALLOWED_GENDERS = frozenset({"male", "female", "other"})
_ALLOWED_QUALIFICATIONS = frozenset({
    "secondary_school", "higher_secondary_school", "undergraduate", "postgraduate", "other",
})


def _parse_consent_timestamp(value: str | None) -> str | None:
    """Validate optional ISO-8601 consent timestamp and normalize to UTC ISO format."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > 100:
        raise ValueError("Invalid consent timestamp.")
    try:
        parsed = datetime.fromisoformat(cleaned[:-1] + "+00:00" if cleaned.endswith("Z") else cleaned)
    except ValueError as exc:
        raise ValueError("Invalid consent timestamp.") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def _validate_join_details(institutional_id: str, age: str, gender: str,
                           educational_qualification: str, acknowledged: str) -> tuple[str, int, str, str]:
    """Validate all enrollment inputs before allocating a study or capture run."""
    participant_id = institutional_id.strip()
    if not participant_id or len(participant_id) > 200:
        raise ValueError("Enter a valid Participant ID.")
    if not re.fullmatch(r"[0-9]{1,3}", age or "") or not (5 <= int(age) <= 120):
        raise ValueError("Enter an age between 5 and 120 in whole years.")
    if gender not in _ALLOWED_GENDERS:
        raise ValueError("Select a valid gender option.")
    if educational_qualification not in _ALLOWED_QUALIFICATIONS:
        raise ValueError("Select a valid educational qualification.")
    if acknowledged != "yes":
        raise ValueError("Study information must be acknowledged before joining.")
    return participant_id, int(age), gender, educational_qualification


def _internal_v051_candidate(db, settings):
    """Select only the explicitly configured immutable candidate revision."""
    return db.scalar(select(StudyVersion).where(
        StudyVersion.content_version == settings.v051_internal_candidate_version
    ))


def _research_selector_context(application, db, version) -> dict:
    """What the operator console shows: every option with its availability (verified against the pinned registry), never styling alone."""
    compiled = application.execution.runtime.catalog.load(db, version.id) if version is not None else None
    authorized = research_versions.selection_authorized(application.settings)
    options = {"teaching": [], "assessment": []}
    for key, spec in research_versions.TEACHING_VERSIONS.items():
        status, detail = "available", ""
        try:
            research_versions.verify_teaching(key)
        except research_versions.SelectionError as exc:
            status, detail = "unavailable", exc.code
        if spec["experimental"] and not authorized:
            status, detail = "locked", "requires enable_research_version_selection"
        options["teaching"].append({"value": key, "label": spec["label"], "experimental": spec["experimental"], "status": status, "detail": detail})
    for key, spec in research_versions.ASSESSMENT_BANKS.items():
        status, detail = "available", ""
        try:
            research_versions.verify_bank(key, compiled)
        except research_versions.SelectionError as exc:
            status, detail = "unavailable", exc.code
        if spec["experimental"] and not authorized:
            status, detail = "locked", "requires enable_research_version_selection"
        options["assessment"].append({"value": key, "label": spec["label"], "experimental": spec["experimental"], "status": status, "detail": detail})
    return {"enabled": authorized, "options": options, "default_teaching": research_versions.DEFAULT_TEACHING,
            "default_bank": research_versions.DEFAULT_BANK, "environment": application.settings.app_environment}


def _selection_http_error(exc) -> HTTPException:
    status = {"UNAUTHORIZED": 403, "AUDIT_WRITE_FAILED": 503}.get(exc.code, 422)
    return HTTPException(status_code=status, detail=str(exc))


class ParticipantApplication:
    """One browser-facing participant bound to one trusted app process at a time."""

    def __init__(self, catalog, settings: Settings, execution: AIExecutionRuntime | None = None):
        self.settings = settings
        self.factory = make_session_factory(settings.database_url)
        self.execution = execution or AIExecutionRuntime(SessionRuntime(catalog), OpenAICompatibleClient(settings), settings)

    def _active_capture_run_id(self, db) -> uuid.UUID | None:
        """Validate host recorder independently of candidate-study development mode."""
        capture_run_id, reason = inspect_active_capture(
            self.settings.research_data_dir,
            required_streams=self.settings.required_capture_streams,
            heartbeat_max_age_seconds=self.settings.active_capture_max_age_seconds,
        )
        if capture_run_id is None:
            logger.warning("Capture-required enrollment blocked: %s", reason)
            return None
        if db.scalar(select(Session.id).where(Session.capture_run_id == capture_run_id)):
            logger.warning("Capture-required enrollment blocked: capture run already assigned")
            return None
        return capture_run_id

    def activate(self, institutional_id: str, *, age: int | None = None,
                 gender: str | None = None, educational_qualification: str | None = None,
                 consent_acknowledged_at: str | None = None) -> uuid.UUID | None:
        normalized = institutional_id.strip()
        if not normalized:
            return None
        with self.factory() as db:
            if db.scalar(select(Session.id).where(Session.institutional_id == normalized)):
                return None
            # Capture policy and candidate-study development mode are orthogonal.
            # Recorded development requires the same recorder marker as research.
            requires_capture = self.settings.require_active_capture
            capture_run_id = self._active_capture_run_id(db) if requires_capture else None
            if requires_capture and capture_run_id is None: return None
            active = db.scalar(select(ActiveStudyVersion).order_by(ActiveStudyVersion.activated_at.desc()))
            if active is None: return None
            compiled = self.execution.runtime.catalog.load(db, active.study_version_id)
            # CHANGED: deploy the full reviewed course only by deliberate feature toggle.
            unified = bool(compiled.authored.get("v051", {}).get("candidate_only")
                           and getattr(self.settings, "enable_v051_unified_study", False))
            if compiled.authored.get("v051", {}).get("candidate_only") and not unified:
                return None
            # Candidate F1 v0.4 is development-only.  The source status is not
            # transformed by this switch; production startup fails closed.
            if (compiled.authored.get("v04") and not self.settings.enable_f1_v04_development):
                return None
            consent_timestamp = consent_acknowledged_at or datetime.now(timezone.utc).isoformat()
            try:
                session = self.execution.runtime.create_session(
                    db, active.study_version_id,
                    build_id=self.settings.app_build_id,
                    institutional_id=normalized,
                    capture_run_id=capture_run_id,
                    runtime_config={
                        "f1_v04_development_enabled": self.settings.enable_f1_v04_development,
                        "unified_controlled_study": unified,  # CHANGED
                        "controlled_c11_pilot": unified,  # CHANGED
                        "controlled_c1_full_pilot": unified,  # CHANGED
                        # Opt-in is decided once, here, and stamped on the session (default off).
                        **conversation_context_snapshot_entry(
                            unified and getattr(self.settings, "enable_c1_conversation_context", False)),
                        # Same opt-in rule for the (default-off, limit-free) C1 Tutor word-cap mechanism.
                        **tutor_word_cap.snapshot_entry(
                            unified and getattr(self.settings, "enable_c1_tutor_word_caps", False),
                            getattr(self.settings, "c1_tutor_word_caps", None)),
                        "capture_required_at_join": requires_capture,
                        "capture_required_streams": self.settings.required_capture_streams if requires_capture else "none",
                        "capture_heartbeat_max_age_seconds": self.settings.active_capture_max_age_seconds if requires_capture else None,
                        "consent_acknowledged": True,
                        "consent_acknowledged_at": consent_timestamp,
                    },
                    commit=False,
                )
                # Kept off prompt-visible runtime configuration and protocol events.
                session.age = age
                session.gender = gender
                session.educational_qualification = educational_qualification
                self.execution.runtime._event(
                    db, session, "PARTICIPANT_ENTERED",
                    {
                        "entry_method": "INSTITUTIONAL_ID",
                        "study_information_acknowledged": True,
                        "consent_acknowledged_at": consent_timestamp,
                    },
                    session.current_attempt_id,
                )
                db.commit()
            except IntegrityError:
                db.rollback()
                return None
            return session.id

    def deactivate(self, browser_session):
        active_session_id = self.require(browser_session)
        if active_session_id is not None:
            with self.factory() as db:
                session = db.get(Session, active_session_id)
                if session:
                    self.execution.runtime._event(db, session, "PARTICIPANT_EXITED", {}, session.current_attempt_id)
                    db.commit()
        browser_session.pop("participant_session_id", None)

    def require(self, browser_session) -> uuid.UUID | None:
        raw_id = browser_session.get("participant_session_id")
        if not raw_id:
            return None
        try: session_id=uuid.UUID(str(raw_id))
        except (ValueError, TypeError): return None
        with self.factory() as db:
            return session_id if db.get(Session, session_id) else None

    def _transition_ids(self, db, session: Session) -> list[str]:
        return list(self.execution.runtime._compiled(db, session).protocol["transition_ids"])

    def view(self, session_id, selected_section: int | None = None):
        """Build a participant-safe projection with no research-only fields."""
        with self.factory() as db:
            session = db.get(Session, session_id)
            if not session:
                return None
            compiled = self.execution.runtime._compiled(db, session)
            transition_ids = list(compiled.protocol["transition_ids"])
            f1_study = is_f1_study(compiled)
            v051_candidate = self.execution.runtime._v051(compiled)
            attempts = db.scalars(
                select(Attempt).where(Attempt.session_id == session.id).order_by(Attempt.assigned_at, Attempt.sequence_in_transition)
            ).all()
            attempts_by_transition: dict[str, list[Attempt]] = defaultdict(list)
            for attempt in attempts:
                attempts_by_transition[attempt.transition_id].append(attempt)
            assessments = db.scalars(
                select(AssessmentInstance).where(AssessmentInstance.session_id == session.id)
            ).all()
            assessments_by_attempt = {item.attempt_id: item for item in assessments}
            attempt_ids = [attempt.id for attempt in attempts]
            progress_by_attempt: dict[uuid.UUID, list[SubsectionProgress]] = defaultdict(list)
            if attempt_ids and v051_candidate:
                for progress in db.scalars(select(SubsectionProgress).where(SubsectionProgress.attempt_id.in_(attempt_ids))).all():
                    progress_by_attempt[progress.attempt_id].append(progress)
            messages = db.scalars(
                select(Message).where(Message.attempt_id.in_(attempt_ids)).order_by(Message.attempt_id, Message.sequence_no)  # durable sequence_no, never clock timestamps, orders a transcript
            ).all() if attempt_ids else []
            messages_by_attempt: dict[uuid.UUID, list[Message]] = defaultdict(list)
            for message in messages:
                messages_by_attempt[message.attempt_id].append(message)
            events = db.scalars(
                select(ProtocolEvent).where(ProtocolEvent.session_id == session.id).order_by(ProtocolEvent.sequence_no)
            ).all()
            completed_outcomes = {
                event.payload.get("transition_id"): event.payload.get("scientific_outcome")
                for event in events if event.event_type == "SECTION_COMPLETED" and event.payload.get("transition_id")
            }
            completed_transition_ids = set(completed_outcomes)
            # The recap is post-assessment material, authorized only by an
            # already-persisted SECTION_COMPLETED PASSED outcome. Never show it
            # on a failed attempt, administrative UNRESOLVED continuation, or
            # other study types. It is identical for all three pedagogies.

            if session.current_transition_id in transition_ids:
                current_index = transition_ids.index(session.current_transition_id)
            elif completed_transition_ids:
                current_index = max(transition_ids.index(item) for item in completed_transition_ids if item in transition_ids)
            else:
                current_index = 0
            requested_index = current_index if selected_section is None else selected_section - 1
            master_entry = (session.runtime_config_snapshot or {}).get("master_console_entry_section") \
                if is_master_session(session) else None
            master_start = transition_ids.index(master_entry) if master_entry in transition_ids else 0
            if (requested_index < master_start or requested_index < 0
                    or requested_index >= len(transition_ids) or requested_index > current_index):
                requested_index = current_index
            selected_transition_id = transition_ids[requested_index]
            is_current = requested_index == current_index

            sections = []
            for index, transition_id in enumerate(transition_ids):
                if transition_id in completed_transition_ids:
                    state = "unresolved" if completed_outcomes.get(transition_id) == "UNRESOLVED" else "completed"
                elif index == current_index and session.phase != "TERMINAL":
                    state = "current"
                elif index < master_start:
                    state = "skipped"
                elif index < current_index:
                    state = "completed"
                else:
                    state = "locked"
                sections.append({"number": index + 1, "state": state,
                                 "enabled": index <= current_index and state != "skipped"})

            current_attempt = db.get(Attempt, session.current_attempt_id) if session.current_attempt_id else None
            section_titles = {item["id"]: item["title"] for item in compiled.authored.get("v051", {}).get("scientific", {}).get("curriculum.yaml", {}).get("sections", [])}
            subsection_titles = {item["id"]: item["title"] for item in compiled.authored.get("v051", {}).get("scientific", {}).get("curriculum.yaml", {}).get("subsections", [])}
            timeline = []
            for attempt in attempts_by_transition[selected_transition_id]:
                timeline.append({
                    "kind": "activity",
                    "label": f"Teaching activity {attempt.sequence_in_transition}",
                    "activity_number": attempt.sequence_in_transition,
                    "timestamp": in_research_timezone(attempt.assigned_at),
                })
                marked_subsection = None
                move_visuals = project_move_visuals(messages_by_attempt[attempt.id])
                for message in messages_by_attempt[attempt.id]:
                    subsection_id = (message.instructional_trace or {}).get("subsection_id") if v051_candidate else None
                    if subsection_id and subsection_id != marked_subsection:
                        timeline.append({"kind": "subsection", "label": subsection_titles[subsection_id],
                                         "title": subsection_titles[subsection_id], "subsection_id": subsection_id})
                        marked_subsection = subsection_id
                    timeline.append({
                        "kind": "message",
                        "role": message.role,
                        "content": message.content_text,
                        "sequence_no": message.sequence_no,
                        "timestamp": in_research_timezone(message.created_at),
                        "visual": (move_visuals.get(message.sequence_no)
                            if message.role == "TUTOR" and v051_candidate and
                            (session.runtime_config_snapshot or {}).get("controlled_c11_pilot") else None),
                    })
                assessment = assessments_by_attempt.get(attempt.id)
                if assessment and assessment.status == "CLOSED":
                    timeline.append({"kind": "assessment", "label": "Assessment completed", "timestamp": in_research_timezone(assessment.closed_at)})
            if selected_transition_id in completed_transition_ids:
                completed_event = next(
                    event for event in reversed(events)
                    if event.event_type == "SECTION_COMPLETED" and event.payload.get("transition_id") == selected_transition_id
                )
                outcome = completed_event.payload.get("scientific_outcome")
                timeline.append({"kind": "section", "label": "Section ended — transition unresolved" if outcome == "UNRESOLVED" else "Section completed", "timestamp": in_research_timezone(completed_event.occurred_at)})

            current_assessment = assessments_by_attempt.get(current_attempt.id) if current_attempt else None
            v051_subsections = _v051_subsection_projection(
                compiled, current_attempt, progress_by_attempt.get(current_attempt.id, []) if current_attempt and is_current else []
            )
            active_subsection = next((item for item in v051_subsections if item["state"] == "ACTIVE"), None)
            active_progress = next((row for row in progress_by_attempt.get(current_attempt.id, []) if row.status == "ACTIVE"), None) if current_attempt else None
            # CHANGED: the frontend's existing Next button serves every C1--C4 move.
            controlled_c11 = (_controlled.state(active_progress)
                              if active_progress and _controlled.is_controlled(active_progress) else None)
            if isinstance(controlled_c11, dict) and current_attempt:
                controlled_c11 = {**controlled_c11, "is_final_move": (
                    controlled_c11.get("move_index") == len(_controlled.moves(active_progress)) - 1
                ), "is_section_final_move": (  # CHANGED: PAAS label on final subsection
                    controlled_c11.get("move_index") == len(_controlled.moves(active_progress)) - 1
                    and active_progress.subsection_id == list(
                        _controlled.contract(_controlled.section_of(active_progress))["subsections"]
                    )[-1]
                )}
            delivery_exception = any(item["state"] == "DELIVERY_EXCEPTION" for item in v051_subsections)
            latest = db.scalar(
                select(LLMCall).where(LLMCall.session_id == session.id).order_by(LLMCall.started_at.desc())
            )
            # Assessment construction is an orchestrated operation.  Its child
            # Writer/Reviewer rows are audit records, not the participant's
            # retry target; a successful child must not hide a failed parent.
            build = db.scalar(select(LLMCall).where(
                LLMCall.assessment_instance_id == current_assessment.id,
                LLMCall.purpose == "ASSESSMENT_BUILD",
            ).order_by(LLMCall.started_at.desc())) if current_assessment and current_assessment.status == "GENERATING" else None
            # Paas is a human-response gate, not an LLM operation. An older
            # failed Tutor call must never cover its form with a Retry panel.
            operation = None if session.phase in ("PAAS_PENDING", "SECTION_COMPLETE", "TERMINAL") else (build or latest)
            stale = bool(
                operation and operation.status in ("STARTED", "SENDING")
                and datetime.now(timezone.utc) - operation.started_at
                >= timedelta(seconds=self.settings.llm_request_timeout_seconds + self.settings.llm_stale_grace_seconds)
            )
            pending = bool(operation and operation.status in ("STARTED", "SENDING", "RECEIVED") and operation.error_class != "APPLICATION_FAILURE" and not stale)
            retryable = bool(operation and (operation.status in ("FAILED", "INVALID_OUTPUT") or operation.error_class in ("REVIEW_HOLD", "APPLICATION_FAILURE") or stale))
            technical_hold = bool(operation and operation.status == "TECHNICAL_HOLD")
            now = session.ended_at or datetime.now(timezone.utc)
            if now.tzinfo is None:
                now = now.replace(tzinfo=timezone.utc)
            started_at = session.started_at
            if started_at is not None and started_at.tzinfo is None:
                started_at = started_at.replace(tzinfo=timezone.utc)  # naive DB values are stored as UTC
            elapsed_seconds = max(0, int((now - started_at).total_seconds())) if started_at else 0

            return {
                "id": session.id,
                "phase": session.phase,
                "status": session.status,
                "section_number": requested_index + 1,
                "section_count": len(transition_ids),
                "section_title": section_titles.get(selected_transition_id),
                "sections": sections,
                "is_current": is_current,
                "is_read_only": not is_current or session.phase == "TERMINAL",
                "is_final_section": current_index == len(transition_ids) - 1,
                "section_scientific_outcome": completed_outcomes.get(selected_transition_id),
                "transition_summary": post_pass_transition_summary(
                    f1_v04=bool(f1_study and (compiled.authored.get("v04") or compiled.authored.get("v051"))),
                    is_current=is_current,
                    phase=session.phase,
                    outcome=completed_outcomes.get(selected_transition_id),
                    transition_id=selected_transition_id,
                ),
                "timeline": timeline,
                "attempt_status": current_attempt.status if current_attempt and is_current else None,
                "paas_instrument": instrument_snapshot() if is_current and session.phase == "PAAS_PENDING" else None,
                "nasa_tlx_instrument": nasa_tlx_snapshot() if is_current and session.phase == "PAAS_PENDING" else None,
                "activity_number": current_attempt.sequence_in_transition if current_attempt and is_current else None,
                "v051_subsections": v051_subsections,
                "active_subsection": active_subsection,
                "controlled_c11": controlled_c11,
                "delivery_exception": delivery_exception,
                "assessment_prompt": (
                    current_assessment.prompt_snapshot
                    if current_assessment and current_assessment.status == "ACTIVE" and is_current else None
                ),
                "f1_public_assessment": (
                    public_projection(current_assessment)
                    if f1_study and current_assessment and current_assessment.status == "ACTIVE" and is_current and is_deliverable_f1(current_assessment, self.settings, v051_candidate) else None
                ),
                "f1_assessment_submitted": bool(
                    f1_study and current_assessment and current_assessment.status == "AWAITING_EVALUATION" and is_f1_frozen(current_assessment) and is_current
                ),
                "f1_assessment_unavailable": bool(
                    f1_study and current_assessment and current_assessment.status == "ACTIVE" and is_current
                    and not is_deliverable_f1(current_assessment, self.settings, v051_candidate)
                ),
                "pending": pending,
                "pending_status": operation.status if pending else None,
                "retryable": retryable,
                "technical_hold": technical_hold,
                "failed_purpose": operation.purpose if retryable else None,
                "started_at": in_research_timezone(session.started_at),
                "ended_at": in_research_timezone(session.ended_at),
                "elapsed_seconds": elapsed_seconds,
            }

    async def run_operation(self, call_id):
        try:
            with self.factory() as db:
                await self.execution.execute(db, call_id)
        except Exception as exc:
            with self.factory() as db:
                call = db.get(LLMCall, call_id)
                if call and call.status == "RECEIVED":
                    # Provider output is durable.  Keep it in the recovery queue
                    # so retry applies the same response without another send.
                    call.error_class = "APPLICATION_FAILURE"
                    call.error_message = str(exc)[:4000]
                    db.commit()
                elif call and call.status in ("STARTED", "SENDING"):
                    call.status = "FAILED"
                    call.error_class = "APPLICATION_ERROR"
                    call.error_message = str(exc)[:4000]
                    call.completed_at = datetime.now(timezone.utc)
                    db.commit()

    async def recover_persisted_operations(self):
        with self.factory() as db:
            # The assessment build is a persisted orchestrator, not an external
            # request.  Resume it after applying any saved role responses.
            build_ids = list(db.scalars(select(LLMCall.id).where(LLMCall.status == "STARTED", LLMCall.purpose == "ASSESSMENT_BUILD")).all())
            started = db.scalars(select(LLMCall).where(LLMCall.status.in_(("STARTED", "SENDING")), LLMCall.purpose != "ASSESSMENT_BUILD")).all()
            for call in started:
                call.status = "FAILED"
                call.error_class = "PROCESS_INTERRUPTED"
                call.error_message = "The application restarted before this operation completed."
                call.completed_at = datetime.now(timezone.utc)
            received_ids = list(db.scalars(select(LLMCall.id).where(LLMCall.status == "RECEIVED")).all())
            db.commit()
        for call_id in received_ids:
            await self.run_operation(call_id)
        for call_id in build_ids:
            await self.run_operation(call_id)
        # Reconcile installations upgraded from the former split commit path.
        # Locking the session makes repeated startup recovery idempotent.
        with self.factory() as db:
            generating = db.scalars(select(AssessmentInstance).where(AssessmentInstance.status == "GENERATING")).all()
            orphaned=[]
            for assessment in generating:
                session=db.scalar(select(Session).where(Session.id==assessment.session_id).with_for_update())
                existing=db.scalar(select(LLMCall.id).where(LLMCall.assessment_instance_id==assessment.id,LLMCall.purpose=="ASSESSMENT_BUILD").order_by(LLMCall.started_at.desc()))
                if existing is None and session and session.phase=="ASSESSMENT_GENERATING":
                    orphaned.append(self.execution.reserve_assessment(db,session.id,assessment.id,commit=False))
            db.commit()
        for call_id in orphaned:
            await self.run_operation(call_id)

    @staticmethod
    def _request_hash(action_type: str, payload: dict) -> str:
        canonical = json.dumps({"action_type": action_type, "payload": payload}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def reserve_idempotent(self, db, session_id, action_type, idempotency_key, payload, reserve, result_type="LLMCall"):
        key = idempotency_key.strip()
        if not key or len(key) > 200:
            raise ValueError("invalid idempotency key")
        request_hash = self._request_hash(action_type, payload)
        session = db.scalar(select(Session).where(Session.id == session_id).with_for_update())
        if session is None:
            raise ValueError("session does not exist")
        existing = db.scalar(select(IdempotencyRecord).where(
            IdempotencyRecord.session_id == session_id,
            IdempotencyRecord.action_type == action_type,
            IdempotencyRecord.idempotency_key == key,
        ))
        if existing:
            if existing.request_hash != request_hash:
                raise ValueError("idempotency key was already used for a different request")
            return existing.result_object_id, False
        record = IdempotencyRecord(
            session_id=session_id,
            action_type=action_type,
            idempotency_key=key,
            request_hash=request_hash,
            result_object_type=result_type,
            response_snapshot={"state": "RESERVING"},
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=self.settings.idempotency_retention_seconds),
        )
        db.add(record); db.flush()
        try:
            # Callback mutations (notably the learner message inserted while a
            # Tutor turn is reserved) must disappear when reservation rejects.
            # The outer idempotency row survives as an audited rejection.
            with db.begin_nested():
                call_id = reserve()
        except Exception:
            record.response_snapshot = {"state": "REJECTED"}
            db.commit()
            raise
        record.result_object_id = call_id
        record.response_snapshot = {"state": "RESERVED", "object_id": str(call_id), "object_type": result_type}
        db.commit()
        return call_id, True

    def render_main(self, request: Request, session_id, status_code=200, selected_section=None):
        view = self.view(session_id, selected_section)
        if view is None:
            return RedirectResponse("/join", status_code=303)
        return templates.TemplateResponse(
            request, "partials/session_main.html", {"view": view, "new_key": str(uuid.uuid4()), "settings": self.settings}, status_code=status_code
        )

    def render_tutor_composer(self, request: Request, session_id):
        view = self.view(session_id)
        if view is None:
            return RedirectResponse("/join", status_code=303)
        return templates.TemplateResponse(
            request, "partials/tutor_composer.html", {"view": view, "new_key": str(uuid.uuid4()), "settings": self.settings}
        )


def participant_router(application: ParticipantApplication) -> APIRouter:
    router = APIRouter()

    @router.get("/", response_class=HTMLResponse)
    @router.get("/join", response_class=HTMLResponse)
    async def join_page(request: Request):
        return templates.TemplateResponse(request, "join.html", {
            "error": None, "settings": application.settings,
            "consented": False, "consent_acknowledged_at": "",
        })

    @router.post("/join/consent")
    async def join_consent(request: Request):
        try:
            payload = await request.json()
        except (ValueError, json.JSONDecodeError):
            payload = {}
        acknowledged = payload.get("acknowledged") if isinstance(payload, dict) else None
        if acknowledged == "yes":
            try:
                parsed_ts = _parse_consent_timestamp(payload.get("consent_acknowledged_at"))
            except ValueError:
                parsed_ts = None
            consent_ts = parsed_ts or datetime.now(timezone.utc).isoformat()
            request.session["join_consent_acknowledged"] = True
            request.session["join_consent_acknowledged_at"] = consent_ts
            return {"consented": True, "consent_acknowledged_at": consent_ts}
        request.session.pop("join_consent_acknowledged", None)
        request.session.pop("join_consent_acknowledged_at", None)
        return {"consented": False}

    @router.post("/join", response_class=HTMLResponse)
    async def join(request: Request, institutional_id: str = Form(..., max_length=200),
                   age: str = Form(...), gender: str = Form(...),
                   educational_qualification: str = Form(...), acknowledged: str = Form(...),
                   consent_acknowledged_at: str | None = Form(default=None)):
        consented = acknowledged == "yes"
        parsed_consent_at = None
        try:
            participant_id, parsed_age, parsed_gender, parsed_qualification = _validate_join_details(
                institutional_id, age, gender, educational_qualification, acknowledged
            )
            parsed_consent_at = _parse_consent_timestamp(consent_acknowledged_at) or _parse_consent_timestamp(
                request.session.get("join_consent_acknowledged_at")
            )
        except ValueError as exc:
            return templates.TemplateResponse(request, "join.html", {
                "error": str(exc), "settings": application.settings,
                "consented": consented, "consent_acknowledged_at": consent_acknowledged_at or "",
            }, status_code=422)
        activate_kwargs = {
            "age": parsed_age,
            "gender": parsed_gender,
            "educational_qualification": parsed_qualification,
        }
        if parsed_consent_at is not None:
            activate_kwargs["consent_acknowledged_at"] = parsed_consent_at
        session_id = application.activate(participant_id, **activate_kwargs)
        if session_id is None:
            message = "The study is not ready yet. Please contact the researcher." if getattr(application.settings, "require_active_capture", False) else "This participant cannot start a new study session. Please contact the researcher."
            return templates.TemplateResponse(request, "join.html", {
                "error": message, "settings": application.settings,
                "consented": consented, "consent_acknowledged_at": parsed_consent_at or "",
            }, status_code=403)
        request.session.pop("join_consent_acknowledged", None)
        request.session.pop("join_consent_acknowledged_at", None)
        request.session["participant_session_id"] = str(session_id)
        return RedirectResponse("/session", status_code=303)

    @router.get("/internal/master", response_class=HTMLResponse)
    async def master_console_page(request: Request):
        if not _master_console_enabled(application.settings):
            raise HTTPException(status_code=404)
        csrf = _master_console_csrf(request)
        latest = None
        _, capture_reason = inspect_active_capture(
            application.settings.research_data_dir,
            required_streams=application.settings.required_capture_streams,
            heartbeat_max_age_seconds=application.settings.active_capture_max_age_seconds,
        )
        raw = request.session.get("master_console_latest_session_id")
        if raw:
            try:
                with application.factory() as db:
                    latest_candidate = db.get(Session, uuid.UUID(raw))
                    if is_master_session(latest_candidate):
                        try:
                            pin = research_versions.session_pin(latest_candidate)
                            configuration = pin["configuration_label"] if pin else "Teaching: V3 | Assessment: original bank (no research pin; default)"
                        except research_versions.SelectionError as exc:
                            configuration = f"INVALID PIN ({exc.code})"
                        latest = {"id": str(latest_candidate.id),
                                  "section": latest_candidate.current_transition_id,
                                  "phase": latest_candidate.phase, "configuration": configuration}
            except (ValueError, TypeError):
                pass
        with application.factory() as db_for_selector:
            version_for_selector = _internal_v051_candidate(db_for_selector, application.settings)
            research_context = _research_selector_context(application, db_for_selector, version_for_selector)
        return templates.TemplateResponse(request, "internal/master.html", {
            "csrf": csrf,
            "sections": SECTIONS, "pedagogies": PEDAGOGIES, "sets": SETS,
            "capture_status": capture_reason, "latest": latest,
            "research": research_context,
        }, headers={"Cache-Control": "no-store"})

    @router.post("/internal/master/launch")
    async def master_console_launch(request: Request):
        if not _master_console_enabled(application.settings):
            raise HTTPException(status_code=404)
        form = await request.form()
        section, pedagogy, mode = (form.get(key) for key in ("section", "pedagogy", "mode"))
        assessment_set = form.get("assessment_set", "random")
        csrf = form.get("csrf", "")
        teaching_version = form.get("teaching_version") or None
        assessment_bank = form.get("assessment_bank") or None
        if not all(isinstance(value, str) and len(value) <= 40
                   for value in (section, pedagogy, mode, assessment_set, csrf)):
            raise HTTPException(status_code=422, detail="invalid console form")
        if not all(value is None or (isinstance(value, str) and len(value) <= 40) for value in (teaching_version, assessment_bank)):
            raise HTTPException(status_code=422, detail="invalid console form")
        if not _master_console_csrf_valid(request.session, csrf):
            raise HTTPException(status_code=403, detail="invalid console form token")
        try:
            with application.factory() as db:
                version = _internal_v051_candidate(db, application.settings)
                if version is None:
                    raise ValueError("the configured immutable study revision is not registered")
                # Phase 4.3: independent teaching-contract / assessment-bank selection, authorized and audited server-side.  The
                # CSRF check and the development-environment gate above are the channel authorization; the selector setting is the
                # explicit experimental authorization.  No field from a learner route ever reaches this code.
                browser_id = request.session.get("operator_browser_id")
                if not isinstance(browser_id, str):
                    browser_id = request.session["operator_browser_id"] = secrets.token_urlsafe(8)
                operator = research_versions.operator_identity(
                    "master_console", credential=browser_id, authentication="development_environment_gate_with_csrf_no_individual_login")
                compiled = application.execution.runtime.catalog.load(db, version.id)
                selection = research_versions.select_for_new_session(
                    teaching=teaching_version, bank=assessment_bank, settings=application.settings, operator=operator, compiled=compiled)
                created = create_master_session(
                    db, application.execution.runtime, version.id, section=section,
                    pedagogy=pedagogy, mode=mode, assessment_set=assessment_set,
                    build_id=application.settings.app_build_id,
                    selection=selection, operator=operator, research_dir=application.settings.research_data_dir,
                    environment=application.settings.app_environment,
                )
                created_id = str(created.id)
        except research_versions.SelectionError as exc:
            raise _selection_http_error(exc) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        request.session["participant_session_id"] = created_id
        request.session["master_console_latest_session_id"] = created_id
        return RedirectResponse("/session", status_code=303,
                                headers={"Cache-Control": "no-store"})

    @router.get("/internal/master/trace/{session_id}")
    async def master_console_trace(request: Request, session_id: uuid.UUID):
        if not _master_console_enabled(application.settings):
            raise HTTPException(status_code=404)
        with application.factory() as db:
            record = db.get(Session, session_id)
            if not is_master_session(record):
                raise HTTPException(status_code=404)
        from solo_harness.research_export import build_session_export
        document = build_session_export(
            application.settings.database_url, session_id,
            research_data_root=application.settings.research_data_dir,
        )
        # Include session-local telemetry when present. Never traverse outside
        # the authorized session directory or pull in other participants' data.
        output = io.BytesIO()
        included = []
        omitted = []
        limit_bytes = 64 * 1024 * 1024
        total = 0
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as bundle:
            export_bytes = json.dumps(document, indent=2, ensure_ascii=False, sort_keys=True).encode("utf-8")
            bundle.writestr("session_export.json", export_bytes)
            included.append({"path": "session_export.json", "sha256": hashlib.sha256(export_bytes).hexdigest()})
            base = (application.settings.research_data_dir / str(session_id)).resolve()
            if base.is_dir():
                for file in sorted(base.rglob("*")):
                    if not file.is_file() or file.is_symlink() or not file.resolve().is_relative_to(base):
                        continue
                    relative = file.relative_to(base).as_posix()
                    size = file.stat().st_size
                    if total + size > limit_bytes:
                        omitted.append({"path": relative, "reason": "64 MiB artifact limit"})
                        continue
                    body = file.read_bytes()
                    path = f"session_artifacts/{relative}"
                    bundle.writestr(path, body)
                    included.append({"path": path, "sha256": hashlib.sha256(body).hexdigest()})
                    total += len(body)
            bundle.writestr("manifest.json", json.dumps({
                "schema": "ekagra.master_console_trace.v1",
                "session_id": str(session_id), "synthetic_dev_session": True,
                "artifacts_included": included, "artifacts_omitted": omitted,
                "note": "Capture-run files outside this session directory are referenced by the session export, not embedded.",
            }, indent=2, sort_keys=True))
        output.seek(0)
        return StreamingResponse(output, media_type="application/zip", headers={
            "Content-Disposition": f'attachment; filename="EKAGRAAI_DEV_TRACE_{session_id}.zip"',
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
        })

    @router.post("/internal/v051/session")
    async def internal_v051_session(request: Request, x_ekagra_internal_test_token: str | None = Header(None),
                                    x_ekagra_internal_pedagogy: str | None = Header(None),
                                    x_ekagra_internal_full_c1: str | None = Header(None),
                                    x_ekagra_internal_unified: str | None = Header(None),
                                    x_ekagra_internal_teaching_version: str | None = Header(None),
                                    x_ekagra_internal_assessment_bank: str | None = Header(None)):  # CHANGED
        """Opt-in staff-only candidate entry point; ordinary enrollment never calls it."""
        if not _internal_v051_access_enabled(application.settings, x_ekagra_internal_test_token):
            raise HTTPException(status_code=404)
        with application.factory() as db:
            version = _internal_v051_candidate(db, application.settings)
            if version is None:
                raise HTTPException(status_code=404)
            # Phase 4.3: optional research-version selection.  Authorized by the same shared-secret check as the route itself PLUS the explicit
            # selector setting; absent headers = the ordinary behaviour of this route (no pin, V3 + original bank).
            selection = operator = None
            if x_ekagra_internal_teaching_version or x_ekagra_internal_assessment_bank:
                operator = research_versions.operator_identity("internal_v051_api", credential=x_ekagra_internal_test_token,
                                                               authentication="shared_secret_header")
                try:
                    selection = research_versions.select_for_new_session(
                        teaching=x_ekagra_internal_teaching_version or None, bank=x_ekagra_internal_assessment_bank or None,
                        settings=application.settings, operator=operator, compiled=application.execution.runtime.catalog.load(db, version.id))
                except research_versions.SelectionError as exc:
                    raise _selection_http_error(exc) from exc
            unified = x_ekagra_internal_unified == "true"  # CHANGED
            full_c1 = (getattr(application.settings, "enable_controlled_c1_full_pilot", False)
                       or x_ekagra_internal_full_c1 == "true" or unified)
            session = application.execution.runtime.create_v051_internal_test_session(
                db, version.id, commit=(selection is None),
                controlled_c11_pilot=(getattr(application.settings, "enable_controlled_c11_pilot", False) or full_c1),
                controlled_c1_full_pilot=full_c1,
                initial_pedagogy_id=x_ekagra_internal_pedagogy,
                unified_controlled_study=unified,  # CHANGED
                c1_conversation_context=bool(full_c1 and getattr(application.settings, "enable_c1_conversation_context", False)),
                c1_tutor_word_caps=(getattr(application.settings, "c1_tutor_word_caps", None)
                                    if full_c1 and getattr(application.settings, "enable_c1_tutor_word_caps", False) else None),
            )
            # The browser handoff is a one-use capability.  A session UUID alone
            # is never enough to attach to a staff-created pilot session.
            handoff_token = secrets.token_urlsafe(32)
            session.runtime_config_snapshot = {**(session.runtime_config_snapshot or {}),
                "internal_v051_browser_handoff_sha256": hashlib.sha256(handoff_token.encode("utf-8")).hexdigest()}
            if selection is not None:
                try:
                    research_versions.pin_and_record(db, application.execution.runtime, session, session.current_attempt_id, selection,
                                                     operator=operator, environment=application.settings.app_environment,
                                                     research_dir=application.settings.research_data_dir)
                except research_versions.SelectionError as exc:
                    db.rollback()
                    raise _selection_http_error(exc) from exc
            db.commit()
        request.session["participant_session_id"] = str(session.id)
        response = RedirectResponse("/session", status_code=303)
        response.headers["X-Ekagra-Internal-Open-Path"] = (
            f"/internal/v051/session/{session.id}/open?handoff={handoff_token}")
        return response

    @router.get("/internal/v051/session/{session_id}/open")
    async def open_internal_v051_session(request: Request, session_id: uuid.UUID,
                                         x_ekagra_internal_test_token: str | None = Header(None), handoff: str | None = None):
        """Attach a browser to an already-created internal candidate session only."""
        staff_authorized = _internal_v051_access_enabled(application.settings, x_ekagra_internal_test_token)
        if not staff_authorized and not handoff:
            raise HTTPException(status_code=404)
        # CHANGED: permit staff-created unified C1--C4 handoffs as well as old pilots.
        if not (getattr(application.settings, "enable_controlled_c11_pilot", False)
                or getattr(application.settings, "enable_controlled_c1_full_pilot", False)
                or getattr(application.settings, "enable_v051_internal_testing", False)):
            raise HTTPException(status_code=404)
        with application.factory() as db:
            session = db.get(Session, session_id)
            snapshot = session.runtime_config_snapshot if session else None
            if not (isinstance(snapshot, dict) and snapshot.get("internal_v051_testing")
                    and snapshot.get("controlled_c11_pilot")):
                raise HTTPException(status_code=404)
            if not staff_authorized:
                expected = snapshot.get("internal_v051_browser_handoff_sha256")
                actual = hashlib.sha256(handoff.encode("utf-8")).hexdigest()
                if not isinstance(expected, str) or not secrets.compare_digest(expected, actual):
                    raise HTTPException(status_code=404)
                session.runtime_config_snapshot = {key: value for key, value in snapshot.items()
                                                   if key != "internal_v051_browser_handoff_sha256"}
                db.commit()
        request.session["participant_session_id"] = str(session_id)
        return RedirectResponse("/session", status_code=303)

    @router.post("/leave")
    async def leave(request: Request):
        application.deactivate(request.session)
        return RedirectResponse("/join", status_code=303)

    def render_session(request: Request, session_id, selected_section=None):
        view = application.view(session_id, selected_section)
        return templates.TemplateResponse(request, "session.html", {"view": view, "new_key": str(uuid.uuid4()), "settings": application.settings})

    @router.get("/session", response_class=HTMLResponse)
    async def session_page(request: Request):
        session_id = application.require(request.session)
        if not session_id:
            return RedirectResponse("/join", status_code=303)
        return render_session(request, session_id)

    @router.get("/session/sections/{section_number}", response_class=HTMLResponse)
    async def section_page(request: Request, section_number: int):
        session_id = application.require(request.session)
        if not session_id:
            return RedirectResponse("/join", status_code=303)
        current = application.view(session_id)
        return render_session(request, session_id, None if current and current["pending"] else section_number)

    @router.get("/session/operation", response_class=HTMLResponse)
    async def operation(request: Request, x_ekagra_subsection: str | None = Header(None)):
        session_id = application.require(request.session)
        if not session_id:
            return RedirectResponse("/join", status_code=303)
        # A pending operation has no participant-visible change. Returning 204
        # preserves the existing chat DOM and its user-selected scroll position.
        if (view := application.view(session_id)) and not _operation_refresh_required(
            view["pending"], x_ekagra_subsection,
            view["active_subsection"]["id"] if view["active_subsection"] else None,
        ):
            return Response(status_code=204)
        return application.render_main(request, session_id)

    @router.post("/session/telemetry/rrweb")
    async def rrweb_telemetry(request: Request):
        session_id = application.require(request.session)
        if not session_id:
            return {"accepted": False}
        try:
            data = await request.json()
            run = uuid.UUID(str(data.get("browser_run_id")))
            metadata = data.get("run_metadata")
            if not isinstance(metadata, dict) or metadata.get("browser_run_id") != str(run):
                raise ValueError("invalid run metadata")
            ensure_browser_manifest(application.settings.research_data_dir, session_id, run, metadata)
            result = append_rrweb_batch(application.settings.research_data_dir, session_id, data)
            return result
        except (ValueError, json.JSONDecodeError):
            return {"accepted": False}

    @router.post("/session/telemetry/keyboard")
    async def keyboard_telemetry(request: Request):
        session_id = application.require(request.session)
        if not session_id:
            return {"accepted": False}
        try:
            data = await request.json()
            run = uuid.UUID(str(data.get("browser_run_id")))
            metadata = data.get("run_metadata")
            safe_metadata = {
                "browser_run_id", "page_path", "recording_started_client_utc_ms", "performance_time_origin_ms",
                "initial_performance_ms", "telemetry_schema_version", "rrweb_version",
            }
            if not isinstance(metadata, dict) or set(metadata) - safe_metadata or metadata.get("browser_run_id") != str(run):
                raise ValueError("invalid run metadata")
            ensure_browser_manifest(application.settings.research_data_dir, session_id, run, metadata)
            return append_keyboard_batch(application.settings.research_data_dir, session_id, data)
        except (ValueError, json.JSONDecodeError):
            return {"accepted": False}

    @router.post("/session/telemetry/ui-events")
    async def ui_telemetry(request: Request):
        session_id = application.require(request.session)
        if not session_id:
            return {"accepted": False}
        try:
            data = await request.json()
            with application.factory() as db:
                session = db.get(Session, session_id)
                result = record_ui_events(db, session, data.get("events"))
            return {"accepted": True, "count": result}
        except (ValueError, json.JSONDecodeError, AttributeError):
            return {"accepted": False}

    def rejected(request, session_id):
        return application.render_main(request, session_id, status_code=409)

    def reserve_action(session_id, action_type, key, payload, callback):
        with application.factory() as db:
            return application.reserve_idempotent(db, session_id, action_type, key, payload, lambda: callback(db))

    @router.post("/session/actions/begin", response_class=HTMLResponse)
    async def begin(request: Request, background_tasks: BackgroundTasks, idempotency_key: str = Form(...)):
        session_id = application.require(request.session)
        if not session_id:
            return RedirectResponse("/join", status_code=303)
        try:
            call_id, created = reserve_action(session_id, "BEGIN", idempotency_key, {}, lambda db: application.execution.reserve_tutor(db, session_id, commit=False))
        except ValueError:
            return rejected(request, session_id)
        if created:
            background_tasks.add_task(application.run_operation, call_id)
        return application.render_main(request, session_id)

    @router.post("/session/actions/tutor-message", response_class=HTMLResponse)
    async def tutor_message(request: Request, background_tasks: BackgroundTasks, learner_text: str = Form(..., max_length=8000), idempotency_key: str = Form(...)):
        session_id = application.require(request.session)
        if not session_id:
            return RedirectResponse("/join", status_code=303)
        try:
            text = learner_text.strip()
            call_id, created = reserve_action(session_id, "TUTOR_MESSAGE", idempotency_key, {"learner_text": text}, lambda db: application.execution.reserve_tutor(db, session_id, text, commit=False))
        except ValueError:
            return rejected(request, session_id)
        if created:
            background_tasks.add_task(application.run_operation, call_id)
        view = application.view(session_id)
        if view and view["pending"]:
            return application.render_tutor_composer(request, session_id)
        # A retry whose operation completed while its response was in flight
        # must update the authoritative page, not insert it into the composer.
        response = application.render_main(request, session_id)
        response.headers["HX-Retarget"] = "#session-main"
        response.headers["HX-Reswap"] = "outerHTML"
        return response

    @router.post("/session/actions/c11-next", response_class=HTMLResponse)
    async def c11_next(request: Request, background_tasks: BackgroundTasks,
                       approval_version: int = Form(...), idempotency_key: str = Form(...)):
        """CHANGED: Authoritative move-level Next for all four sections."""
        session_id = application.require(request.session)
        if not session_id:
            return RedirectResponse("/join", status_code=303)
        try:
            def reserve(db):
                next_move = application.execution.runtime.continue_controlled_c11_move(
                    db, session_id, approval_version, commit=False)
                return (application.execution.reserve_tutor(db, session_id, commit=False)
                        if next_move is not None else None)
            call_id, created = reserve_action(session_id, "CONTROLLED_C11_NEXT", idempotency_key,
                                               {"approval_version": approval_version}, reserve)
        except ValueError:
            return rejected(request, session_id)
        if created and call_id:
            background_tasks.add_task(application.run_operation, call_id)
        return application.render_main(request, session_id)

    @router.post("/session/actions/assessment-response", response_class=HTMLResponse)
    async def assessment_response(request: Request, background_tasks: BackgroundTasks, response_text: str = Form(..., max_length=12000), idempotency_key: str = Form(...), mcq1_answer: str | None = Form(None), mcq2_answer: str | None = Form(None), mcq3_answer: str | None = Form(None)):
        session_id = application.require(request.session)
        if not session_id:
            return RedirectResponse("/join", status_code=303)
        try:
            text = response_text.strip()
            action_id = uuid.uuid5(uuid.NAMESPACE_URL, f"solo-harness:{session_id}:{idempotency_key}")
            with application.factory() as db:
                session = db.get(Session, session_id)
                attempt = db.get(Attempt, session.current_attempt_id) if session else None
                assessment = db.scalar(select(AssessmentInstance).where(AssessmentInstance.attempt_id == attempt.id)) if attempt else None
                compiled = application.execution.runtime._compiled(db, session)
                f1_request = is_f1_study(compiled)
                v051_candidate = application.execution.runtime._v051(compiled)
                if f1_request:
                    if not is_deliverable_f1(assessment, application.settings, v051_candidate):
                        raise ValueError("F1 assessment package is unavailable for learner delivery")
                    answers = {"MCQ1": mcq1_answer or "", "MCQ2": mcq2_answer or "", "MCQ3": mcq3_answer or ""}
                    payload = {"answers": answers, "subjective_response": text}
                    f1_judge = {}
                    def reserve_f1():
                        response = submit_f1_response(db, application.execution.runtime, session_id, answers, text, action_id)
                        f1_judge["id"] = application.execution.reserve_f1_judge(db, session_id, response, commit=False)
                        return response.id
                    call_id, created = application.reserve_idempotent(
                        db, session_id, "F1_ASSESSMENT_RESPONSE", idempotency_key, payload,
                        reserve_f1,
                        result_type="AssessmentResponse",
                    )
                else:
                    call_id, created = application.reserve_idempotent(
                        db, session_id, "ASSESSMENT_RESPONSE", idempotency_key, {"response_text": text},
                        lambda: application.execution.reserve_judge(db, session_id, text, action_id, commit=False),
                    )
        except ValueError:
            return rejected(request, session_id)
        if created and f1_request:
            background_tasks.add_task(application.run_operation, f1_judge["id"])
        elif created:
            background_tasks.add_task(application.run_operation, call_id)
        return application.render_main(request, session_id)

    @router.post("/session/actions/retry", response_class=HTMLResponse)
    async def retry(request: Request, background_tasks: BackgroundTasks, idempotency_key: str = Form(...)):
        session_id = application.require(request.session)
        if not session_id:
            return RedirectResponse("/join", status_code=303)
        try:
            call_id, created = reserve_action(session_id, "RETRY", idempotency_key, {}, lambda db: application.execution.reserve_manual_retry(db, session_id, commit=False))
        except ValueError:
            return rejected(request, session_id)
        if created:
            background_tasks.add_task(application.run_operation, call_id)
        return application.render_main(request, session_id)

    @router.post("/internal/technical-holds/{call_id}/requeue")
    async def requeue_technical_hold(call_id: uuid.UUID, background_tasks: BackgroundTasks, x_technical_hold_token: str | None = Header(None)):
        configured=application.settings.technical_hold_resolution_token
        if configured is None or x_technical_hold_token is None or not secrets.compare_digest(configured.get_secret_value(), x_technical_hold_token):
            raise HTTPException(status_code=403, detail="researcher authorization required")
        with application.factory() as db:
            held=db.get(LLMCall,call_id)
            if held is None or held.status!="TECHNICAL_HOLD": raise HTTPException(status_code=409, detail="operation is not an exhausted technical hold")
            new_id=application.execution.reserve_manual_retry(db,held.session_id,commit=True,authorized_requeue=True)
        background_tasks.add_task(application.run_operation,new_id)
        return {"requeued_call_id":str(new_id),"requeued_from":str(call_id)}

    @router.post("/session/actions/development-advance", response_class=HTMLResponse)
    async def development_advance(request: Request, idempotency_key: str = Form(...)):
        session_id = application.require(request.session)
        if not session_id:
            return RedirectResponse("/join", status_code=303)
        if not application.settings.enable_f1_v04_development:
            raise HTTPException(status_code=404, detail="not found")
        try:
            reserve_action(session_id, "DEVELOPMENT_ADVANCE", idempotency_key, {},
                           lambda db: application.execution.reserve_development_paas(db, session_id, commit=False))
        except ValueError:
            return rejected(request, session_id)
        return application.render_main(request, session_id)

    @router.post("/session/actions/paas", response_class=HTMLResponse)
    async def submit_paas(request: Request, background_tasks: BackgroundTasks,
                          idempotency_key: str = Form(...),
                          rating: int | None = Form(default=None),
                          mental_demand: int | None = Form(default=None),
                          physical_demand: int | None = Form(default=None),
                          temporal_demand: int | None = Form(default=None),
                          performance: int | None = Form(default=None),
                          effort: int | None = Form(default=None),
                          frustration: int | None = Form(default=None)):
        session_id = application.require(request.session)
        if not session_id:
            return RedirectResponse("/join", status_code=303)
        tlx_data = None
        if mental_demand is not None:
            tlx_data = {
                "mental_demand": mental_demand,
                "physical_demand": physical_demand if physical_demand is not None else 50,
                "temporal_demand": temporal_demand if temporal_demand is not None else 50,
                "performance": performance if performance is not None else 50,
                "effort": effort if effort is not None else 50,
                "frustration": frustration if frustration is not None else 50,
            }
            if rating is None:
                rating = min(9, max(1, round(tlx_data["effort"] / 100 * 8) + 1))
        elif rating is None:
            rating = 5
        try:
            call_id, created = reserve_action(
                session_id, "PAAS_RESPONSE", idempotency_key, {"rating": rating, "tlx_data": tlx_data},
                lambda db: application.execution.reserve_paas_assessment(db, session_id, rating, commit=False, tlx_data=tlx_data),
            )
        except ValueError:
            return rejected(request, session_id)
        if created:
            background_tasks.add_task(application.run_operation, call_id)
        return application.render_main(request, session_id)

    @router.post("/session/actions/next", response_class=HTMLResponse)
    async def next_section(request: Request):
        session_id = application.require(request.session)
        if not session_id:
            return RedirectResponse("/join", status_code=303)
        try:
            with application.factory() as db:
                application.execution.runtime.advance_section(db, session_id)
        except ValueError:
            return rejected(request, session_id)
        return application.render_main(request, session_id)

    @router.post("/session/actions/finish", response_class=HTMLResponse)
    async def finish(request: Request):
        session_id = application.require(request.session)
        if not session_id:
            return RedirectResponse("/join", status_code=303)
        try:
            with application.factory() as db:
                application.execution.runtime.finish_session(db, session_id)
        except ValueError:
            return rejected(request, session_id)
        return application.render_main(request, session_id)

    return router
