"""Single v0.4 execution workflow: provider transport, prompts, freezing, and judging."""
from __future__ import annotations
import asyncio, hashlib, json, random, time, uuid
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass
from typing import Any, Literal, Protocol
import httpx
from pydantic import BaseModel, ConfigDict
from sqlalchemy import and_, or_, select
from solo_harness.config import Settings
from solo_harness.db.models import AssessmentInstance, AssessmentResponse, Attempt, ConversationJudgeDecision, LLMCall, Message, Session, StudyVersion, SubsectionProgress, V04Evaluation
from solo_harness.runtime.engine import ConversationJudgeRejected, SessionRuntime
from solo_harness.runtime import controlled_executor as _controlled  # CHANGED

class CanonicalMessage(BaseModel):
    model_config=ConfigDict(frozen=True,extra="forbid")
    role: Literal["system","user","assistant"]
    content: str
@dataclass(frozen=True)
class LLMRequest:
    logical_role:str; operation_id:uuid.UUID; retry_group_id:uuid.UUID; retry_number:int; provider:str; model:str
    messages:tuple[CanonicalMessage,...]; response_schema_name:str; response_schema_version:str; response_json_schema:dict[str,Any]; generation_parameters:dict[str,Any]; timeout_seconds:int; audit_context:dict[str,Any]
@dataclass(frozen=True)
class PreparedLLMRequest: request:LLMRequest; body:dict; body_text:str; redacted_headers:dict
@dataclass(frozen=True)
class RawLLMResponse:
    provider_request_id:str|None; status_code:int; raw_response_text:str; response_payload:dict|None; structured_candidate:object|str|None; finish_reason:str|None; refusal:bool; usage:dict; latency_ms:int
class TutorDeliveryRejected(RuntimeError):
    """A Tutor reply the backend refuses to publish. Carries the durable status/error_class to record and any rewrite audit."""
    status="INVALID_OUTPUT"; error_class="TUTOR_DELIVERY_REJECTED"
    def __init__(self, message, rewrite_audit=None):
        super().__init__(message); self.rewrite_audit=rewrite_audit or []
class WordLimitExceeded(TutorDeliveryRejected):
    status="TECHNICAL_HOLD"; error_class="WORD_LIMIT_EXHAUSTED"
class WordRewriteInconsistent(TutorDeliveryRejected):
    # A length-only rewrite must not change the Tutor's own completion decision.
    status="INVALID_OUTPUT"; error_class="WORD_REWRITE_READY_FLAG_INCONSISTENT"
class ClaimValidationRejected(TutorDeliveryRejected):
    """Generated Tutor text still failed server-side claim verification after the bounded correction attempts. Nothing is published."""
    status="TECHNICAL_HOLD"; error_class="CLAIM_VALIDATION_FAILED"
    def __init__(self, message, rewrite_audit=None, claim_audit=None):
        super().__init__(message, rewrite_audit); self.claim_audit=claim_audit or {}
class ProviderError(RuntimeError):
    def __init__(self, error_class,message,retryable): super().__init__(message); self.error_class,self.retryable=error_class,retryable
class LLMClient(Protocol):
    def prepare(self, request:LLMRequest)->PreparedLLMRequest: ...
    async def send(self, prepared:PreparedLLMRequest)->RawLLMResponse: ...
class OpenAICompatibleClient:
    def __init__(self,settings): self.base_url=(settings.aicredits_base_url or "").rstrip("/"); self.api_key=settings.aicredits_api_key.get_secret_value() if settings.aicredits_api_key else ""; self.timeout=httpx.Timeout(settings.llm_request_timeout_seconds,connect=settings.llm_connect_timeout_seconds)
    def prepare(self,request):
        if not self.base_url or not self.api_key: raise ProviderError("CONFIGURATION_ERROR","LLM provider configuration is incomplete",False)
        body={"model":request.model,"messages":[m.model_dump() for m in request.messages],**request.generation_parameters,"response_format":{"type":"json_schema","json_schema":{"name":request.response_schema_name,"strict":True,"schema":request.response_json_schema}}}
        return PreparedLLMRequest(request,body,json.dumps(body,sort_keys=True,separators=(",",":")),{"Authorization":"Bearer [REDACTED]","Content-Type":"application/json"})
    async def send(self,prepared):
        started=time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client: response=await client.post(self.base_url+"/chat/completions",headers={"Authorization":"Bearer "+self.api_key,"Content-Type":"application/json"},json=prepared.body)
        except httpx.TimeoutException as exc: raise ProviderError("TIMEOUT",str(exc),True) from exc
        except httpx.ConnectError as exc: raise ProviderError("CONNECTION_ERROR",str(exc),True) from exc
        if response.status_code>=400: raise ProviderError("PROVIDER_ERROR",f"HTTP {response.status_code}: {response.text[:1000]}",response.status_code>=500 or response.status_code==429)
        try: payload=response.json()
        except ValueError: payload=None
        choice=((payload or {}).get("choices") or [{}])[0]; message=choice.get("message") or {}
        return RawLLMResponse(response.headers.get("x-request-id"),response.status_code,response.text,payload,message.get("parsed") or message.get("content"),choice.get("finish_reason"),bool(message.get("refusal")),(payload or {}).get("usage") or {},int((time.perf_counter()-started)*1000))
def _decode(value):
    if isinstance(value,dict): return value
    if not isinstance(value,str): raise ValueError("provider returned no structured output")
    text=value.strip(); text=text[3:].lstrip("json\n")[:-3].strip() if text.startswith("```") and text.endswith("```") else text
    return json.loads(text)

# Bound unattended model-to-model review cycles; real learner exchanges reset this count.
_MAX_AUTONOMOUS_REVIEWS = 6


def _c1_repair_limit_reached(action, pilot_review, reviewed, audit) -> bool:
    """True only for a controlled C1 MOVE review whose Judge CONTINUE is the _MAX_AUTONOMOUS_REVIEWS-th consecutive one.

    Doubt reviews never match: the move is already approved and credited, so the existing bounded doubt behaviour (the learner
    can keep talking) is kept. C2-C4 (same shared branch) and non-controlled v0.5 flows never match either."""
    audit = audit or {}
    return bool(action == "CONTINUE" and pilot_review and reviewed >= _MAX_AUTONOMOUS_REVIEWS
                and audit.get("pilot_review_mode") == "MOVE_REVIEW"
                and str(audit.get("subsection_id") or "").startswith("C1."))


def _c4_repair_limit_reached(action, pilot_review, reviewed, audit) -> bool:
    """C4 delivery-quality safeguard: the same gate as C1, for controlled C4 MOVE reviews only (C2/C3 and doubt reviews never match).

    After _MAX_AUTONOMOUS_REVIEWS consecutive CONTINUE decisions (Judge-requested or verifier-forced) the move is NOT approved and no further
    Tutor turn is published unreviewed; a single delivery-review exception is recorded for staff."""
    audit = audit or {}
    return bool(action == "CONTINUE" and pilot_review and reviewed >= _MAX_AUTONOMOUS_REVIEWS
                and audit.get("pilot_review_mode") == "MOVE_REVIEW"
                and str(audit.get("subsection_id") or "").startswith("C4."))


def _c4_review_move(audit):
    """The controlled C4 move dict for a Judge review, or None when the review is not a C4 MOVE review."""
    if not (str(audit.get("subsection_id") or "").startswith("C4.") and audit.get("pilot_review_mode") == "MOVE_REVIEW" and audit.get("pilot_move_id")):
        return None
    section, pedagogy, _ = audit["pilot_move_id"].split("-")
    from solo_harness.runtime.controlled_executor import contract as _contract
    moves = _contract("C4")["subsections"][audit["subsection_id"]]["moves_by_pedagogy"][pedagogy]
    return next((m for m in moves if m["id"] == audit["pilot_move_id"]), None)


def move_answer_reply_exists(rows, move_id, before_sequence) -> bool:
    """True when a learner message lies inside this move's own window.

    Learner rows carry no move id; the association is positional: after the
    first Tutor message stamped with `move_id` and before the message being
    created. A reply to an earlier move precedes this move's first message and
    can never fall inside the window.
    """
    first = next((r for r in rows if r.role == "TUTOR"
                  and (r.instructional_trace or {}).get("pilot_move_id") == move_id), None)
    return first is not None and any(r.role == "LEARNER" and first.sequence_no < r.sequence_no < before_sequence for r in rows)

def approved_doubt_message_ids(db, attempt_id, subsection_progress_id) -> list[str]:
    """Tutor message ids whose DOUBT-mode reply was approved by an APPLIED Judge ADVANCE.

    Read-only provenance for the C1 conversation context. A post-approval doubt reply is not added
    to ``move_evidence``; its approval exists only as a persisted decision plus the reviewed message id
    recorded in the Judge call's audit. Scoped to one attempt and one subsection ledger.
    """
    rows = db.execute(
        select(ConversationJudgeDecision.payload, LLMCall.request_payload)
        .join(LLMCall, LLMCall.id == ConversationJudgeDecision.llm_call_id)
        .where(ConversationJudgeDecision.attempt_id == attempt_id,
               ConversationJudgeDecision.subsection_progress_id == subsection_progress_id,
               ConversationJudgeDecision.action == "ADVANCE",
               ConversationJudgeDecision.application_status == "APPLIED")).all()
    ids = []
    for payload, request in rows:
        audit = (request or {}).get("audit", {}) if isinstance(request, dict) else {}
        reviewed = audit.get("reviewed_tutor_message_id")
        if ((payload or {}).get("review_mode") == "DOUBT_REVIEW" and audit.get("pilot_review_mode") == "DOUBT_REVIEW"
                and isinstance(reviewed, str)):
            ids.append(reviewed)
    return ids


