"""Deterministic Version-1 experiment engine; no provider or prompt implementation."""
from dataclasses import dataclass
from datetime import datetime, timezone
import random
import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from solo_harness.db.models import AssessmentInstance, AssessmentResponse, Attempt, ConversationJudgeDecision, Judgment, LearnerHistorySnapshot, LLMCall, Message, ProtocolEvent, RubricEvaluation, Session, SubsectionProgress
from solo_harness.studies.catalog import StudyCatalog
from solo_harness.runtime import controlled_executor as _controlled  # CHANGED
from solo_harness.runtime.controlled_c1_prompt_context import conversation_context_snapshot_entry


class ConversationJudgeRejected(ValueError):
    """A validly parsed Judge response cannot be applied to this lifecycle."""
    error_class = "SEMANTIC_VALIDATION_FAILURE"


class StaleConversationJudgeContext(ConversationJudgeRejected):
    """The transcript or active subsection changed after the Judge was reserved."""
    error_class = "STALE_CONTEXT"


@dataclass(frozen=True)
class SelectionDecision:
    eligible_candidate_ids: tuple[str, ...]
    excluded_candidate_ids: tuple[str, ...]
    selected_id: str
    selection_method: str
    selected_at: datetime
    optional_session_seed: str | None = None


class RandomSelector:
    def __init__(self, source=None, method="system_random_choice", seed=None):
        self.source = source or secrets.SystemRandom(); self.method = method; self.seed = seed
    def choose(self, candidates, excluded=()):
        eligible = tuple(sorted(candidates))
        if not eligible: raise ValueError("empty eligible candidate pool")
        selected = self.source.choice(eligible)
        return SelectionDecision(eligible, tuple(sorted(excluded)), selected, self.method, datetime.now(timezone.utc), self.seed)


@dataclass(frozen=True)
class JudgeObservation:
    gradable: bool
    correctness: str
    observed_solo_state_id: str | None
    demonstrated_evidence_ids: tuple[str, ...]
    detected_misconception_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class RubricResult:
    passed: bool
    reasons: tuple[str, ...]


class RubricEvaluator:
    def evaluate(self, transition, rubric, observation: JudgeObservation, assessment_form_id=None) -> RubricResult:
        reasons = []
        if not observation.gradable: reasons.append("NOT_GRADABLE")
        if observation.correctness in {"MATERIALLY_INCORRECT", "NOT_GRADABLE"}: reasons.append("CORRECTNESS_GATE_FAILED")
        if observation.observed_solo_state_id is None: reasons.append("NO_OBSERVED_STATE")
        elif observation.observed_solo_state_id not in transition["state_order"]: reasons.append("UNKNOWN_OBSERVED_STATE")
        elif transition["state_order"][observation.observed_solo_state_id] < transition["state_order"][transition["target_state_id"]]: reasons.append("OBSERVED_STATE_BELOW_TARGET")
        rule = rubric["success_rule"]; shown = set(observation.demonstrated_evidence_ids)
        required = set(rule.get("requires", []))
        if required - shown: reasons.append("MISSING_REQUIRED_EVIDENCE")
        if "requires_any" in rule and not shown.intersection(rule["requires_any"]): reasons.append("MISSING_ANY_REQUIRED_EVIDENCE")
        for group in rule.get("requires_any_groups", []):
            if not shown.intersection(group):
                reasons.append("MISSING_REQUIRED_EVIDENCE_GROUP")
        form_required = set(rule.get("required_by_assessment_form", {}).get(assessment_form_id, []))
        if form_required - shown:
            reasons.append("MISSING_ITEM_SPECIFIC_EVIDENCE")
        if len(shown.intersection(rubric["evidence_ids"])) < rule.get("minimum_evidence", 0): reasons.append("INSUFFICIENT_EVIDENCE")
        if set(observation.detected_misconception_ids).intersection(rubric["blocking_misconception_ids"]): reasons.append("BLOCKING_MISCONCEPTION_DETECTED")
        return RubricResult(not reasons, tuple(reasons or ["RULE_SATISFIED"]))


class HistoryBuilder:
    def build(self, db: DbSession, session_id, transition_id, target_attempt_id):
        attempts = db.scalars(select(Attempt).where(Attempt.session_id == session_id, Attempt.transition_id == transition_id, Attempt.id != target_attempt_id).order_by(Attempt.sequence_in_transition)).all()
        entries = []
        for attempt in attempts:
            evaluation = db.scalar(select(RubricEvaluation).where(RubricEvaluation.attempt_id == attempt.id))
            traces = [m.instructional_trace for m in db.scalars(select(Message).where(Message.attempt_id == attempt.id, Message.role == "TUTOR").order_by(Message.sequence_no)).all() if m.instructional_trace]
            assessment = db.scalar(select(AssessmentInstance).where(AssessmentInstance.attempt_id == attempt.id))
            response = db.scalar(select(AssessmentResponse).where(AssessmentResponse.assessment_instance_id == assessment.id)) if assessment else None
            judgment = db.scalar(select(Judgment).where(Judgment.assessment_response_id == response.id)) if response else None
            entries.append({"source_attempt_id": str(attempt.id), "sequence_in_transition": attempt.sequence_in_transition, "pedagogy_id": attempt.pedagogy_id, "completion_reason": attempt.completion_reason, "instructional_traces": traces, "judged_evidence": {"gradable": judgment.gradable, "correctness": judgment.correctness, "observed_solo_state_id": judgment.observed_solo_state_id, "kc_evidence": judgment.kc_evidence, "relation_evidence": judgment.relation_evidence, "misconception_ids": judgment.misconception_ids, "evidence_summary": judgment.evidence_summary} if judgment else None, "passed": attempt.passed, "rubric_reasons": evaluation.decision_reasons if evaluation else []})
        return {"schema_version": "1.0", "transition_id": transition_id, "target_attempt_id": str(target_attempt_id), "attempts": entries}


class SessionRuntime:
    def __init__(self, catalog: StudyCatalog, selector=None, evaluator=None, history_builder=None):
        self.catalog = catalog; self.selector = selector or RandomSelector(); self.evaluator = evaluator or RubricEvaluator(); self.history_builder = history_builder or HistoryBuilder()
    def _event(self, db, session, event_type, payload, attempt_id=None):
        session.last_event_sequence += 1
        db.add(ProtocolEvent(session_id=session.id, sequence_no=session.last_event_sequence, event_type=event_type, event_version=1, attempt_id=attempt_id, actor="SYSTEM", correlation_id=uuid.uuid4(), payload=payload))
    def complete_section(self, db, session, attempt, scientific_outcome, formal_state_advanced):
        """Canonical, once-only scientific outcome for a completed transition."""
        prior=db.scalar(select(ProtocolEvent.id).where(ProtocolEvent.session_id==session.id,ProtocolEvent.event_type=="SECTION_COMPLETED",ProtocolEvent.payload["transition_id"].as_string()==attempt.transition_id))
        if prior is not None:
            raise ValueError("transition already has a completion outcome")
        self._event(db,session,"SECTION_COMPLETED",{"transition_id":attempt.transition_id,"scientific_outcome":scientific_outcome,"formal_state_advanced":formal_state_advanced},attempt.id)
    def _compiled(self, db, session): return self.catalog.load(db, session.study_version_id)

    @staticmethod
    def _v051(compiled): return getattr(compiled, "authored", {}).get("v051", {}).get("candidate_only") is True

    def _v051_specs(self, compiled, attempt):
        source = compiled.authored["v051"]["scientific"]
        sections = {item["id"]: item for item in source["curriculum.yaml"]["sections"]}
        children = {item["id"]: item for item in source["subsection_interventions.yaml"]["cells"]}
        section = sections.get(attempt.transition_id)
        if section is None: raise ValueError("v0.5 transition is absent from persisted curriculum")
        result = []
        for order, subsection_id in enumerate(section["subsection_ids"], start=1):
            child = children.get(f"{subsection_id}-{attempt.pedagogy_id}")
            if child is None: raise ValueError(f"v0.5 child context missing for {subsection_id}-{attempt.pedagogy_id}")
            result.append((order, subsection_id, child))
        return result

    @staticmethod
    def _initial_v051_instructional_state(compiled, session, subsection_id):
        config = session.runtime_config_snapshot or {}
        # CHANGED: retain C1's original pilot toggle; unified sessions use
        # contract-ledger state for every subsection of all four sections.
        unified = bool(config.get("unified_controlled_study"))
        if not unified and not config.get("controlled_c11_pilot"):
            return {}
        if not unified and subsection_id != "C1.1" and not config.get("controlled_c1_full_pilot"):
            return {}
        return _controlled.initial_state(subsection_id, bool(config.get("controlled_c1_full_pilot") or unified), unified,
                                         bool(config.get("c2_isolated_pilot_version")),
                                         bool(config.get("c4_isolated_pilot_version")),
                                         c3_isolated=bool(config.get("c3_isolated_pilot_version")))

    def initialize_v051_subsections(self, db: DbSession, session_id, commit=True):
        """Create the ordered, immutable-in-scope delivery ledger for one attempt."""
        session = db.scalar(select(Session).where(Session.id == session_id).with_for_update())
        if session is None: raise ValueError("unknown session")
        attempt = db.get(Attempt, session.current_attempt_id)
        compiled = self._compiled(db, session)
        if not attempt or not self._v051(compiled): raise ValueError("v0.5 subsection lifecycle is unavailable")
        existing = db.scalars(select(SubsectionProgress).where(SubsectionProgress.attempt_id == attempt.id).order_by(SubsectionProgress.order_in_attempt)).all()
        if existing:
            return existing
        now = datetime.now(timezone.utc)
        records = []
        for order, subsection_id, child in self._v051_specs(compiled, attempt):
            # CHANGED: full reviewed contracts have five C2-C4 moves per
            # pedagogy; old candidate YAML still has four for P1/P3.
            unified = bool((session.runtime_config_snapshot or {}).get("unified_controlled_study"))
            initial_state = self._initial_v051_instructional_state(compiled, session, subsection_id)
            if unified:
                if subsection_id.startswith("C2.") and (session.runtime_config_snapshot or {}).get("c2_isolated_pilot_version"):
                    from solo_harness.studies.controlled_c2 import contract as c2_contract
                    source = c2_contract()
                elif subsection_id.startswith("C4.") and (session.runtime_config_snapshot or {}).get("c4_isolated_pilot_version"):
                    from solo_harness.studies.controlled_c4 import contract as c4_contract
                    source = c4_contract()
                else:
                    source = _controlled.contract(subsection_id.split(".")[0])
                authored_moves = source["subsections"][subsection_id]["moves_by_pedagogy"][attempt.pedagogy_id]
                required_moves = [move["id"] for move in authored_moves]
                required_contents = list(dict.fromkeys(ref for move in authored_moves for ref in move["required_content_refs"]))
            else:
                required_moves = [move["id"] for move in child["core_moves"]]
                required_contents = list(child["required_content_refs"])
            record = SubsectionProgress(session_id=session.id, attempt_id=attempt.id, subsection_id=subsection_id,
                order_in_attempt=order, pedagogy_id=attempt.pedagogy_id, status="ACTIVE" if order == 1 else "PENDING",
                required_move_ids=required_moves, required_content_ids=required_contents,
                move_evidence={}, content_evidence={}, clarification_evidence_ids=[],
                instructional_state=initial_state, delivery_exception=None,
                opened_at=now if order == 1 else None)
            db.add(record); records.append(record)
        db.flush(); self._event(db, session, "V051_SUBSECTION_LIFECYCLE_INITIALIZED", {"attempt_id": str(attempt.id), "subsection_ids": [record.subsection_id for record in records]}, attempt.id)
        if commit: db.commit()
        return records

    def inspect_v051_subsections(self, db: DbSession, session_id, attempt_id=None):
        session = db.get(Session, session_id)
        if session is None: raise ValueError("unknown session")
        target = attempt_id or session.current_attempt_id
        attempt = db.get(Attempt, target)
        if attempt is None or attempt.session_id != session.id: raise ValueError("attempt does not belong to this session")
        return db.scalars(select(SubsectionProgress).where(SubsectionProgress.attempt_id == target).order_by(SubsectionProgress.order_in_attempt)).all()

    def _active_v051_progress(self, db, session, subsection_id=None):
        attempt = db.get(Attempt, session.current_attempt_id)
        if not attempt or attempt.session_id != session.id: raise ValueError("current attempt does not belong to this session")
        progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.attempt_id == attempt.id, SubsectionProgress.status == "ACTIVE").with_for_update())
        if progress is None: raise ValueError("no active subsection")
        if subsection_id is not None and progress.subsection_id != subsection_id: raise ValueError("subsection advancement must follow locked order")
        return attempt, progress

    def _message_ids(self, db, attempt_id, subsection_id, evidence_ids):
        if not isinstance(evidence_ids, list) or not evidence_ids: raise ValueError("evidence must contain persisted message ids")
        parsed = []
        for raw in evidence_ids:
            try: parsed.append(uuid.UUID(str(raw)))
            except (ValueError, TypeError): raise ValueError("invalid evidence message id")
        if len(set(parsed)) != len(parsed): raise ValueError("duplicate evidence message id")
        messages = db.scalars(select(Message).where(Message.id.in_(parsed), Message.attempt_id == attempt_id, Message.role == "TUTOR")).all()
        if len(messages) != len(parsed) or any(not isinstance(message.instructional_trace, dict) or message.instructional_trace.get("subsection_id") != subsection_id for message in messages):
            raise ValueError("evidence must reference Tutor messages from this active subsection")
        return [str(value) for value in parsed]

    def v051_clarification_allowance(self, db: DbSession, session_id, subsection_id=None, approved_limit: int | None = None):
        """Report candidate limits without enforcing them until an approved limit is supplied."""
        session = db.get(Session, session_id)
        if session is None or not self._v051(self._compiled(db, session)): raise ValueError("v0.5 subsection lifecycle is unavailable")
        attempt, progress = self._active_v051_progress(db, session, subsection_id)
        child = next(child for _, subsection, child in self._v051_specs(self._compiled(db, session), attempt) if subsection == progress.subsection_id)
        proposed = child.get("candidate_exposure_envelope", {}).get("learner_requested_clarification_exchanges_max")
        if approved_limit is not None and (not isinstance(approved_limit, int) or approved_limit < 0): raise ValueError("approved clarification limit must be a non-negative integer")
        used = len(progress.clarification_evidence_ids or [])
        return {"used": used, "proposed_limit": proposed, "approved_limit": approved_limit, "remaining": max(approved_limit - used, 0) if approved_limit is not None else None}

    def record_v051_subsection_evidence(self, db: DbSession, session_id, subsection_id, move_evidence: dict, content_evidence: dict, instructional_state: dict | None = None, clarification_evidence_ids: list | None = None, commit=True):
        """Record future-Judge-ready delivery evidence; this never advances on Tutor assertions."""
        session = db.scalar(select(Session).where(Session.id == session_id).with_for_update())
        if session is None or not self._v051(self._compiled(db, session)): raise ValueError("v0.5 subsection lifecycle is unavailable")
        attempt, progress = self._active_v051_progress(db, session, subsection_id)
        if not isinstance(move_evidence, dict) or not isinstance(content_evidence, dict): raise ValueError("evidence must be keyed by required move/content ids")
        if set(move_evidence) - set(progress.required_move_ids) or set(content_evidence) - set(progress.required_content_ids): raise ValueError("evidence references an unauthorized move or content item")
        merged_moves, merged_content = dict(progress.move_evidence or {}), dict(progress.content_evidence or {})
        for key, values in move_evidence.items():
            valid = self._message_ids(db, attempt.id, progress.subsection_id, values)
            merged_moves[key] = list(dict.fromkeys([*(merged_moves.get(key) or []), *valid]))
        for key, values in content_evidence.items():
            valid = self._message_ids(db, attempt.id, progress.subsection_id, values)
            merged_content[key] = list(dict.fromkeys([*(merged_content.get(key) or []), *valid]))
        progress.move_evidence, progress.content_evidence = merged_moves, merged_content
        if instructional_state is not None:
            if not isinstance(instructional_state, dict): raise ValueError("instructional state must be an object")
            progress.instructional_state = dict(instructional_state)
        if clarification_evidence_ids is not None:
            prior = list(progress.clarification_evidence_ids or [])
            progress.clarification_evidence_ids = prior + [value for value in self._message_ids(db, attempt.id, progress.subsection_id, clarification_evidence_ids) if value not in prior]
        self._event(db, session, "V051_SUBSECTION_EVIDENCE_RECORDED", {"subsection_id": progress.subsection_id, "move_ids": sorted(move_evidence), "content_ids": sorted(content_evidence), "message_ids": sorted({value for values in [*move_evidence.values(), *content_evidence.values()] for value in values})}, attempt.id)
        if commit: db.commit()
        return progress

    def record_v051_delivery_exception(self, db: DbSession, session_id, subsection_id, detail: dict, commit=True):
        session = db.scalar(select(Session).where(Session.id == session_id).with_for_update())
        if session is None or not self._v051(self._compiled(db, session)) or not isinstance(detail, dict) or not detail: raise ValueError("delivery exception detail is required")
        attempt, progress = self._active_v051_progress(db, session, subsection_id)
        progress.status, progress.delivery_exception = "DELIVERY_EXCEPTION", dict(detail)
        self._event(db, session, "V051_SUBSECTION_DELIVERY_EXCEPTION", {"subsection_id": progress.subsection_id, "detail": progress.delivery_exception}, attempt.id)
        if commit: db.commit()
        return progress

    def advance_v051_subsection(self, db: DbSession, session_id, subsection_id, commit=True, judge_decision_id=None):
        # CHANGED: persisted JSON stores UUID as text; normalize before SQL UUID comparison.
        if isinstance(judge_decision_id, str):
            judge_decision_id = uuid.UUID(judge_decision_id)
        session = db.scalar(select(Session).where(Session.id == session_id).with_for_update())
        if session is None or not self._v051(self._compiled(db, session)): raise ValueError("v0.5 subsection lifecycle is unavailable")
        attempt, progress = self._active_v051_progress(db, session, subsection_id)
        from solo_harness.studies.controlled_c1 import is_controlled_c1
        if _controlled.is_controlled(progress):
            if judge_decision_id is None:
                raise ConversationJudgeRejected("controlled C1.1 requires move-level Judge authorization")
            if (set(progress.required_move_ids) - set(progress.move_evidence or {})
                    or set(progress.required_content_ids) - set(progress.content_evidence or {})):
                raise ConversationJudgeRejected("controlled C1.1 has unreviewed required moves or content")
        if judge_decision_id is None:
            if set(progress.required_move_ids) - set(progress.move_evidence or {}) or set(progress.required_content_ids) - set(progress.content_evidence or {}):
                raise ValueError("required instructional evidence is incomplete")
        else:
            decision = db.scalar(select(ConversationJudgeDecision).where(
                ConversationJudgeDecision.id == judge_decision_id,
                ConversationJudgeDecision.session_id == session.id,
                ConversationJudgeDecision.attempt_id == attempt.id,
                ConversationJudgeDecision.subsection_progress_id == progress.id,
            ))
            if decision is None or decision.action != "ADVANCE" or decision.application_status not in ("RECORDED", "APPLIED"):
                raise ConversationJudgeRejected("subsection advancement requires its recorded ADVANCE decision")
            if _controlled.is_controlled(progress):
                from solo_harness.studies.controlled_c1 import active_move, contract_hash
                move, index = _controlled.active_move(self._compiled(db, session), progress)
                source_moves = progress.required_move_ids
                reviewed_call = db.get(LLMCall, decision.llm_call_id)
                recorded_audit = (reviewed_call.request_payload or {}).get("audit", {}) if reviewed_call else {}
                if (index != len(source_moves) - 1 or move["id"] != source_moves[-1]
                        or recorded_audit.get("pilot_move_id") != source_moves[-1]
                        or recorded_audit.get("pilot_contract_sha256") != _controlled.contract_hash(progress)):
                    raise ConversationJudgeRejected("controlled C1.1 requires final-move Judge authorization")
        now = datetime.now(timezone.utc); progress.status, progress.core_delivered_at, progress.completed_at = "COMPLETED", now, now
        next_progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.attempt_id == attempt.id, SubsectionProgress.order_in_attempt == progress.order_in_attempt + 1).with_for_update())
        if next_progress is not None:
            if next_progress.status != "PENDING": raise ValueError("next subsection is not pending")
            next_progress.status, next_progress.opened_at = "ACTIVE", now
        self._event(db, session, "V051_SUBSECTION_ADVANCED", {"completed_subsection_id": progress.subsection_id, "next_subsection_id": next_progress.subsection_id if next_progress else None, "judge_decision_id": str(judge_decision_id) if judge_decision_id else None}, attempt.id)
        if commit: db.commit()
        return next_progress

    def apply_v051_conversation_judge(self, db: DbSession, session_id, call_id, output, commit=True):
        """Persist a semantic recommendation and apply the authoritative lifecycle."""
        session = db.scalar(select(Session).where(Session.id == session_id).with_for_update())
        if session is None or not self._v051(self._compiled(db, session)): raise ValueError("v0.5 Conversation Judge is unavailable")
        call = db.scalar(select(LLMCall).where(LLMCall.id == call_id, LLMCall.session_id == session.id).with_for_update())
        if call is None or call.purpose != "CONVERSATION_JUDGE" or call.status != "RECEIVED": raise ConversationJudgeRejected("Conversation Judge call is not ready")
        existing = db.scalar(select(ConversationJudgeDecision).where(ConversationJudgeDecision.llm_call_id == call.id))
        if existing is not None: return existing
        attempt, progress = self._active_v051_progress(db, session)
        audit = (call.request_payload or {}).get("audit", {})
        if audit.get("subsection_id") != progress.subsection_id or audit.get("attempt_id") != str(attempt.id): raise StaleConversationJudgeContext("stale Conversation Judge subsection")
        transcript = db.scalars(select(Message).where(Message.attempt_id == attempt.id).order_by(Message.sequence_no)).all()
        active_tutors = [message for message in transcript if message.role == "TUTOR" and
                         isinstance(message.instructional_trace, dict) and message.instructional_trace.get("subsection_id") == progress.subsection_id]
        if not active_tutors or transcript[-1].id != active_tutors[-1].id or audit.get("reviewed_tutor_message_id") != str(active_tutors[-1].id):
            raise StaleConversationJudgeContext("stale Conversation Judge Tutor context")
        latest = next((message for message in reversed(transcript) if message.role == "LEARNER" and
                       message.sequence_no > active_tutors[0].sequence_no), None)
        if audit.get("latest_learner_message_id") != (str(latest.id) if latest else None):
            raise StaleConversationJudgeContext("stale Conversation Judge learner context")
        from solo_harness.studies.controlled_c1 import is_controlled_c1, active_move, contract_hash  # C1 legacy imports retained
        pilot = _controlled.is_controlled(progress)
        active_pilot_move = None
        if pilot:
            try:
                active_pilot_move, position = _controlled.active_move(self._compiled(db, session), progress)
            except ValueError as exc:
                raise ConversationJudgeRejected(str(exc)) from exc
            if (audit.get("pilot_move_id") != active_pilot_move["id"]
                    or audit.get("pilot_move_index") != position
                    or audit.get("pilot_contract_sha256") != _controlled.contract_hash(progress)
                    or active_tutors[-1].instructional_trace.get("pilot_move_id") != active_pilot_move["id"]):
                raise StaleConversationJudgeContext("stale controlled C1.1 move review")
            if audit.get("c2_isolated_pilot_version") and (not _controlled.isolated_c2(progress)
                    or audit.get("c2_execution_overlay_sha256") != _controlled.state(progress).get("execution_overlay_sha256")):
                raise StaleConversationJudgeContext("stale C2 execution overlay review")
            if audit.get("c4_isolated_pilot_version") and (not _controlled.isolated_c4(progress)
                    or audit.get("c4_execution_overlay_sha256") != _controlled.state(progress).get("execution_overlay_sha256")):
                raise StaleConversationJudgeContext("stale C4 execution overlay review")
            if audit.get("c3_isolated_pilot_version"):
                # Fail closed if the C3 overlay changed since this review's Tutor call (pinned, else the loaded one).
                try:
                    expected_c3_overlay = _controlled.c3_expected_overlay_hash(progress)
                except ValueError as exc:
                    raise StaleConversationJudgeContext(str(exc)) from exc
                tutor_overlay = (active_tutors[-1].instructional_trace or {}).get("c3_execution_overlay_sha256")
                if (audit.get("c3_execution_overlay_sha256") != expected_c3_overlay
                        or (tutor_overlay is not None and tutor_overlay != expected_c3_overlay)):
                    raise StaleConversationJudgeContext("stale C3 execution overlay review")
            review_mode = audit.get("pilot_review_mode", "MOVE_REVIEW")
            controlled = _controlled.state(progress)
            expected_status = "REVIEWING_DOUBT" if review_mode == "DOUBT_REVIEW" else "REVIEWING_MOVE"
            if review_mode not in ("MOVE_REVIEW", "DOUBT_REVIEW") or controlled.get("status") != expected_status:
                raise StaleConversationJudgeContext("stale controlled C1.1 review mode")
            pending_doubt = controlled.get("pending_doubt")
            if review_mode == "DOUBT_REVIEW":
                if (not isinstance(pending_doubt, dict) or latest is None
                        or pending_doubt.get("learner_message_id") != str(latest.id)
                        or audit.get("pending_doubt_message_id") != str(latest.id)):
                    raise StaleConversationJudgeContext("stale controlled C1.1 doubt review")
            elif output.decision == "ADVANCE" and active_pilot_move["learner_response_policy"] == "guided":
                # P2's core guided moves need an actual learner reply following
                # the first prompt; Tutor readiness alone cannot bypass it.
                first = next((msg for msg in active_tutors if (msg.instructional_trace or {}).get("pilot_move_id") == active_pilot_move["id"]), None)
                if first is None or not any(msg.role == "LEARNER" and first.sequence_no < msg.sequence_no < active_tutors[-1].sequence_no for msg in transcript):
                    raise ConversationJudgeRejected("guided move needs a learner reply and resolved Tutor explanation")

            # C1.1's Judge authorizes a continuation; it never changes the move
            # index.  The separate learner action below is the only transition.
            payload = {**output.model_dump(mode="json"), "review_mode": review_mode}
            decision = ConversationJudgeDecision(session_id=session.id, attempt_id=attempt.id, subsection_progress_id=progress.id,
                llm_call_id=call.id, latest_learner_message_id=latest.id if latest else None, action=output.decision,
                confidence="SEMANTIC", payload=payload, application_status="RECORDED", application_reason=None)
            db.add(decision); db.flush()
            state = {**(progress.instructional_state or {}), "conversation_judge_call_id": str(call.id),
                     "last_action": output.decision, "next_allowed_instruction": output.guidance,
                     "judge_reviewed_tutor_message_ids": [str(message.id) for message in active_tutors]}
            next_controlled = dict(controlled)
            if output.decision == "ADVANCE":
                if review_mode == "MOVE_REVIEW":
                    reviewed = [msg for msg in active_tutors if (msg.instructional_trace or {}).get("pilot_move_id") == active_pilot_move["id"]]
                    ids = [str(msg.id) for msg in reviewed]
                    if not ids:
                        raise ConversationJudgeRejected("controlled C1.1 move has no reviewed Tutor evidence")
                    if active_pilot_move["id"] in (progress.move_evidence or {}):
                        raise StaleConversationJudgeContext("controlled C1.1 move evidence already recorded")
                    progress.move_evidence = {**(progress.move_evidence or {}), active_pilot_move["id"]: ids}
                    content = dict(progress.content_evidence or {})
                    for ref in active_pilot_move["required_content_refs"]:
                        content[ref] = list(dict.fromkeys([*(content.get(ref) or []), *ids]))
                    progress.content_evidence = content
                    next_controlled.update({"status": "APPROVED_AWAITING_NEXT", "approved_move_id": active_pilot_move["id"],
                                            "approved_judge_decision_id": str(decision.id), "pending_doubt": None,
                                            "approval_version": int(next_controlled.get("approval_version", 0)) + 1})
                    self._event(db, session, "CONTROLLED_C11_MOVE_APPROVED", {"move_id": active_pilot_move["id"],
                        "judge_call_id": str(call.id), "tutor_message_ids": ids}, attempt.id)
                else:
                    # A doubt review does not re-credit the move or alter the
                    # original entitlement/evidence.
                    next_controlled.update({"status": "APPROVED_AWAITING_NEXT", "pending_doubt": None})
                    self._event(db, session, "CONTROLLED_C11_DOUBT_APPROVED", {"move_id": active_pilot_move["id"],
                        "judge_call_id": str(call.id), "learner_message_id": str(latest.id)}, attempt.id)
                decision.application_status, decision.applied_at = "APPLIED", datetime.now(timezone.utc)
            elif output.decision == "CONTINUE":
                next_controlled["status"] = "RESPONDING_TO_DOUBT" if review_mode == "DOUBT_REVIEW" else "TEACHING"
                decision.application_status, decision.applied_at = "APPLIED", datetime.now(timezone.utc)
            else:
                self.record_v051_delivery_exception(db, session.id, progress.subsection_id,
                    {"conversation_judge_call_id": str(call.id), "reason": output.guidance}, commit=False)
                decision.application_status, decision.applied_at = "APPLIED", datetime.now(timezone.utc)
            progress.instructional_state = {**state, _controlled.state_key(progress): next_controlled}
            self._event(db, session, "V051_CONVERSATION_JUDGE_APPLIED", {"call_id": str(call.id),
                "subsection_id": progress.subsection_id, "action": output.decision,
                "review_mode": review_mode, "application_status": decision.application_status}, attempt.id)
            if commit: db.commit()
            return decision
        payload = output.model_dump(mode="json")
        tutor_message_ids = [str(message.id) for message in active_tutors]
        if output.decision == "ADVANCE":
            if not tutor_message_ids: raise ConversationJudgeRejected("Conversation Judge cannot advance without active-subsection instruction")
            next_progress = db.scalar(select(SubsectionProgress).where(
                SubsectionProgress.attempt_id == attempt.id,
                SubsectionProgress.order_in_attempt == progress.order_in_attempt + 1,
            ).with_for_update())
            if next_progress is not None and next_progress.status != "PENDING":
                raise StaleConversationJudgeContext("next subsection is not pending")
        decision = ConversationJudgeDecision(session_id=session.id, attempt_id=attempt.id, subsection_progress_id=progress.id,
            llm_call_id=call.id, latest_learner_message_id=latest.id if latest else None, action=output.decision,
            confidence="SEMANTIC", payload=payload, application_status="RECORDED", application_reason=None)
        db.add(decision); db.flush()
        state = {**(progress.instructional_state or {}), "conversation_judge_call_id": str(call.id), "last_action": output.decision, "next_allowed_instruction": output.guidance, "judge_reviewed_tutor_message_ids": tutor_message_ids}
        if output.decision == "ADVANCE":
            progress.instructional_state = state
            last_pilot_move = False
            if pilot:
                # The review is of this move, not an assertion by the Tutor.
                # Its source content refs and evidence are recorded atomically.
                reviewed = [msg for msg in active_tutors if (msg.instructional_trace or {}).get("pilot_move_id") == active_pilot_move["id"]]
                ids = [str(msg.id) for msg in reviewed]
                if not ids:
                    raise ConversationJudgeRejected("controlled C1.1 move has no reviewed Tutor evidence")
                progress.move_evidence = {**(progress.move_evidence or {}), active_pilot_move["id"]: ids}
                content = dict(progress.content_evidence or {})
                for ref in active_pilot_move["required_content_refs"]:
                    content[ref] = list(dict.fromkeys([*(content.get(ref) or []), *ids]))
                progress.content_evidence = content
                from solo_harness.studies.controlled_c1 import contract
                moves = _controlled.moves(progress)
                last_pilot_move = position == len(moves) - 1
                if not last_pilot_move:
                    state = {**state, _controlled.state_key(progress): {**state[_controlled.state_key(progress)], "move_index": position + 1},
                             "next_allowed_instruction": None, "last_action": "MOVE_ADVANCE"}
                    progress.instructional_state = state
                self._event(db, session, "CONTROLLED_C11_MOVE_REVIEWED", {"move_id": active_pilot_move["id"],
                    "judge_call_id": str(call.id), "tutor_message_ids": ids,
                    "final_move": last_pilot_move}, attempt.id)
            if not pilot or last_pilot_move:
                next_progress = self.advance_v051_subsection(db, session.id, progress.subsection_id, commit=False, judge_decision_id=decision.id)
                if next_progress is None:
                    # Only the Judge-authorized final transition can close teaching.
                    self.complete_intervention(db, session.id, "V051_CONVERSATION_JUDGE_COMPLETE", commit=False)
            decision.application_status, decision.applied_at = "APPLIED", datetime.now(timezone.utc)
        elif output.decision == "HOLD":
            self.record_v051_delivery_exception(db, session.id, progress.subsection_id, {"conversation_judge_call_id": str(call.id), "reason": output.guidance}, commit=False)
            decision.application_status, decision.applied_at = "APPLIED", datetime.now(timezone.utc)
        else:
            progress.instructional_state = state
            decision.application_status, decision.applied_at = "APPLIED", datetime.now(timezone.utc)
        self._event(db, session, "V051_CONVERSATION_JUDGE_APPLIED", {"call_id": str(call.id), "subsection_id": progress.subsection_id, "action": output.decision, "application_status": decision.application_status}, attempt.id)
        if commit: db.commit()
        return decision

    def continue_controlled_c11_move(self, db: DbSession, session_id, approval_version: int, commit=True):
        """Consume one persisted controlled-C1 continuation entitlement under the session lock."""
        session = db.scalar(select(Session).where(Session.id == session_id).with_for_update())
        if session is None or session.phase != "INTERVENTION_ACTIVE":
            raise ValueError("controlled C1.1 continuation is unavailable")
        attempt, progress = self._active_v051_progress(db, session)
        from solo_harness.studies.controlled_c1 import is_controlled_c1, active_move, contract
        if not _controlled.is_controlled(progress):
            raise ValueError("controlled move continuation is unavailable")
        move, index = _controlled.active_move(self._compiled(db, session), progress)
        controlled = _controlled.state(progress)
        if (controlled.get("status") != "APPROVED_AWAITING_NEXT"
                or controlled.get("approved_move_id") != move["id"]
                or controlled.get("approval_version") != approval_version):
            raise ValueError("controlled C1.1 continuation is stale or not approved")
        moves = _controlled.moves(progress)
        if index == len(moves) - 1:
            # Subsection boundaries remain learner-controlled.  A full-C1 run
            # opens exactly the next authored ledger; C1.4 stops at assessment.
            if ((session.runtime_config_snapshot or {}).get("unified_controlled_study") and
                    progress.subsection_id != list(_controlled.contract(_controlled.section_of(progress))["subsections"])[-1]) or ((session.runtime_config_snapshot or {}).get("controlled_c1_full_pilot") and _controlled.section_of(progress) == "C1" and progress.subsection_id != "C1.4"):
                # CHANGED: explicit Next crosses subsection boundaries only.
                next_progress = self.advance_v051_subsection(
                    db, session.id, progress.subsection_id, commit=False,
                    judge_decision_id=controlled.get("approved_judge_decision_id"),
                )
                if next_progress is None:
                    raise ValueError("controlled C1 next subsection is unavailable")
                self._event(db, session, "CONTROLLED_C1_SUBSECTION_CONTINUED", {
                    "completed_subsection_id": progress.subsection_id,
                    "next_subsection_id": next_progress.subsection_id,
                    "approval_version": approval_version,
                }, attempt.id)
                if commit: db.commit()
                return _controlled.moves(next_progress)[0]
            if (((session.runtime_config_snapshot or {}).get("unified_controlled_study") and
                    progress.subsection_id == list(_controlled.contract(_controlled.section_of(progress))["subsections"])[-1])
                    or ((session.runtime_config_snapshot or {}).get("controlled_c1_full_pilot") and _controlled.section_of(progress) == "C1" and progress.subsection_id == "C1.4")):
                # CHANGED: PAAS once at the final subsection of each section.
                self.advance_v051_subsection(db, session.id, progress.subsection_id, commit=False,
                                              judge_decision_id=controlled.get("approved_judge_decision_id"))
                self.complete_intervention(db, session.id, "UNIFIED_CONTROLLED_SECTION_COMPLETE" if (session.runtime_config_snapshot or {}).get("unified_controlled_study") else "CONTROLLED_C1_SECTION_COMPLETE", commit=False)
                self._event(db, session, "CONTROLLED_C1_ASSESSMENT_HANDOFF", {
                    "completed_subsection_id": progress.subsection_id, "approval_version": approval_version,
                }, attempt.id)
                if commit: db.commit()
                return None
            progress.instructional_state = {**progress.instructional_state, _controlled.state_key(progress): {
                **controlled, "status": "PILOT_BOUNDARY_HANDOFF", "handoff_at": datetime.now(timezone.utc).isoformat(),
            }}
            self._event(db, session, "CONTROLLED_C11_PILOT_BOUNDARY_HANDOFF", {"move_id": move["id"],
                "approval_version": approval_version, "next_subsection_id": "C1.2"}, attempt.id)
            if commit: db.commit()
            return None
        next_controlled = {**controlled, "move_index": index + 1, "status": "TEACHING",
                           "approved_move_id": None, "approved_judge_decision_id": None}
        progress.instructional_state = {**progress.instructional_state, _controlled.state_key(progress): next_controlled}
        self._event(db, session, "CONTROLLED_C11_MOVE_CONTINUED", {"completed_move_id": move["id"],
            "next_move_id": moves[index + 1]["id"], "approval_version": approval_version}, attempt.id)
        if commit: db.commit()
        return moves[index + 1]
    def create_session(self, db: DbSession, study_version_id, build_id="test", runtime_config=None, institutional_id=None, capture_run_id=None, commit=True):
        compiled = self.catalog.load(db, study_version_id)
        # CHANGED: explicit feature-gated unified study, never implicit candidate enrollment.
        if compiled.authored.get("v051", {}).get("candidate_only") and not (runtime_config or {}).get("unified_controlled_study"):
            raise ValueError("v0.5 candidate studies are not participant-executable without explicit unified-study activation")
        session = Session(study_version_id=study_version_id, institutional_id=institutional_id, capture_run_id=capture_run_id, status="ACTIVE", phase="TRANSITION_READY", formal_state_id=compiled.protocol["initial_state_id"], current_attempt_number=0, application_build_id=build_id, runtime_config_snapshot=runtime_config or {})
        db.add(session); db.flush(); self._event(db, session, "SESSION_CREATED", {"study_version_id": str(study_version_id), "capture_run_id": str(capture_run_id) if capture_run_id else None}); self._create_attempt(db, session, compiled, compiled.protocol["transition_ids"][0]);
        if commit: db.commit()
        return session

    def create_v051_internal_test_session(self, db: DbSession, study_version_id, build_id="internal-v051-test", commit=True,
                                          controlled_c11_pilot=False, controlled_c1_full_pilot=False,
                                          initial_pedagogy_id: str | None = None, unified_controlled_study=False,
                                          starting_transition_id: str | None = None,
                                          direct_assessment: bool = False,
                                          c3_isolated_pilot: bool = False,
                                          c1_isolated_pilot: bool = False, c2_isolated_pilot: bool = False,
                                          c4_isolated_pilot: bool = False,
                                          c1_conversation_context=False):  # CHANGED
        """Create an explicitly marked candidate session; never used by participant enrollment."""
        compiled = self.catalog.load(db, study_version_id)
        if not self._v051(compiled):
            raise ValueError("study is not the v0.5 candidate")
        allowed_pedagogies = tuple(compiled.protocol["pedagogy_ids"])
        if initial_pedagogy_id is not None and initial_pedagogy_id not in allowed_pedagogies:
            raise ValueError("internal test pedagogy is not configured for this study")
        transitions = tuple(compiled.protocol["transition_ids"])
        start = starting_transition_id or transitions[0]
        if start not in transitions:
            raise ValueError("internal test transition is not configured for this study")
        from_state = compiled.knowledge_slices[start]["transition"]["from_state_id"]
        session = Session(study_version_id=study_version_id, status="ACTIVE", phase="TRANSITION_READY",
            formal_state_id=from_state, current_attempt_number=0,
            application_build_id=build_id, runtime_config_snapshot={
                "internal_v051_testing": True,
                "controlled_c11_pilot": bool(controlled_c11_pilot or unified_controlled_study),
                "controlled_c1_full_pilot": bool(controlled_c1_full_pilot or unified_controlled_study),
                "unified_controlled_study": bool(unified_controlled_study),  # CHANGED
                "c3_isolated_pilot_version": (
                    "C3_ISOLATED_PROMPT_SEPARATION_V1" if c3_isolated_pilot else None),
                "c1_isolated_pilot_version": (
                    "C1_ISOLATED_PROMPT_SEPARATION_V1" if c1_isolated_pilot else None),
                "c2_isolated_pilot_version": (
                    "C2_ISOLATED_PROMPT_SEPARATION_V1" if c2_isolated_pilot else None),
                "c4_isolated_pilot_version": (
                    "C4_ISOLATED_PROMPT_SEPARATION_V1" if c4_isolated_pilot else None),
                "internal_test_initial_pedagogy_override": initial_pedagogy_id,
                # The isolated C1 pilot owns its own prompt contract and never receives conversation context, so the two
                # modes are mutually exclusive: with the pilot on, no context revision is stamped (absence means OFF).
                # Only the C1 context is cleared; the C2-C4 pilot stamps above are untouched.
                **conversation_context_snapshot_entry(bool(c1_conversation_context and not c1_isolated_pilot)),
            })
        db.add(session); db.flush()
        self._event(db, session, "V051_INTERNAL_TEST_SESSION_CREATED", {"study_version_id": str(study_version_id)})
        self._create_attempt(db, session, compiled, start,
                             forced_pedagogy_id=initial_pedagogy_id,
                             initialize_v051_progress=not direct_assessment)
        if commit: db.commit()
        return session
    def _create_attempt(self, db, session, compiled, transition_id, forced_pedagogy_id: str | None = None,
                        initialize_v051_progress: bool = True):
        used = db.scalars(select(Attempt.pedagogy_id).where(Attempt.session_id == session.id, Attempt.transition_id == transition_id)).all()
        eligible = [p for p in compiled.protocol["pedagogy_ids"] if p not in used]
        # CHANGED: preserve the initially assigned pedagogy across C1--C4.
        # Scientific assessment retries may still use the existing alternate-pedagogy policy.
        config = dict(session.runtime_config_snapshot or {})
        assigned = config.get("unified_assigned_pedagogy") if config.get("unified_controlled_study") else None
        if forced_pedagogy_id is None and assigned in eligible:
            forced_pedagogy_id = assigned
        if forced_pedagogy_id is None:
            decision = self.selector.choose(eligible, used)
        else:
            if forced_pedagogy_id not in eligible:
                raise ValueError("requested internal-test pedagogy is unavailable")
            decision = SelectionDecision(tuple(sorted(eligible)), tuple(sorted(used)), forced_pedagogy_id,
                                         "internal_test_explicit_pedagogy", datetime.now(timezone.utc), None)
        if config.get("unified_controlled_study") and not config.get("unified_assigned_pedagogy"):
            session.runtime_config_snapshot = {**config, "unified_assigned_pedagogy": decision.selected_id}  # CHANGED
        ordinal = len(used) + 1
        attempt = Attempt(session_id=session.id, transition_id=transition_id, sequence_in_transition=ordinal, pedagogy_id=decision.selected_id, status="ASSIGNED", formal_state_before_id=session.formal_state_id)
        db.add(attempt); db.flush(); session.current_transition_id=transition_id; session.current_attempt_id=attempt.id; session.current_attempt_number=ordinal; session.phase="INTERVENTION_ACTIVE"
        self._event(db, session, "PEDAGOGY_SELECTED", {"eligible_candidate_ids": decision.eligible_candidate_ids, "excluded_used_ids": decision.excluded_candidate_ids, "selected_id": decision.selected_id, "selection_method": decision.selection_method, "timestamp": decision.selected_at.isoformat()}, attempt.id)
        self._event(db, session, "ATTEMPT_CREATED", {"transition_id": transition_id, "pedagogy_id": decision.selected_id}, attempt.id)
        if self._v051(compiled) and initialize_v051_progress:
            self.initialize_v051_subsections(db, session.id, commit=False)
        if ordinal > 1:
            history = self.history_builder.build(db, session.id, transition_id, attempt.id)
            db.add(LearnerHistorySnapshot(session_id=session.id, target_attempt_id=attempt.id, transition_id=transition_id, source_attempt_ids=[uuid.UUID(entry["source_attempt_id"]) for entry in history["attempts"]], summary=history, generation_method="DETERMINISTIC"))
        return attempt
    def complete_intervention(self, db: DbSession, session_id, reason="TUTOR_COMPLETE", commit=True):
        """End teaching; require Paas before choosing or generating assessment.

        No AssessmentInstance or LLM build exists at this stage. The phase is
        durable and remains renderable after any restart.
        """
        from solo_harness.runtime.paas import INSTRUMENT_ID, INSTRUMENT_VERSION
        session = db.scalar(select(Session).where(Session.id == session_id).with_for_update())
        if session is None or session.phase != "INTERVENTION_ACTIVE":
            raise ValueError("intervention is not active")
        attempt = db.get(Attempt, session.current_attempt_id)
        compiled = self._compiled(db, session) if self.catalog is not None else None
        if compiled is not None and self._v051(compiled):
            progress = self.inspect_v051_subsections(db, session.id, attempt.id)
            if not progress or any(item.status != "COMPLETED" for item in progress):
                raise ValueError("all v0.5 subsections must complete before section completion")
        attempt.status = "PAAS_PENDING"
        attempt.completion_reason = reason
        attempt.intervention_completed_at = datetime.now(timezone.utc)
        session.phase = "PAAS_PENDING"
        self._event(db, session, "INTERVENTION_COMPLETED", {"reason": reason}, attempt.id)
        self._event(db, session, "PAAS_PRESENTED", {"instrument_id": INSTRUMENT_ID, "instrument_version": INSTRUMENT_VERSION}, attempt.id)
        if commit:
            db.commit()
        return attempt

    def begin_assessment_after_paas(self, db: DbSession, session_id, commit=True):
        """Select assessment only after the recorded effort rating exists."""
        from solo_harness.db.models import PaasResponse
        session = db.scalar(select(Session).where(Session.id == session_id).with_for_update())
        if session is None or session.phase != "PAAS_PENDING":
            raise ValueError("assessment cannot begin before Paas")
        attempt = db.get(Attempt, session.current_attempt_id)
        paas_id = db.scalar(select(PaasResponse.id).where(PaasResponse.attempt_id == attempt.id))
        if paas_id is None:
            raise ValueError("a recorded Paas response is required")
        compiled = self._compiled(db, session)
        family = compiled.assessment_families[attempt.transition_id]
        seen = db.scalars(select(AssessmentInstance.assessment_form_id).where(AssessmentInstance.session_id == session.id)).all()
        decision = self.selector.choose([form["id"] for form in family["forms"] if form["id"] not in seen], seen)
        form = next(item for item in family["forms"] if item["id"] == decision.selected_id)
        component_ids = {"kc_ids": form["target_kc_ids"], "relation_ids": form["target_relation_ids"], "evidence_ids": form["target_evidence_ids"], "misconception_ids": form["relevant_misconception_ids"]}
        assessment = AssessmentInstance(
            session_id=session.id, attempt_id=attempt.id, transition_id=attempt.transition_id,
            assessment_family_id=family["id"], assessment_form_id=form["id"], status="GENERATING",
            candidate_form_ids=list(decision.eligible_candidate_ids), selection_method=decision.selection_method,
            selection_audit={"eligible_candidate_ids": decision.eligible_candidate_ids, "excluded_used_ids": decision.excluded_candidate_ids, "selected_id": decision.selected_id, "timestamp": decision.selected_at.isoformat()},
            blueprint_snapshot=form, resolved_component_ids=component_ids,
            prompt_snapshot=None, hidden_scoring_context_snapshot=None,
        )
        db.add(assessment)
        db.flush()
        attempt.status = "ASSESSMENT_GENERATING"
        session.phase = "ASSESSMENT_GENERATING"
        self._event(db, session, "ASSESSMENT_SELECTED", {**assessment.selection_audit, "paas_response_id": str(paas_id)}, attempt.id)
        if commit:
            db.commit()
        return assessment

    def submit_assessment(self, db: DbSession, session_id, response_text, client_action_id=None, commit=True):
        session=db.get(Session,session_id); attempt=db.get(Attempt,session.current_attempt_id)
        assessment=db.scalar(select(AssessmentInstance).where(AssessmentInstance.attempt_id==attempt.id))
        if session.phase!="ASSESSMENT_ACTIVE" or not response_text.strip(): raise ValueError("assessment is not active or response is empty")
        response=AssessmentResponse(assessment_instance_id=assessment.id,response_text=response_text,response_format="plain",client_action_id=client_action_id or uuid.uuid4())
        db.add(response); db.flush(); assessment.status="SUBMITTED"; assessment.submitted_at=datetime.now(timezone.utc); attempt.status="JUDGING"; session.phase="JUDGING"; self._event(db,session,"ASSESSMENT_SUBMITTED",{"assessment_id":str(assessment.id)},attempt.id)
        if commit: db.commit()
        return response
    def apply_judgment(self, db: DbSession, session_id, observation: JudgeObservation, llm_call_id, parsed_judgment=None):
        session=db.get(Session,session_id); attempt=db.get(Attempt,session.current_attempt_id)
        if session.phase!="JUDGING": raise ValueError("session is not judging")
        compiled=self._compiled(db,session); transition=compiled.knowledge_slices[attempt.transition_id]["transition"]; rubric=compiled.rubrics[attempt.transition_id]
        assessment=db.scalar(select(AssessmentInstance).where(AssessmentInstance.attempt_id==attempt.id)); response=db.scalar(select(AssessmentResponse).where(AssessmentResponse.assessment_instance_id==assessment.id))
        result=self.evaluator.evaluate(transition,rubric,observation,assessment.assessment_form_id)
        call = db.get(LLMCall, llm_call_id)
        if call is None or call.purpose != "JUDGE" or call.status != "SUCCEEDED" or call.session_id != session.id:
            raise ValueError("judgment requires the successful persisted Judge LLMCall for this session")
        judgment=Judgment(assessment_response_id=response.id,llm_call_id=llm_call_id,rubric_id=rubric["id"],gradable=observation.gradable,correctness=observation.correctness,observed_solo_state_id=observation.observed_solo_state_id,kc_evidence={"demonstrated_evidence_ids":observation.demonstrated_evidence_ids},relation_evidence={},misconception_ids=list(observation.detected_misconception_ids),evidence_summary=parsed_judgment or {},confidence=None,ambiguity=None)
        db.add(judgment); db.flush()
        can_advance_formally = result.passed and session.formal_state_id == transition["from_state_id"]
        formal_state_after = transition["target_state_id"] if can_advance_formally else session.formal_state_id
        reasons = list(result.reasons)
        if result.passed and not can_advance_formally:
            reasons.append("FORMAL_ADVANCEMENT_BLOCKED_BY_PRIOR_UNRESOLVED_SECTION")
        evaluation=RubricEvaluation(judgment_id=judgment.id,attempt_id=attempt.id,transition_id=attempt.transition_id,rubric_id=rubric["id"],rule_snapshot=rubric["success_rule"],input_evidence_snapshot={"evidence_ids":observation.demonstrated_evidence_ids},passed=result.passed,decision_reasons=reasons,formal_state_before_id=session.formal_state_id,formal_state_after_id=formal_state_after)
        db.add(evaluation); assessment.status="CLOSED"; assessment.closed_at=datetime.now(timezone.utc); attempt.passed=result.passed; attempt.formal_state_after_id=evaluation.formal_state_after_id; attempt.status="PASSED" if result.passed else "FAILED"; attempt.completed_at=datetime.now(timezone.utc)
        self._event(db,session,"RUBRIC_EVALUATED",{"passed":result.passed,"reasons":result.reasons},attempt.id)
        if result.passed:
            session.formal_state_id=formal_state_after
            session.phase="SECTION_COMPLETE"
            self.complete_section(db,session,attempt,"PASSED",can_advance_formally)
        else:
            used=db.scalars(select(Attempt.pedagogy_id).where(Attempt.session_id==session.id,Attempt.transition_id==attempt.transition_id)).all()
            if len(used)<compiled.protocol["max_attempts_per_transition"]: self._create_attempt(db,session,compiled,attempt.transition_id)
            else:
                attempt.outcome_details={**(attempt.outcome_details or {}),"administrative_outcome":"PEDAGOGIES_EXHAUSTED_CONTINUE","scientific_outcome":"UNRESOLVED"}
                session.phase="SECTION_COMPLETE"
                self._event(db,session,"SECTION_CONTINUATION_ALLOWED",{"transition_id":attempt.transition_id,"reason":"PEDAGOGIES_EXHAUSTED_CONTINUE","scientific_outcome":"UNRESOLVED","formal_state_id":session.formal_state_id},attempt.id)
                self.complete_section(db,session,attempt,"UNRESOLVED",False)
        db.commit(); return result

    def advance_section(self, db: DbSession, session_id, commit=True):
        """Open the next participant section after its explicit completion gate."""
        session = db.get(Session, session_id)
        if not session or session.status != "ACTIVE" or session.phase != "SECTION_COMPLETE":
            raise ValueError("section is not ready to advance")
        compiled = self._compiled(db, session)
        transitions = compiled.protocol["transition_ids"]
        index = transitions.index(session.current_transition_id)
        if index >= len(transitions) - 1:
            raise ValueError("final section must be finished, not advanced")
        completed_transition = session.current_transition_id
        attempt = self._create_attempt(db, session, compiled, transitions[index + 1])
        self._event(db, session, "PARTICIPANT_ADVANCED_SECTION", {"from_transition_id":completed_transition,"to_transition_id":attempt.transition_id}, attempt.id)
        if commit: db.commit()
        return attempt

    def finish_session(self, db: DbSession, session_id, commit=True):
        """Finish after the final section gate while preserving unresolved science."""
        session = db.get(Session, session_id)
        if not session or session.status != "ACTIVE" or session.phase != "SECTION_COMPLETE":
            raise ValueError("session is not ready to finish")
        transitions = self._compiled(db, session).protocol["transition_ids"]
        if session.current_transition_id != transitions[-1]:
            raise ValueError("only the final section can finish the session")
        unresolved = db.scalar(select(ProtocolEvent.id).where(ProtocolEvent.session_id == session.id, ProtocolEvent.event_type == "SECTION_COMPLETED", ProtocolEvent.payload["scientific_outcome"].as_string() == "UNRESOLVED").limit(1)) is not None
        session.status = "UNRESOLVED" if unresolved else "COMPLETED"
        session.phase = "TERMINAL"
        session.terminal_reason = "COMPLETED_WITH_UNRESOLVED_SECTIONS" if unresolved else "COMPLETED_EA"
        session.ended_at = datetime.now(timezone.utc)
        self._event(db, session, "SESSION_COMPLETED", {"reason":session.terminal_reason,"scientific_outcome":"UNRESOLVED" if unresolved else "COMPLETED"}, session.current_attempt_id)
        if commit: db.commit()
        return session