class AIExecutionRuntime:
    def __init__(self,runtime:SessionRuntime,client:LLMClient,settings:Settings): self.runtime,self.client,self.settings=runtime,client,settings
    def _request(self,role,messages,model,schema,audit):
        judge_role=role in ("JUDGE","CONVERSATION_JUDGE")
        return LLMRequest(role,uuid.uuid4(),uuid.uuid4(),0,self.settings.llm_provider,model,tuple(messages),schema.__name__,"1.0",schema.model_json_schema(),{"temperature":self.settings.judge_temperature if judge_role else self.settings.tutor_temperature,"max_tokens":self.settings.judge_max_output_tokens if judge_role else self.settings.tutor_max_output_tokens},self.settings.llm_request_timeout_seconds,audit)
    def _reserve(self,db,session,attempt,assessment,role,messages,schema,audit):
        request=self._request(role,messages,self.settings.judge_model if role in ("JUDGE","CONVERSATION_JUDGE") else self.settings.tutor_model,schema,audit); prepared=self.client.prepare(request)
        call=LLMCall(session_id=session.id,attempt_id=attempt.id,assessment_instance_id=assessment.id if assessment else None,purpose=role,status="STARTED",retry_group_id=request.retry_group_id,retry_number=0,provider=request.provider,model=request.model,generation_parameters=request.generation_parameters,compiled_prompt_text="\n\n".join(m.content for m in messages),request_payload={"messages":[m.model_dump() for m in messages],"schema":request.response_json_schema,"schema_name":request.response_schema_name,"audit":audit},request_body_text=prepared.body_text)
        db.add(call); db.flush(); self.runtime._event(db,session,"LLM_CALL_STARTED",{"role":role,"call_id":str(call.id)},attempt.id); return call.id
    def _science(self):
        from solo_harness.studies.scientific_v04 import load_scientific_v04
        return load_scientific_v04(self.settings.study_dir)
    def _c4_verify_before_advance(self, db, session, attempt, audit, out):
        """Hybrid Judge policy for controlled C4 MOVE reviews.

        semantic ADVANCE + deterministic PASS/FLAG -> unchanged (FLAG is recorded for staff review);
        semantic ADVANCE + deterministic FAIL      -> ADVANCE is NOT accepted: the decision becomes CONTINUE with specific correction guidance;
        semantic CONTINUE/HOLD                     -> unchanged (the verifier never approves anything and never overrides a CONTINUE/HOLD).
        Returns None when the review is not a C4 move review."""
        move = _c4_review_move(audit)
        if move is None:
            return None
        from solo_harness.runtime import c4_delivery_verifier as verifier
        # A Tutor message whose ADVANCE was already refused for a verified error is superseded by the repair turn that follows it (the repair is judged on its
        # own); every other message for the move stays in scope, so an uncorrected error can never be approved.
        superseded = set()
        for earlier in db.scalars(select(LLMCall).where(LLMCall.attempt_id == attempt.id, LLMCall.purpose == "CONVERSATION_JUDGE")).all():
            audit_prev = (earlier.request_payload or {}).get("audit") or {}
            summary_prev = (earlier.parsed_response or {}).get("c4_delivery_verification") or {}
            if audit_prev.get("pilot_move_id") == move["id"] and summary_prev.get("outcome") == "ADVANCE_NOT_ACCEPTED":
                superseded.add(audit_prev.get("reviewed_tutor_message_id"))
        texts = [m.content_text for m in db.scalars(select(Message).where(Message.attempt_id == attempt.id, Message.role == "TUTOR").order_by(Message.sequence_no)).all()
                 if (m.instructional_trace or {}).get("pilot_move_id") == move["id"] and str(m.id) not in superseded]
        result = verifier.verify_move_delivery(move, texts)
        summary = {"status": result["status"], "claims_checked": result["claims_checked"], "contradictions": result["contradictions"],
                   "leaks": result["leaks"], "uncertain": result["uncertain"]}
        semantic = out.decision
        if semantic == "ADVANCE" and result["status"] == "FAIL":
            kind = "C4_DELIVERY_VERIFICATION_CONTRADICTION" if result["contradictions"] else "C4_DELIVERY_VERIFICATION_LEAKAGE"
            summary["outcome"] = "ADVANCE_NOT_ACCEPTED"; summary["failure"] = kind
            out = type(out)(decision="CONTINUE", guidance=(result["guidance"] or "Delivery verification failed.")[:4000])
            self.runtime._event(db, session, kind, {"move_id": move["id"], "contradictions": result["contradictions"][:3], "leaks": result["leaks"][:3]}, attempt.id)
        elif semantic == "ADVANCE" and result["status"] == "FLAG":
            summary["outcome"] = "ADVANCE_ACCEPTED_FLAGGED_FOR_REVIEW"
            self.runtime._event(db, session, "C4_DELIVERY_VERIFICATION_UNCERTAIN", {"move_id": move["id"], "uncertain": result["uncertain"][:3]}, attempt.id)
        else:
            summary["outcome"] = "NO_OVERRIDE"
        return {"summary": summary, "output": out, "semantic_decision": semantic}

    def _pause_after_repair_limit(self, db, session, audit, call, out, reviewed):
        """Record one delivery exception (JUDGE_REPAIR_LIMIT_EXHAUSTED for C1, C4_DELIVERY_REVIEW_REQUIRED for C4) for the active subsection (idempotent).

        Runs inside the Judge-application transaction (nothing is committed here). Learner answers, Tutor/Judge rows and the
        transcript are untouched; the subsection is not completed and no progression happens. If the subsection is no longer
        ACTIVE (already paused, or advanced) nothing is recorded, so reprocessing can never create a second exception.
        """
        attempt = db.get(Attempt, session.current_attempt_id)
        active = db.scalar(select(SubsectionProgress).where(
            SubsectionProgress.attempt_id == attempt.id, SubsectionProgress.subsection_id == audit["subsection_id"],
            SubsectionProgress.status == "ACTIVE"))
        if active is None:
            return False
        detail = {"reason": "JUDGE_REPAIR_LIMIT_EXHAUSTED", "move_id": audit.get("pilot_move_id"),
            "review_mode": audit.get("pilot_review_mode"), "conversation_judge_call_id": str(call.id),
            "judge_guidance": out.guidance, "consecutive_continue_decisions": reviewed,
            "limit": _MAX_AUTONOMOUS_REVIEWS}
        if str(audit["subsection_id"]).startswith("C4."):
            move_id = audit.get("pilot_move_id")
            tutor_ids = [str(m.id) for m in db.scalars(select(Message).where(Message.attempt_id == attempt.id, Message.role == "TUTOR").order_by(Message.sequence_no)).all()
                         if (m.instructional_trace or {}).get("pilot_move_id") == move_id]
            judge_ids = [str(c) for c in db.scalars(select(LLMCall.id).where(LLMCall.attempt_id == attempt.id, LLMCall.purpose == "CONVERSATION_JUDGE").order_by(LLMCall.started_at)).all()]
            detail.update({"reason": "C4_DELIVERY_REVIEW_REQUIRED", "pedagogy_id": audit.get("pedagogy_id") or attempt.pedagogy_id,
                           "tutor_message_ids": tutor_ids, "judge_call_ids": judge_ids[-_MAX_AUTONOMOUS_REVIEWS:],
                           "verification": (getattr(out, "_c4_verification", None) or audit.get("c4_verification")),
                           "note": "Delivery-quality safeguard: the move was NOT approved; no learner mastery judgement is involved."})
        self.runtime.record_v051_delivery_exception(db, session.id, audit["subsection_id"], detail, commit=False)
        return True
    async def _enforce_tutor_word_cap(self, request, prepared, raw, audit):
        """Optional C1 length cap. Returns (raw, []) untouched unless the session stamped a cap for this MOVE reply."""
        cap = audit.get("c1_tutor_word_cap")
        if request.logical_role != "TUTOR" or not cap or audit.get("pilot_response_mode") != "MOVE":
            return raw, []
        from solo_harness.runtime import tutor_word_cap as _cap
        from solo_harness.runtime.v051_conversation import V051TutorOutput
        rewrites, original_ready = [], None
        for retry in range(_cap.MAX_REWRITES + 1):
            try:
                output = V051TutorOutput.model_validate(_decode(raw.structured_candidate or raw.raw_response_text))
            except Exception:
                # Not this check's job to classify malformed output. Hand the raw reply back untouched so the normal
                # validation path in _finalize_received records INVALID_OUTPUT / VALIDATION_FAILURE exactly as with the cap off;
                # nothing here ever publishes it.
                if retry > 0: rewrites.append({"attempt": retry, "unparseable": True, "cap": cap, "accepted": False})
                return raw, rewrites
            if retry == 0: original_ready = output.ready_for_judge
            count = _cap.word_count(output.learner_message)
            consistent = output.ready_for_judge == original_ready
            rewrites.append({"attempt": retry, "word_count": count, "cap": cap, "ready_for_judge": output.ready_for_judge,
                             "expected_ready_for_judge": original_ready, "accepted": count <= cap and consistent})
            if not consistent:
                raise WordRewriteInconsistent("word-limit rewrite changed ready_for_judge; retry the Tutor turn", rewrites)
            if count <= cap: return raw, rewrites
            if retry == _cap.MAX_REWRITES:
                raise WordLimitExceeded(f"Tutor reply exceeded the {cap}-word cap after {_cap.MAX_REWRITES} rewrite requests", rewrites)
            instruction = _cap.rewrite_instruction(count, cap, output.model_dump(mode="json"))
            request = LLMRequest(request.logical_role, uuid.uuid4(), request.retry_group_id, retry + 1, request.provider, request.model,
                                 request.messages + (CanonicalMessage(role="system", content=instruction),),
                                 request.response_schema_name, request.response_schema_version, request.response_json_schema,
                                 request.generation_parameters, request.timeout_seconds, request.audit_context)
            raw = await self.client.send(self.client.prepare(request))
        raise AssertionError("unreachable")
    async def _enforce_claim_validation(self, request, prepared, raw, audit):
        """Phase 4.5: verify generated C2 Tutor claims against session-pinned evidence BEFORE the reply can be persisted as a Message.
        Returns (raw, claim_audit).  The provider's original text is always kept in claim_audit; a bounded correction re-asks with the SAME
        pinned contract.  Raises ClaimValidationRejected (a controlled hold, nothing published) if blocking claims remain."""
        cfg = audit.get("c2_claim_validation")
        if request.logical_role != "TUTOR" or not cfg or cfg.get("mode") not in ("observe", "enforce"):
            return raw, {}
        from solo_harness.runtime import tutor_claims as tc
        from solo_harness.runtime.v051_conversation import V051TutorOutput
        import time as _time
        attempts, original_ready, started = [], None, _time.perf_counter()
        for retry in range(tc.MAX_CORRECTION_ATTEMPTS + 1):
            try:
                output = V051TutorOutput.model_validate(_decode(raw.structured_candidate or raw.raw_response_text))
            except Exception:
                return raw, {"mode": cfg["mode"], "attempts": attempts, "unparseable": True}   # malformed output is classified by the normal path
            if retry == 0: original_ready = output.ready_for_judge
            try:
                ev = tc.build_evidence(cfg["contract_id"], audit["pilot_move_id"], replies=cfg.get("replies", 0),
                                       ready_for_judge=original_ready, response_mode=audit.get("pilot_response_mode", "MOVE"))
                claims, decision = tc.validate_text(output.learner_message, ev, cfg.get("learner_texts", ()))
            except Exception as exc:   # noqa: BLE001 - a validator defect must be visible, and must never let UNVERIFIED text through in enforce mode
                trace = {"mode": cfg["mode"], "validator_version": tc.VALIDATOR_VERSION, "attempts": attempts, "corrections": retry,
                         "outcome": "VALIDATOR_ERROR", "error": repr(exc)[:300], "delivered_attempt": None}
                if cfg["mode"] == "observe":
                    trace["delivered_attempt"] = retry
                    return raw, trace
                raise ClaimValidationRejected("claim validator failed; reply held (fail closed)", [], trace)
            record = tc.audit_attempt(retry, output.learner_message, claims, decision)
            record["evidence_sha256"] = ev.digest(); record["stage"] = ev.stage
            attempts.append(record)
            clean = decision.action == tc.DELIVER
            trace = {"mode": cfg["mode"], "validator_version": tc.VALIDATOR_VERSION, "attempts": attempts, "corrections": retry,
                     "delivered_attempt": retry if clean else None, "validation_ms": round((_time.perf_counter() - started) * 1000, 2)}
            if clean or cfg["mode"] == "observe":
                trace["outcome"] = "DELIVERED_ORIGINAL" if retry == 0 else "DELIVERED_CORRECTED"
                if not clean: trace["outcome"] = "OBSERVED_NOT_BLOCKED"; trace["delivered_attempt"] = 0
                return raw, trace
            if output.ready_for_judge != original_ready:
                trace["outcome"] = "REJECTED_READY_FLAG_CHANGED"
                raise ClaimValidationRejected("claim correction changed ready_for_judge", [], trace)
            if retry == tc.MAX_CORRECTION_ATTEMPTS:
                trace["outcome"] = "REJECTED_AFTER_CORRECTION"
                raise ClaimValidationRejected(f"Tutor reply failed claim validation after {retry} correction attempts", [], trace)
            instruction = tc.correction_instruction(decision, ev)
            request = LLMRequest(request.logical_role, uuid.uuid4(), request.retry_group_id, retry + 1, request.provider, request.model,
                                 request.messages + (CanonicalMessage(role="system", content=instruction),),
                                 request.response_schema_name, request.response_schema_version, request.response_json_schema,
                                 request.generation_parameters, request.timeout_seconds, request.audit_context)
            raw = await self.client.send(self.client.prepare(request))
        raise AssertionError("unreachable")
    def reserve_tutor(self,db,session_id,learner_text=None,commit=True,auto_reviews_since_learner=0,retry_learner_reply=False):
        from solo_harness.runtime.v04_native import TutorProse,tutor_messages
        from solo_harness.studies.v04_instructional import resolve_instructional_instance
        # The session lock is the stage lease: distinct HTTP idempotency keys may
        # not create two Tutor turns for one attempt.
        session=db.scalar(select(Session).where(Session.id==session_id).with_for_update())
        attempt=db.get(Attempt,session.current_attempt_id) if session else None
        if not session or session.phase!="INTERVENTION_ACTIVE": raise ValueError("tutor unavailable")
        active=db.scalar(select(LLMCall.id).where(
            LLMCall.session_id==session.id, LLMCall.attempt_id==attempt.id,
            LLMCall.purpose=="TUTOR", or_(
                LLMCall.status.in_(("STARTED","SENDING")),
                and_(LLMCall.status=="RECEIVED", LLMCall.error_class.is_distinct_from("APPLICATION_FAILURE")),
            ),
        ))
        if active: raise ValueError("a Tutor operation is already active")
        if learner_text is not None:
            candidate=self.runtime._v051(self.runtime._compiled(db,session))
            if candidate and db.scalar(select(LLMCall.id).where(
                LLMCall.attempt_id==attempt.id, LLMCall.purpose=="CONVERSATION_JUDGE",
                LLMCall.status.in_(("STARTED","SENDING","RECEIVED")))):
                raise ValueError("Conversation Judge review is still in progress")
            if not learner_text.strip(): raise ValueError("empty learner response")
            seq=(db.scalar(select(Message.sequence_no).where(Message.attempt_id==attempt.id).order_by(Message.sequence_no.desc())) or 0)+1; db.add(Message(attempt_id=attempt.id,sequence_no=seq,role="LEARNER",content_text=learner_text.strip(),content_format="plain",material_ids=[],exposed_kc_ids=[],exposed_relation_ids=[]))
        if attempt.status=="ASSIGNED": attempt.status="INTERVENTION_ACTIVE"; attempt.intervention_started_at=datetime.now(timezone.utc); session.started_at=session.started_at or datetime.now(timezone.utc)
        compiled=self.runtime._compiled(db,session)
        # Candidate teaching is Tutor-first. The Tutor answers real learner
        # turns; a Judge reviews resulting instruction only when ready.
        if self.runtime._v051(compiled):
            db.flush()
            if learner_text is not None:
                auto_reviews_since_learner = 0
            from solo_harness.runtime.v051_conversation import V051TutorOutput, v051_tutor_prompt
            from solo_harness.studies.v051_native_compiler import resolve_v051_tutor_context
            _, progress=self.runtime._active_v051_progress(db,session)
            dialogue=[{"id":str(message.id),"role":message.role,"content":message.content_text,"instructional_trace":message.instructional_trace}
                      for message in db.scalars(select(Message).where(Message.attempt_id==attempt.id).order_by(Message.sequence_no)).all()]
            context=resolve_v051_tutor_context(compiled,progress.subsection_id,attempt.pedagogy_id)
            state=progress.instructional_state or {}
            instructional = state.get("verified_instructional_instance")
            from solo_harness.studies.controlled_c1 import is_controlled_c1, active_move, c1_instance, contract_hash
            pilot = _controlled.is_controlled(progress)
            if pilot and instructional is None and _controlled.section_of(progress) != "C1":
                # One contract version per session and section: a later attempt must not bind to a newer version than the first one used.
                _controlled.pin_to_session_version(db, progress)
                state = progress.instructional_state or {}
            if instructional is None:
                if pilot:
                    instructional = _controlled.instance(progress.subsection_id, attempt.pedagogy_id, _controlled.bound_contract_id(progress))
                else:
                    from solo_harness.studies.v051_scenarios import resolve_v051_instructional_instance
                    instructional = resolve_v051_instructional_instance(compiled, progress.subsection_id, attempt.pedagogy_id)
                progress.instructional_state = {**state, "verified_instructional_instance": instructional}
                state = progress.instructional_state
            guidance={key: state[key] for key in ("last_action","next_allowed_instruction","conversation_judge_call_id") if key in state} or None
            audit={"v051":True,"attempt_id":str(attempt.id),"subsection_id":progress.subsection_id,
                   "pedagogy_id":attempt.pedagogy_id,"judge_guidance":guidance,"auto_reviews_since_learner":auto_reviews_since_learner}
            if pilot:
                from solo_harness.runtime.v051_conversation import controlled_c1_tutor_prompt
                move, position = _controlled.active_move(compiled, progress)
                controlled = dict(_controlled.state(progress))
                status = controlled.get("status", "TEACHING")
                response_mode, pending_doubt = "MOVE", None
                # A manual retry of a Tutor call that failed on a learner's reply re-uses that already-saved reply (it is the
                # last message and no Tutor message follows it). Without this a retry raised "waiting for the learner".
                reply_text = learner_text
                if reply_text is None and retry_learner_reply and dialogue and dialogue[-1]["role"] == "LEARNER":
                    reply_text = dialogue[-1]["content"]
                if reply_text is not None:
                    learner = next((item for item in reversed(dialogue) if item["role"] == "LEARNER"), None)
                    if status == "APPROVED_AWAITING_NEXT":
                        if learner is None:
                            raise ValueError("missing controlled C1.1 learner message")
                        pending_doubt = {"learner_message_id": learner["id"], "text": learner["content"],
                                         "move_id": move["id"]}
                        controlled.update({"status": "RESPONDING_TO_DOUBT", "pending_doubt": pending_doubt})
                        progress.instructional_state = {**(progress.instructional_state or {}), _controlled.state_key(progress): controlled}
                        response_mode = "DOUBT"
                    elif status == "RESPONDING_TO_DOUBT":
                        pending_doubt = controlled.get("pending_doubt")
                        if not isinstance(pending_doubt, dict):
                            raise ValueError("controlled C1.1 doubt context is missing")
                        if learner is not None:
                            pending_doubt = {**pending_doubt, "learner_message_id": learner["id"], "text": learner["content"]}
                            controlled["pending_doubt"] = pending_doubt
                            progress.instructional_state = {**(progress.instructional_state or {}), _controlled.state_key(progress): controlled}
                        response_mode = "DOUBT"
                    elif status not in ("TEACHING", "AWAITING_LEARNER"):
                        raise ValueError("controlled C1.1 is not ready for a learner message")
                elif status == "RESPONDING_TO_DOUBT":
                    pending_doubt = controlled.get("pending_doubt")
                    if not isinstance(pending_doubt, dict):
                        raise ValueError("controlled C1.1 doubt context is missing")
                    response_mode = "DOUBT"
                elif status != "TEACHING":
                    raise ValueError("controlled C1.1 is waiting for the learner or continuation")
                from solo_harness.studies.controlled_c1 import unambiguous_reply_feedback
                verified_reply = _controlled.unambiguous_reply_feedback(move, reply_text, instructional)
                # CHANGED: preserve mature C1 V3.2 prompt verbatim; C2--C4 get
                # the equivalent move-scoped, schema-identical prompt adapter.
                # Per-session opt-in recorded at creation: resuming never changes it, and sessions that predate it stay off.
                context_revision = None
                if _controlled.section_of(progress) == "C1":
                    from solo_harness.runtime.controlled_c1_prompt_context import conversation_context_revision
                    context_revision = conversation_context_revision(session.runtime_config_snapshot)
                    from solo_harness.runtime.controlled_c1_prompt_context import (
                        CONTEXT_CARRYING_REVISIONS, CONVERSATION_CONTEXT_REVISION_V2, CONVERSATION_CONTEXT_REVISION_V3)
                    # V1 = context; V2 = context + continuity guidance (both frozen); V3 = the flag-off prompt plus two short
                    # targeted rules and NO history, so it needs no approval lookups at all.
                    with_context = context_revision in CONTEXT_CARRYING_REVISIONS
                    targeted = context_revision == CONVERSATION_CONTEXT_REVISION_V3
                    continuity = context_revision == CONVERSATION_CONTEXT_REVISION_V2
                    boundary = None
                    if continuity and position == 0 and progress.order_in_attempt > 1:
                        # First move of a later subsection: the immediately preceding subsection of THIS attempt, only if
                        # completed, and only the move ids its own ledger shows as approved (labels are derived from those).
                        previous = db.scalar(select(SubsectionProgress).where(
                            SubsectionProgress.attempt_id == attempt.id,
                            SubsectionProgress.order_in_attempt == progress.order_in_attempt - 1,
                            SubsectionProgress.status == "COMPLETED"))
                        if previous is not None:
                            boundary = {"subsection_id": previous.subsection_id,
                                        "approved_move_ids": list((previous.move_evidence or {}).keys())}
                    prompt = controlled_c1_tutor_prompt(compiled, context, dialogue, guidance, instructional, move, position,
                                                         verified_reply, response_mode=response_mode, pending_doubt=pending_doubt,
                                                         conversational_continuity=continuity, boundary_evidence=boundary,
                                                         targeted_guidance=targeted,
                                                         conversation_context_enabled=with_context,
                                                         approved_move_message_ids=progress.move_evidence if with_context else None,
                                                         approved_doubt_message_ids=(approved_doubt_message_ids(db, attempt.id, progress.id)
                                                                                     if with_context else None))
                else:
                    from solo_harness.runtime.controlled_unified_prompts import tutor_prompt
                    prompt = tutor_prompt(compiled, context, dialogue, guidance, instructional, move, position,
                                          verified_reply, response_mode=response_mode, pending_doubt=pending_doubt)
                audit.update({"pilot_move_id":move["id"], "pilot_move_index":position,
                              "pilot_contract_sha256":_controlled.contract_hash(progress), "pilot_response_mode":response_mode,
                              "pending_doubt_message_id": pending_doubt.get("learner_message_id") if pending_doubt else None})
                if _controlled.section_of(progress) == "C2":
                    from solo_harness.runtime.tutor_claims import effective_mode as _effective_mode
                    mode = _effective_mode()["mode"]
                    if mode in ("observe", "enforce"):
                        first = next((i for i, d in enumerate(dialogue) if d["role"] == "TUTOR" and (d.get("instructional_trace") or {}).get("pilot_move_id") == move["id"]), None)
                        replies = sum(1 for d in dialogue[first:] if d["role"] == "LEARNER") if first is not None else 0
                        audit["c2_claim_validation"] = {"mode": mode, "contract_id": _controlled.bound_contract_id(progress) or _controlled.ACTIVE_CONTRACT_ID["C2"],
                                                        "replies": replies, "validator": "ekagra.tutor_claims.v1"}
                if context_revision:   # auditable per call in llm_calls.request_payload["audit"]; absent means no context was sent
                    audit["c1_conversation_context_revision"] = context_revision
                if _controlled.section_of(progress) == "C1" and response_mode == "MOVE":
                    from solo_harness.runtime import tutor_word_cap as _cap
                    word_cap = _cap.cap_for_move(session.runtime_config_snapshot, move["id"])
                    if word_cap:   # absent unless the session opted in AND a cap exists: flag-off audit payloads are unchanged
                        audit["c1_tutor_word_cap"] = word_cap
            else:
                prompt = v051_tutor_prompt(compiled,progress,context,dialogue,guidance,instructional)
            messages=(CanonicalMessage(role="system",content=prompt),)
            call=self._reserve(db,session,attempt,None,"TUTOR",messages,V051TutorOutput,audit)
            if commit: db.commit()
            return call
        cell=compiled.cells[f"{attempt.transition_id}:{attempt.pedagogy_id}"]; dialogue=db.scalars(select(Message).where(Message.attempt_id==attempt.id).order_by(Message.sequence_no)).all()
        details=dict(attempt.outcome_details or {}); instructional=details.get("v04_instructional_instance")
        if instructional is None:
            instructional=resolve_instructional_instance(self._science(),cell["id"])
            details["v04_instructional_instance"]=instructional; attempt.outcome_details=details
        messages=tutor_messages(self._science(),cell["id"],[{"role":"assistant" if m.role=="TUTOR" else "user","content":m.content_text} for m in dialogue],instructional); call=self._reserve(db,session,attempt,None,"TUTOR",messages,TutorProse,{"v04":True,"cell_id":cell["id"],"instructional_instance_id":instructional["instance_id"]})
        if commit: db.commit()
        return call
    def reserve_conversation_judge(self,db,session_id,commit=True,auto_reviews_since_learner=0):
        """Review the latest active-subsection Tutor instruction."""
        from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, conversation_judge_prompt
        from solo_harness.studies.v051_native_compiler import resolve_v051_tutor_context
        session=db.scalar(select(Session).where(Session.id==session_id).with_for_update()); attempt=db.get(Attempt,session.current_attempt_id) if session else None
        compiled=self.runtime._compiled(db,session) if session else None
        if not session or not attempt or session.phase!="INTERVENTION_ACTIVE" or not self.runtime._v051(compiled): raise ValueError("Conversation Judge is unavailable")
        progress=db.scalar(select(SubsectionProgress).where(SubsectionProgress.attempt_id==attempt.id,SubsectionProgress.status=="ACTIVE").with_for_update())
        if progress is None: raise ValueError("no active v0.5 subsection")
        dialogue_rows=db.scalars(select(Message).where(Message.attempt_id==attempt.id).order_by(Message.sequence_no)).all()
        tutor_rows=[message for message in dialogue_rows if message.role=="TUTOR" and isinstance(message.instructional_trace,dict) and message.instructional_trace.get("subsection_id")==progress.subsection_id]
        if not tutor_rows: raise ValueError("Conversation Judge requires active-subsection Tutor instruction")
        reviewed_tutor=tutor_rows[-1]
        if dialogue_rows[-1].id != reviewed_tutor.id:
            raise ValueError("Conversation Judge must review the Tutor response to the latest learner turn")
        latest=next((message for message in reversed(dialogue_rows) if message.role=="LEARNER" and message.sequence_no>tutor_rows[0].sequence_no),None)
        active=db.scalar(select(LLMCall.id).where(LLMCall.attempt_id==attempt.id,LLMCall.purpose=="CONVERSATION_JUDGE",LLMCall.status.in_(("STARTED","SENDING","RECEIVED"))))
        if active: raise ValueError("a Conversation Judge operation is already active")
        dialogue=[{"id":str(message.id),"role":message.role,"content":message.content_text,"instructional_trace":message.instructional_trace} for message in dialogue_rows]
        context=resolve_v051_tutor_context(compiled,progress.subsection_id,attempt.pedagogy_id)
        from solo_harness.studies.controlled_c1 import is_controlled_c1, active_move, contract, contract_hash
        pilot=_controlled.is_controlled(progress)
        audit={"v051":True,"attempt_id":str(attempt.id),"subsection_id":progress.subsection_id,
               "latest_learner_message_id":str(latest.id) if latest else None,
               "reviewed_tutor_message_id":str(reviewed_tutor.id),"auto_reviews_since_learner":auto_reviews_since_learner}
        if pilot:
            from solo_harness.runtime.v051_conversation import controlled_c1_judge_prompt
            move, position = _controlled.active_move(compiled, progress)
            controlled = _controlled.state(progress)
            status = controlled.get("status")
            review_mode = "DOUBT_REVIEW" if status == "REVIEWING_DOUBT" else "MOVE_REVIEW"
            if status not in ("REVIEWING_MOVE", "REVIEWING_DOUBT"):
                raise ValueError("controlled C1.1 is not ready for Judge review")
            pending_doubt = controlled.get("pending_doubt") if review_mode == "DOUBT_REVIEW" else None
            if review_mode == "DOUBT_REVIEW" and not isinstance(pending_doubt, dict):
                raise ValueError("controlled C1.1 doubt review is missing its learner message")
            if (reviewed_tutor.instructional_trace or {}).get("pilot_move_id") != move["id"]:
                raise ValueError("latest Tutor response is not from the active controlled move")
            all_moves=_controlled.moves(progress)
            # CHANGED: the audit/decision machinery is common; prompt science is section-specific.
            if _controlled.section_of(progress) == "C1":
                prompt = controlled_c1_judge_prompt(compiled, context, dialogue,
                    (progress.instructional_state or {}).get("verified_instructional_instance"),
                    move, position, position == len(all_moves)-1, progress.move_evidence or {},
                    review_mode=review_mode, pending_doubt=pending_doubt)
            else:
                from solo_harness.runtime.controlled_unified_prompts import judge_prompt
                prompt = judge_prompt(compiled, context, dialogue,
                    (progress.instructional_state or {}).get("verified_instructional_instance"),
                    move, position, position == len(all_moves)-1, progress.move_evidence or {},
                    review_mode=review_mode, pending_doubt=pending_doubt)
            audit.update({"pilot_move_id":move["id"],"pilot_move_index":position,
                          "pilot_contract_sha256":_controlled.contract_hash(progress), "pilot_review_mode":review_mode,
                          "pending_doubt_message_id": pending_doubt.get("learner_message_id") if pending_doubt else None})
        else:
            prompt=conversation_judge_prompt(compiled,progress,context,dialogue,(progress.instructional_state or {}).get("verified_instructional_instance"))
        call=self._reserve(db,session,attempt,None,"CONVERSATION_JUDGE",(CanonicalMessage(role="system",content=prompt),),ConversationJudgeOutput,audit)
        if commit: db.commit()
        return call
    def reserve_assessment(self,db,session_id,assessment_id=None,commit=True):
        # The build row is a durable constructor lease.  Locking the session and
        # reusing an active lease prevents duplicate builds after retries or when
        # two recovery workers observe the same interrupted transition.
        session=db.scalar(select(Session).where(Session.id==session_id).with_for_update())
        if not session: raise ValueError("session unavailable")
        attempt=db.get(Attempt,session.current_attempt_id); item=db.get(AssessmentInstance,assessment_id) if assessment_id else db.scalar(select(AssessmentInstance).where(AssessmentInstance.attempt_id==attempt.id))
        if not item: raise ValueError("assessment unavailable")
        existing=db.scalar(select(LLMCall).where(LLMCall.assessment_instance_id==item.id,LLMCall.purpose=="ASSESSMENT_BUILD",LLMCall.status.in_(["STARTED","RECEIVED"])).order_by(LLMCall.started_at.desc()).with_for_update())
        if existing:
            return existing.id
        if session.phase!="ASSESSMENT_GENERATING" or item.status!="GENERATING": raise ValueError("assessment unavailable")
        # This is an orchestration marker only.  The constructor below creates the
        # real writer/reviewer LLMCall rows; do not spend a redundant provider call.
        version = "v051" if self.runtime._v051(self.runtime._compiled(db,session)) else "v04"
        call=LLMCall(session_id=session.id,attempt_id=attempt.id,assessment_instance_id=item.id,purpose="ASSESSMENT_BUILD",status="STARTED",retry_group_id=uuid.uuid4(),retry_number=0,provider=self.settings.llm_provider,model=self.settings.tutor_model or "",generation_parameters={},compiled_prompt_text=None,request_payload={"operation":f"{version}_assessment_build"},request_body_text="{}")
        db.add(call); db.flush(); item.generation_llm_call_id=call.id; self.runtime._event(db,session,f"{version.upper()}_ASSESSMENT_BUILD_RESERVED",{"assessment_id":str(item.id),"call_id":str(call.id)},attempt.id)
        if commit: db.commit()
        return call.id
    def reserve_f1_judge(self,db,session_id,response,commit=True):
        from solo_harness.runtime.v04_native import SubjectiveJudgment,judge_messages
        from solo_harness.runtime.v051_judge import V05SubjectiveJudgment
        session=db.scalar(select(Session).where(Session.id==session_id).with_for_update())
        attempt=db.get(Attempt,session.current_attempt_id) if session else None; item=db.get(AssessmentInstance,response.assessment_instance_id)
        if session.phase!="ASSESSMENT_AWAITING_EVALUATION": raise ValueError("judge unavailable")
        active=db.scalar(select(LLMCall.id).where(
            LLMCall.session_id==session.id, LLMCall.attempt_id==attempt.id, LLMCall.purpose=="JUDGE",
            or_(LLMCall.status.in_(("STARTED","SENDING")), and_(LLMCall.status=="RECEIVED", LLMCall.error_class.is_distinct_from("APPLICATION_FAILURE"))),
        ))
        if active: raise ValueError("a Judge operation is already active")
        resolved=(item.frozen_private_snapshot or {}).get("subjective_resolved")
        if not resolved: raise ValueError("missing frozen subjective context")
        compiled=self.runtime._compiled(db,session)
        if self.runtime._v051(compiled):
            from solo_harness.runtime.v051_assessment import v051_judge_messages
            messages=v051_judge_messages(compiled,resolved,item.frozen_public_snapshot["subjective"]["prompt"],response.response_text)
            schema=V05SubjectiveJudgment
            audit={"v051_blind":True,"isolation":"no_tutor_or_assessment_mcq_inputs"}
        else:
            schema=SubjectiveJudgment
            messages=judge_messages(self._science(),resolved,item.frozen_public_snapshot["subjective"]["prompt"],response.response_text)
            audit={"v04_blind":True}
        call=self._reserve(db,session,attempt,item,"JUDGE",messages,schema,audit)
        if commit: db.commit()
        return call
    async def _call(self,role,messages,schema):
        raw=await self.client.send(self.client.prepare(self._request(role,messages,self.settings.judge_model if role=="JUDGE" else self.settings.tutor_model,schema,{}))); return schema.model_validate(_decode(raw.structured_candidate or raw.raw_response_text)),raw
    async def _freeze(self,db,call,session,attempt):
        from solo_harness.runtime.v04_assessment import construct_four_item_assessment
        from solo_harness.runtime.v04_recorded import AssessmentCheckpoint, PersistedModelInvoker
        item=db.get(AssessmentInstance,call.assessment_instance_id); compiled=self.runtime._compiled(db,session)
        if self.runtime._v051(compiled):
            # Fixed forms are executable source content, not an LLM generation
            # pathway.  Freeze the chosen immutable A/B/C form atomically.
            if item.blueprint_snapshot.get("task_type") == "V051_FIXED_ASSESSMENT":
                from solo_harness.runtime.fixed_assessment import construct_fixed_assessment
                # Phase 4.3: a session pinned through the research-version selector freezes ITS pinned bank; any other session is unchanged.
                from solo_harness.runtime import research_versions as _rv
                blueprint=_rv.blueprint_with_pinned_bank(session,item.blueprint_snapshot)
                package=construct_fixed_assessment(compiled,blueprint)
                _pin=_rv.session_pin(session)
                if _pin is not None and blueprint.get("transition_id")=="C2":
                    _rv.check_frozen_matches_pin(session,package)
                    package["metadata"]={**package["metadata"],"research_configuration_id":_pin["configuration_id"],"assessment_bank_selected_at":_pin["assessment"]["selected_at"]}
                item=db.scalar(select(AssessmentInstance).where(AssessmentInstance.id==item.id).with_for_update())
                item.frozen_public_snapshot=package["public"]
                item.frozen_private_snapshot=package["private"]
                item.frozen_metadata_snapshot=package["metadata"]
                item.frozen_package_fingerprint=package["fingerprint"]
                item.frozen_schema_version="v051.fixed.1"
                item.delivery_status=package["status"]
                item.frozen_at=datetime.now(timezone.utc)
                item.status="ACTIVE"
                attempt.status="ASSESSMENT_ACTIVE"
                session.phase="ASSESSMENT_ACTIVE"
                call.status="SUCCEEDED"
                call.completed_at=datetime.now(timezone.utc)
                call.parsed_response={"frozen":True,"items":4,"fixed":True,"v051":True}
                self.runtime._event(db,session,"V051_FIXED_ASSESSMENT_FROZEN",{"assessment_id":str(item.id),"fingerprint":package["fingerprint"]},attempt.id)
                db.commit()
                return
            if compiled.authored["v051"].get("fixed_assessment_banks"):
                raise ValueError("fixed-bank v0.5 study cannot dynamically generate assessment questions")
            from solo_harness.runtime.v051_assessment import construct_v051_assessment
            from solo_harness.runtime.persisted_calls import AssessmentCheckpoint, PersistedModelInvoker
            # Treat every previously exposed instructional and assessment case
            # in this learner session as a reuse collision, including retries.
            from solo_harness.studies.v051_scenarios import scientific_case_fingerprints
            instructional = [row.instructional_state.get("verified_instructional_instance", {})
                             for row in db.scalars(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id)).all()]
            fingerprints = {fingerprint for record in instructional for fingerprint in record.get("case_fingerprints", [])}
            earlier_attempt_ids = [row.id for row in db.scalars(select(Attempt).where(Attempt.session_id == session.id)).all()]
            for prior in db.scalars(select(AssessmentInstance).where(AssessmentInstance.attempt_id.in_(earlier_attempt_ids))).all():
                if prior.id == item.id:
                    continue
                checkpoints = (prior.frozen_metadata_snapshot or {}).get("generation_checkpoints", {})
                for record in checkpoints.values():
                    cases = (record.get("case") or {}).get("cases") if isinstance(record, dict) else None
                    if cases:
                        fingerprints.update(scientific_case_fingerprints(cases))
            package=await construct_v051_assessment(compiled,item.blueprint_snapshot,PersistedModelInvoker(db,self,session.id,item.id,audit_version="v051"),AssessmentCheckpoint(db,item.id),completed=AssessmentCheckpoint(db,item.id).completed(),prior_instructional_fingerprints=fingerprints)
            item=db.scalar(select(AssessmentInstance).where(AssessmentInstance.id==item.id).with_for_update())
            metadata={**package["metadata"],"generation_checkpoints":dict((item.frozen_metadata_snapshot or {}).get("generation_checkpoints",{}))}
            item.frozen_public_snapshot=package["public"]; item.frozen_private_snapshot=package["private"]; item.frozen_metadata_snapshot=metadata; item.frozen_package_fingerprint=package["fingerprint"]; item.frozen_schema_version="v051.native.1"; item.delivery_status=package["status"]; item.frozen_at=datetime.now(timezone.utc); item.status="ACTIVE"; attempt.status="ASSESSMENT_ACTIVE"; session.phase="ASSESSMENT_ACTIVE"; call.status="SUCCEEDED"; call.completed_at=datetime.now(timezone.utc); call.parsed_response={"frozen":True,"items":4,"v051":True}; self.runtime._event(db,session,"V051_ASSESSMENT_FROZEN",{"assessment_id":str(item.id),"fingerprint":package["fingerprint"]},attempt.id); db.commit(); return
        scientific=self._science()
        records=db.scalars(select(Attempt).where(Attempt.session_id==session.id)).all()
        instructional=[(a.outcome_details or {}).get("v04_instructional_instance") for a in records]
        instructional=[x for x in instructional if x]
        package=await construct_four_item_assessment(scientific,item.assessment_form_id,PersistedModelInvoker(db,self,session.id,item.id),AssessmentCheckpoint(db,item.id),completed=AssessmentCheckpoint(db,item.id).completed(),prior_instructional_instance_ids={x["instance_id"] for x in instructional},prior_instructional_case_fingerprints={f for x in instructional for f in x.get("case_fingerprints",[])})
        # All four checkpoint records already exist.  This final mutation is the
        # only public/private package freeze and happens as one transaction.
        item=db.scalar(select(AssessmentInstance).where(AssessmentInstance.id==item.id).with_for_update())
        metadata={**package["metadata"],"generation_checkpoints":dict((item.frozen_metadata_snapshot or {}).get("generation_checkpoints",{}))}
        item.frozen_public_snapshot=package["public"]; item.frozen_private_snapshot=package["private"]; item.frozen_metadata_snapshot=metadata; item.frozen_package_fingerprint=package["fingerprint"]; item.frozen_schema_version="v04.native.2"; item.delivery_status=package["status"]; item.frozen_at=datetime.now(timezone.utc); item.status="ACTIVE"; attempt.status="ASSESSMENT_ACTIVE"; session.phase="ASSESSMENT_ACTIVE"; call.status="SUCCEEDED"; call.completed_at=datetime.now(timezone.utc); call.parsed_response={"frozen":True,"items":4}; self.runtime._event(db,session,"V04_ASSESSMENT_FROZEN",{"assessment_id":str(item.id),"fingerprint":package["fingerprint"]},attempt.id); db.commit()
    def _saved_candidate(self, call):
        payload=call.response_payload or {}
        message=((payload.get("choices") or [{}])[0].get("message") or {})
        return message.get("parsed") or message.get("content") or call.raw_response_text
    def _application_failure(self, db, call_id, exc):
        """Keep a persisted provider response available for local re-application."""
        db.rollback()
        call=db.scalar(select(LLMCall).where(LLMCall.id==call_id).with_for_update())
        if call and call.status=="RECEIVED":
            payload=dict(call.request_payload or {})
            failures=list(payload.get("response_application_failures", []))
            failures.append({"at":datetime.now(timezone.utc).isoformat(),"message":str(exc)[:500]})
            call.request_payload={**payload,"response_application_failures":failures}
            call.error_class="APPLICATION_FAILURE"; call.error_message=str(exc)[:4000]; call.completed_at=None
            db.commit()

    def _reject_conversation_judge(self, db, call_id, output, exc):
        """Rollback every attempted lifecycle mutation before recording rejection."""
        db.rollback()
        call=db.scalar(select(LLMCall).where(LLMCall.id==call_id).with_for_update())
        if call and call.status=="RECEIVED":
            call.parsed_response=output.model_dump(mode="json")
            call.status="INVALID_OUTPUT"
            call.error_class=getattr(exc, "error_class", "SEMANTIC_VALIDATION_FAILURE")
            call.error_message=str(exc)[:4000]
            call.completed_at=datetime.now(timezone.utc)
            db.commit()

    def _hold_historical_v051_call(self, db, call, version_label):
        """Keep incompatible candidate calls auditable without reinterpreting them."""
        call.status="TECHNICAL_HOLD"
        call.error_class="HISTORICAL_CONTRACT_INCOMPATIBLE"
        call.error_message=(f"Historical Tutor/Conversation Judge response is retained for audit only; "
                            f"it cannot be parsed using the current v0.5 contract (study version {version_label}).")
        call.completed_at=datetime.now(timezone.utc)
        db.commit()

    async def _finalize_received(self, db, call_id):
        """Apply one saved provider response exactly once; never call the provider."""
        from solo_harness.runtime.v04_native import MCQProse, SemanticReview, SubjectiveJudgment, SubjectiveProse, SubjectiveReview, TutorProse
        from solo_harness.runtime.native_contracts import MCQProse as NativeMCQProse, SemanticReview as NativeSemanticReview, SubjectiveProse as NativeSubjectiveProse, SubjectiveReview as NativeSubjectiveReview
        from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, V051TutorOutput
        from solo_harness.runtime.v051_judge import V05SubjectiveJudgment
        call=db.scalar(select(LLMCall).where(LLMCall.id==call_id).with_for_update())
        if not call or call.status!="RECEIVED": return
        session=db.get(Session,call.session_id)
        version=db.get(StudyVersion,session.study_version_id) if session else None
        audit=call.request_payload.get("audit") or {}
        if audit.get("v051") and call.purpose in ("TUTOR","CONVERSATION_JUDGE") and (version is None or version.content_version not in {"v0.5", "v0.5.2", "v0.5.3", "v0.5.4", "v0.5.5"}):
            self._hold_historical_v051_call(db,call,version.content_version if version else "unknown")
            return
        v051_call = bool((call.request_payload.get("audit") or {}).get("v051"))
        schemas={"TUTOR":V051TutorOutput if v051_call else TutorProse,"ASSESSMENT_WRITER":(NativeMCQProse if call.request_payload.get("schema_name")=="MCQProse" else NativeSubjectiveProse) if v051_call else (MCQProse if call.request_payload.get("schema_name")=="MCQProse" else SubjectiveProse),"SEMANTIC_REVIEW":(NativeSemanticReview if call.request_payload.get("schema_name")=="SemanticReview" else NativeSubjectiveReview) if v051_call else (SemanticReview if call.request_payload.get("schema_name")=="SemanticReview" else SubjectiveReview),"JUDGE":V05SubjectiveJudgment if call.request_payload.get("schema_name")=="V05SubjectiveJudgment" else SubjectiveJudgment,"CONVERSATION_JUDGE":ConversationJudgeOutput}
        schema=schemas.get(call.purpose)
        if schema is None:
            return
        try:
            out=schema.model_validate(_decode(self._saved_candidate(call)))
        except Exception as exc:
            call.status="INVALID_OUTPUT"; call.error_class="VALIDATION_FAILURE"; call.error_message=str(exc)[:4000]; call.completed_at=datetime.now(timezone.utc); db.commit(); return
        try:
            attempt=db.get(Attempt,call.attempt_id)
            audit=(call.request_payload or {}).get("audit", {})
            # A previously failed local application is now being re-applied.
            # Clear the marker only inside the successful transaction.
            call.error_class=None; call.error_message=None
            if call.purpose=="CONVERSATION_JUDGE":
                verification = self._c4_verify_before_advance(db, session, attempt, audit, out)
                if verification is not None:
                    audit["c4_verification"] = verification["summary"]
                    out = verification["output"]
                try:
                    decision=self.runtime.apply_v051_conversation_judge(db,session.id,call.id,out,commit=False)
                except ConversationJudgeRejected as exc:
                    self._reject_conversation_judge(db,call.id,out,exc); return
                call.parsed_response=out.model_dump(mode="json"); call.status="SUCCEEDED"; call.completed_at=datetime.now(timezone.utc)
                if verification is not None:
                    call.parsed_response = {**call.parsed_response, "c4_delivery_verification": verification["summary"], "semantic_judge_decision": verification["semantic_decision"]}
                next_call = None
                pilot_review = bool(audit.get("pilot_move_id"))
                if (decision.action == "CONTINUE" and session.phase == "INTERVENTION_ACTIVE") or (
                        not pilot_review and decision.action != "HOLD" and session.phase == "INTERVENTION_ACTIVE"):
                    # The Judge is a real controller: its stored guidance is
                    # compiled into the next Tutor request, rather than merely
                    # being displayed or left for an external caller to use.
                    reviewed = int(audit.get("auto_reviews_since_learner", 0))
                    if _c1_repair_limit_reached(decision.action, pilot_review, reviewed, audit) or _c4_repair_limit_reached(decision.action, pilot_review, reviewed, audit):
                        # C1 move reviews only (doubt reviews and C2-C4, which share this branch, keep their behaviour): the Judge has asked for a repair
                        # _MAX_AUTONOMOUS_REVIEWS times in a row. Stop generating Tutor turns and record an explicit,
                        # auditable staff-review state through the existing delivery-exception lifecycle, rather than
                        # publishing one more unreviewed Tutor message and silently returning to TEACHING.
                        self._pause_after_repair_limit(db, session, audit, call, out, reviewed)
                    else:
                        next_call = self.reserve_tutor(db, session.id, commit=False,
                            auto_reviews_since_learner=(reviewed if pilot_review else (0 if decision.action == "ADVANCE" else reviewed)))
                db.commit(); return next_call or decision
            if call.purpose in ("ASSESSMENT_WRITER","SEMANTIC_REVIEW"):
                # A received assessment role is applied as its own durable result.
                # Accepted-item checkpoints remain the constructor's recovery boundary.
                call.parsed_response=out.model_dump(mode="json"); call.status="SUCCEEDED"; call.completed_at=datetime.now(timezone.utc); db.commit(); return
            if call.purpose=="TUTOR":
                if not db.scalar(select(Message.id).where(Message.llm_call_id==call.id)):
                    seq=(db.scalar(select(Message.sequence_no).where(Message.attempt_id==attempt.id).order_by(Message.sequence_no.desc())) or 0)+1
                    if self.runtime._v051(self.runtime._compiled(db,session)):
                        trace={"subsection_id":audit["subsection_id"],"pedagogy_id":audit["pedagogy_id"],"ready_for_judge":out.ready_for_judge}
                        if audit.get("pilot_move_id"):
                            from solo_harness.studies.controlled_c1 import active_move, visual_descriptor
                            _, pilot_progress = self.runtime._active_v051_progress(db, session)
                            move, position = _controlled.active_move(self.runtime._compiled(db,session), pilot_progress)
                            if (move["id"] != audit["pilot_move_id"] or position != audit["pilot_move_index"]
                                    or audit.get("pilot_contract_sha256") != _controlled.state(pilot_progress)["contract_sha256"]):
                                raise ValueError("stale controlled C1.1 Tutor response")
                            trace.update({"pilot_move_id":move["id"], "pilot_contract_sha256":audit["pilot_contract_sha256"],
                                          "pilot_response_mode":audit.get("pilot_response_mode", "MOVE")})
                            earlier=db.scalars(select(Message).where(Message.attempt_id==attempt.id, Message.role=="TUTOR").order_by(Message.sequence_no)).all()
                            prior_current=[m for m in earlier if (m.instructional_trace or {}).get("pilot_move_id")==move["id"]]
                            # A visual appears once at the first message, with an optional
                            # verified resolution after the actual guided response.
                            visual=None
                            if not prior_current:
                                visual=_controlled.visual_descriptor(move, pilot_progress.instructional_state["verified_instructional_instance"], "prompt" if move["learner_response_policy"] == "guided" else "complete")  # CHANGED
                            elif (out.ready_for_judge and _controlled.has_visual(move)
                                  and move["learner_response_policy"] == "guided"
                                  and audit.get("pilot_response_mode", "MOVE") == "MOVE"):  # CHANGED: a doubt reply is not the move's answer
                                all_rows=db.scalars(select(Message).where(Message.attempt_id==attempt.id).order_by(Message.sequence_no)).all()
                                if move_answer_reply_exists(all_rows, move["id"], seq):
                                    visual=_controlled.visual_descriptor(move, pilot_progress.instructional_state["verified_instructional_instance"], "complete")
                            if visual:
                                trace["pilot_visual"] = visual
                            cv = (call.request_payload or {}).get("claim_validation")
                            if cv:   # per-message validation record: raw vs delivered text, verdicts, corrections (no migration: JSON trace)
                                last = cv["attempts"][-1] if cv.get("attempts") else {}
                                trace["claim_validation"] = {"mode": cv.get("mode"), "validator_version": cv.get("validator_version"), "outcome": cv.get("outcome"),
                                    "corrections": cv.get("corrections", 0), "delivered_attempt": cv.get("delivered_attempt"),
                                    "raw_response_sha256": (cv["attempts"][0]["response_sha256"] if cv.get("attempts") else None),
                                    "delivered_response_sha256": last.get("response_sha256"), "verdict_summary": last.get("summary"),
                                    "evidence_sha256": last.get("evidence_sha256"), "stage": last.get("stage")}
                    else:
                        trace={"fidelity_note":out.fidelity_note}
                    message=Message(attempt_id=attempt.id,sequence_no=seq,role="TUTOR",content_text=out.learner_message,content_format="markdown",llm_call_id=call.id,instructional_trace=trace,material_ids=[],exposed_kc_ids=[],exposed_relation_ids=[])
                    db.add(message); db.flush()
                else:
                    message=db.scalar(select(Message).where(Message.llm_call_id==call.id))
                call.parsed_response=out.model_dump(mode="json"); call.status="SUCCEEDED"; call.completed_at=datetime.now(timezone.utc)
                if self.runtime._v051(self.runtime._compiled(db,session)):
                    reviewed=int(audit.get("auto_reviews_since_learner", 0))
                    wants_review = out.ready_for_judge and reviewed < _MAX_AUTONOMOUS_REVIEWS
                    if wants_review and audit.get("pilot_move_id"):
                        from solo_harness.studies.controlled_c1 import active_move
                        _, pilot_progress=self.runtime._active_v051_progress(db,session)
                        current, _=_controlled.active_move(self.runtime._compiled(db,session),pilot_progress)
                        response_mode = audit.get("pilot_response_mode", "MOVE")
                        if response_mode == "MOVE" and current["learner_response_policy"] == "guided":
                            # Wait for a real learner reply following the first prompt.
                            # A premature Tutor readiness flag cannot trigger a Judge
                            # rejection or turn a guided move into a monologue.
                            all_rows=db.scalars(select(Message).where(Message.attempt_id==attempt.id).order_by(Message.sequence_no)).all()
                            first=next((row for row in all_rows if row.role=="TUTOR" and
                                (row.instructional_trace or {}).get("pilot_move_id")==current["id"]),None)
                            wants_review=bool(first and any(row.role=="LEARNER" and
                                first.sequence_no < row.sequence_no < message.sequence_no for row in all_rows))
                        controlled = dict(_controlled.state(pilot_progress))
                        if wants_review:
                            controlled["status"] = "REVIEWING_DOUBT" if response_mode == "DOUBT" else "REVIEWING_MOVE"
                        elif response_mode == "MOVE":
                            controlled["status"] = "AWAITING_LEARNER"
                        pilot_progress.instructional_state = {**(pilot_progress.instructional_state or {}),
                                                            _controlled.state_key(pilot_progress): controlled}  # CHANGED
                    elif audit.get("pilot_move_id"):
                        # A guided question is the only ordinary state that waits
                        # for an actual learner reply without a Judge call.
                        from solo_harness.studies.controlled_c1 import active_move
                        _, pilot_progress=self.runtime._active_v051_progress(db,session)
                        controlled = dict(_controlled.state(pilot_progress))
                        if audit.get("pilot_response_mode", "MOVE") == "MOVE":
                            current, _ = _controlled.active_move(self.runtime._compiled(db,session), pilot_progress)
                            controlled["status"] = "AWAITING_LEARNER" if current["learner_response_policy"] == "guided" else "TEACHING"
                            pilot_progress.instructional_state = {**(pilot_progress.instructional_state or {}),
                                                            _controlled.state_key(pilot_progress): controlled}  # CHANGED
                    next_call=(self.reserve_conversation_judge(db, session.id, commit=False,
                        auto_reviews_since_learner=reviewed + 1) if wants_review else None)
                elif out.teaching_complete and session.phase=="INTERVENTION_ACTIVE":
                    # End instruction, but do not select a blueprint or call the
                    # assessment writer until the learner records mental effort.
                    self.runtime.complete_intervention(db,session.id,"TUTOR_COMPLETE",commit=False)
                db.commit()
                return next_call if self.runtime._v051(self.runtime._compiled(db,session)) else None
            call.parsed_response=out.model_dump(mode="json"); call.status="SUCCEEDED"; call.completed_at=datetime.now(timezone.utc)
            # v0.5: null means an honest technical/scientific review hold; 0
            # means a gradable incorrect answer. V0.4 retains its exact-quote
            # provenance contract without imposing it on v0.5.
            v05_judgment = isinstance(out, V05SubjectiveJudgment)
            gradable = (out.subjective_points is not None if v05_judgment else
                        out.gradable_status == "GRADABLE" and out.subjective_points is not None and not out.review_reason)
            if gradable:
                if not v05_judgment:
                    from solo_harness.runtime.v04_native import validate_judge_quotes
                    response = db.scalar(select(AssessmentResponse).where(
                        AssessmentResponse.assessment_instance_id == call.assessment_instance_id
                    ))
                    try:
                        validate_judge_quotes(out, response.response_text if response else "")
                    except ValueError as exc:
                        call.error_class="REVIEW_HOLD"; call.error_message=str(exc)[:4000]
                        db.commit()
                        return
                from solo_harness.runtime.assessment_execution import finalize_assessment_evaluation
                if not db.scalar(select(V04Evaluation.id).join(AssessmentResponse, V04Evaluation.assessment_response_id==AssessmentResponse.id).where(AssessmentResponse.assessment_instance_id==call.assessment_instance_id)):
                    finalize_assessment_evaluation(db,self.runtime,session.id,out,call.id)
                else: db.commit()
            else:
                call.error_class="REVIEW_HOLD"; call.error_message=out.reason if v05_judgment else out.review_reason; db.commit()
        except Exception as exc:
            self._application_failure(db,call_id,exc)
    async def execute(self,db,call_id):
        call=db.scalar(select(LLMCall).where(LLMCall.id==call_id).with_for_update())
        if not call: return
        if call.status=="RECEIVED":
            next_call = await self._finalize_received(db,call.id)
            if isinstance(next_call, uuid.UUID): await self.execute(db,next_call)
            return
        if call.status!="STARTED": return
        if call.purpose=="ASSESSMENT_BUILD":
            session=db.get(Session,call.session_id); attempt=db.get(Attempt,call.attempt_id); await self._freeze(db,call,session,attempt); return
        # Persist the send lease, then release the database transaction before
        # provider I/O and retry sleeps.  A second worker observes SENDING.
        request_payload=dict(call.request_payload); request_body=call.request_body_text; purpose=call.purpose; model=call.model
        call.status="SENDING"; db.commit()
        transient=[]; word_limit_rewrites=[]
        try:
            schema=type("Schema",(),{"__name__":request_payload["schema_name"],"model_json_schema":staticmethod(lambda:request_payload["schema"])})
            request=self._request(purpose,tuple(CanonicalMessage.model_validate(x) for x in request_payload["messages"]),model,schema,request_payload.get("audit") or {})
            prepared=PreparedLLMRequest(request,json.loads(request_body),request_body,{})
            for automatic_attempt in range(3):
                try:
                    raw=await self.client.send(prepared); break
                except ProviderError as exc:
                    transient.append({"attempt":automatic_attempt+1,"error_class":exc.error_class,"message":str(exc)[:500]})
                    if not exc.retryable or automatic_attempt==2: raise
                    await asyncio.sleep(2**automatic_attempt)
            raw, word_limit_rewrites = await self._enforce_tutor_word_cap(request, prepared, raw, request_payload.get("audit") or {})
            raw, claim_validation = await self._enforce_claim_validation(request, prepared, raw, request_payload.get("audit") or {})
            call=db.scalar(select(LLMCall).where(LLMCall.id==call_id).with_for_update())
            if not call or call.status!="SENDING": return
            call.request_payload={**call.request_payload,"automatic_transport_retries":transient,
                                  **({"tutor_word_limit_rewrites":word_limit_rewrites} if word_limit_rewrites else {}),
                                  **({"claim_validation":claim_validation} if claim_validation else {})}
            call.provider_request_id=raw.provider_request_id; call.raw_response_text=raw.raw_response_text; call.response_payload=raw.response_payload; call.latency_ms=raw.latency_ms; call.status="RECEIVED"; db.commit()
            next_call = await self._finalize_received(db,call_id)
            if isinstance(next_call, uuid.UUID): await self.execute(db,next_call)
        except Exception as exc:
            db.rollback()
            call=db.scalar(select(LLMCall).where(LLMCall.id==call_id).with_for_update())
            if call and call.status=="SENDING":
                rejected = isinstance(exc, TutorDeliveryRejected)
                rewrites = exc.rewrite_audit if rejected else []
                call.request_payload={**call.request_payload,"automatic_transport_retries":transient,
                                      **({"tutor_word_limit_rewrites":rewrites} if rewrites else {}),
                                      **({"claim_validation":exc.claim_audit} if rejected and getattr(exc,"claim_audit",None) else {})}
                # Existing behaviour is unchanged for every other exception: FAILED / TECHNICAL_FAILURE.
                call.status=exc.status if rejected else "FAILED"
                call.error_class=exc.error_class if rejected else "TECHNICAL_FAILURE"
                call.error_message=str(exc)[:4000]; call.completed_at=datetime.now(timezone.utc); db.commit()
    def reserve_manual_retry(self,db,session_id,commit=True,authorized_requeue=False):
        """Retry only the server-side operation that is currently on hold.

        No learner input, assessment response, or frozen package is replaced.
        """
        session=db.scalar(select(Session).where(Session.id==session_id).with_for_update())
        if not session or not session.current_attempt_id: raise ValueError("no active session")
        attempt=db.get(Attempt,session.current_attempt_id)
        if session.phase=="ASSESSMENT_GENERATING":
            item=db.scalar(select(AssessmentInstance).where(AssessmentInstance.attempt_id==attempt.id))
            active=db.scalar(select(LLMCall.id).where(LLMCall.assessment_instance_id==item.id,LLMCall.purpose=="ASSESSMENT_BUILD",LLMCall.status.in_(("STARTED","SENDING","RECEIVED"))))
            previous=db.scalar(select(LLMCall).where(LLMCall.assessment_instance_id==item.id,LLMCall.purpose=="ASSESSMENT_BUILD").order_by(LLMCall.started_at.desc()))
        else:
            active=db.scalar(select(LLMCall.id).where(
                LLMCall.session_id==session.id, LLMCall.attempt_id==attempt.id,
                or_(LLMCall.status.in_(("STARTED","SENDING")), and_(LLMCall.status=="RECEIVED", LLMCall.error_class.is_distinct_from("APPLICATION_FAILURE"))),
            ))
            # Most recently STARTED operation: the same key the participant view uses to decide what to show, so Retry always acts on the
            # operation the learner is looking at. (Ordering by completion time is wrong: a Judge reserved in the same transaction that
            # completes its Tutor has started_at = transaction start < the Tutor's completed_at, so a received-but-unapplied Judge
            # response would lose to its own Tutor and become unrecoverable.) Completion only breaks exact start ties, uncompleted first.
            previous=db.scalar(select(LLMCall).where(LLMCall.session_id==session.id,LLMCall.attempt_id==attempt.id).order_by(LLMCall.started_at.desc(),LLMCall.completed_at.desc().nulls_first()))
        if active: raise ValueError("an operation is already active")
        if previous and previous.status=="RECEIVED" and previous.error_class=="APPLICATION_FAILURE":
            return previous.id
        if previous and previous.error_class=="HISTORICAL_CONTRACT_INCOMPATIBLE":
            raise ValueError("historical candidate operation is audit-only and cannot be retried")
        if not previous or not (previous.status in ("FAILED","INVALID_OUTPUT") or previous.error_class=="REVIEW_HOLD" or (authorized_requeue and previous.status=="TECHNICAL_HOLD")):
            raise ValueError("no recoverable operation")
        if previous.retry_number >= 3 and not authorized_requeue:
            previous.status="TECHNICAL_HOLD"; previous.error_class="RETRY_EXHAUSTED"; previous.error_message="Recovery retry limit exhausted; learner outcome remains unscored."; previous.completed_at=datetime.now(timezone.utc)
            db.commit(); raise ValueError("retry limit exhausted")
        if previous.purpose=="CONVERSATION_JUDGE":
            audit=(previous.request_payload or {}).get("audit", {})
            # A stale Judge was superseded by a real learner turn.  Resume the
            # conversation by answering that turn; it is no longer valid to
            # reapply or re-run the old review against it.
            dialogue=db.scalars(select(Message).where(Message.attempt_id==attempt.id).order_by(Message.sequence_no)).all()
            reviewed_tutor_id=audit.get("reviewed_tutor_message_id")
            reviewed_index=next((index for index, message in enumerate(dialogue) if str(message.id)==reviewed_tutor_id), None)
            has_newer_learner=reviewed_index is not None and any(message.role=="LEARNER" for message in dialogue[reviewed_index+1:])
            if has_newer_learner:
                call=self.reserve_tutor(db,session_id,commit=False,auto_reviews_since_learner=0)
            else:
                call=self.reserve_conversation_judge(db,session_id,commit=False,
                    auto_reviews_since_learner=int(audit.get("auto_reviews_since_learner", 0)))
        elif session.phase=="INTERVENTION_ACTIVE":
            retry_audit=(previous.request_payload or {}).get("audit") or {}
            call=self.reserve_tutor(db,session_id,commit=False,
                retry_learner_reply=bool(previous.purpose=="TUTOR" and retry_audit.get("pilot_move_id")))
        elif session.phase=="ASSESSMENT_GENERATING":
            call=self.reserve_assessment(db,session_id,item.id,commit=False)
        elif session.phase=="ASSESSMENT_AWAITING_EVALUATION":
            response=db.scalar(select(AssessmentResponse).join(AssessmentInstance,AssessmentResponse.assessment_instance_id==AssessmentInstance.id).where(AssessmentInstance.attempt_id==attempt.id))
            if not response: raise ValueError("no submitted response to retry")
            call=self.reserve_f1_judge(db,session_id,response,commit=False)
        else: raise ValueError("no retryable operation")
        retry=db.get(LLMCall,call)
        retry.retry_group_id=previous.retry_group_id; retry.retry_number=previous.retry_number+1
        retry.request_payload={**retry.request_payload,"retry_of":str(previous.id),"retry_reason":previous.error_class,"authorized_requeue":authorized_requeue}
        if commit: db.commit()
        return call
    def reserve_development_paas(self,db,session_id,commit=True):
        """Development-only end of instruction; Paas still cannot be bypassed."""
        if not self.settings.enable_f1_v04_development: raise ValueError("development advance is disabled")
        session=db.scalar(select(Session).where(Session.id==session_id).with_for_update())
        attempt=db.get(Attempt,session.current_attempt_id) if session else None
        if not session or not attempt or session.phase!="INTERVENTION_ACTIVE": raise ValueError("development advance is unavailable")
        active=db.scalar(select(LLMCall.id).where(LLMCall.attempt_id==attempt.id,LLMCall.purpose=="TUTOR",LLMCall.status.in_(("STARTED","SENDING","RECEIVED"))))
        if active: raise ValueError("Tutor response is pending; development advance unavailable")
        details=dict(attempt.outcome_details or {})
        details["development_only_advance"]={"reason":"NATURAL_TUTOR_COMPLETION_UNAVAILABLE","at":datetime.now(timezone.utc).isoformat()}
        attempt.outcome_details=details
        self.runtime.complete_intervention(db,session.id,"DEVELOPMENT_ONLY_MANUAL_ADVANCE",commit=False)
        if commit: db.commit()
        return attempt.id

    def reserve_paas_assessment(self,db,session_id,rating:int,commit=True,tlx_data:dict|None=None):
        """Atomically persist Paas, select blueprint, and reserve build lease."""
        from solo_harness.runtime.paas import INSTRUMENT_ID, INSTRUMENT_VERSION, NASA_TLX_INSTRUMENT_ID, NASA_TLX_INSTRUMENT_VERSION, record_paas_response
        record_paas_response(db,session_id,rating,commit=False,tlx_data=tlx_data)
        session=db.get(Session,session_id)
        attempt=db.get(Attempt,session.current_attempt_id)
        inst_id = NASA_TLX_INSTRUMENT_ID if tlx_data else INSTRUMENT_ID
        inst_ver = NASA_TLX_INSTRUMENT_VERSION if tlx_data else INSTRUMENT_VERSION
        payload = {"instrument_id":inst_id,"instrument_version":inst_ver}
        if tlx_data:
            payload["tlx_responses"] = tlx_data
        self.runtime._event(db,session,"PAAS_RECORDED",payload,attempt.id)
        assessment=self.runtime.begin_assessment_after_paas(db,session_id,commit=False)
        call_id=self.reserve_assessment(db,session_id,assessment.id,commit=False)
        if commit: db.commit()
        return call_id
