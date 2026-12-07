"""Private/public boundary for frozen unified-study four-item packages."""
from __future__ import annotations
import json
import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from solo_harness.db.models import AssessmentInstance, AssessmentResponse, Attempt, Session

RESPONSE_SCHEMA = "v05.1"
RESPONSE_SCHEMA_V3 = "v05.3"
DEVELOPMENT_ONLY = "DEVELOPMENT_ONLY"

def is_f1_study(compiled): return bool(compiled.authored.get("v051"))
def is_f1_frozen(item): return bool(item and item.frozen_public_snapshot and item.frozen_private_snapshot)
def is_deliverable_f1(item, settings, candidate_only=False):
    enabled = ((getattr(settings, "enable_v051_internal_testing", False) or getattr(settings, "enable_v051_unified_study", False)) if candidate_only  # CHANGED
               else getattr(settings, "enable_v051_unified_study", False))
    return is_f1_frozen(item) and bool(enabled)
def public_projection(item):
    if not is_f1_frozen(item): raise ValueError("assessment is not frozen")
    return item.frozen_public_snapshot

def submit_f1_response(db, runtime, session_id, answers: dict[str,str], subjective_response: str | dict[str, str], client_action_id: uuid.UUID):
    session=db.scalar(select(Session).where(Session.id==session_id).with_for_update()); attempt=db.get(Attempt,session.current_attempt_id)
    item=db.scalar(select(AssessmentInstance).where(AssessmentInstance.attempt_id==attempt.id).with_for_update()); public=public_projection(item)
    if session.phase != "ASSESSMENT_ACTIVE" or item.status != "ACTIVE": raise ValueError("assessment is not active")
    questions={x["id"]:x for x in public["mcqs"]}
    expected_mcq_ids=[x["id"] for x in public["mcqs"]]
    if set(answers) != set(expected_mcq_ids) or set(questions) != set(answers): raise ValueError("all grouped MCQ answers required")
    if any(answers[q] not in {o["id"] for o in questions[q]["options"]} for q in answers): raise ValueError("answer is not an option for its question")
    if "subjectives" in public:
        expected_subj_ids = [s["id"] for s in public["subjectives"]]
        if not isinstance(subjective_response, dict) or set(subjective_response) != set(expected_subj_ids):
            raise ValueError("all written subjective responses required")
        cleaned_subj = {sid: (subjective_response[sid] or "").strip() for sid in expected_subj_ids}
        if any(not v for v in cleaned_subj.values()):
            raise ValueError("subjective response required")
        response_text = json.dumps(cleaned_subj, ensure_ascii=False)
        structured_payload = {"schema_version": RESPONSE_SCHEMA_V3, "mcq_answers": answers, "subjective_responses": cleaned_subj}
        schema_ver = RESPONSE_SCHEMA_V3
    else:
        if not isinstance(subjective_response, str) or not subjective_response.strip():
            raise ValueError("subjective response required")
        response_text = subjective_response.strip()
        structured_payload = {"schema_version": RESPONSE_SCHEMA, "mcq_answers": answers, "subjective_response": response_text}
        schema_ver = RESPONSE_SCHEMA
    if db.scalar(select(AssessmentResponse.id).where(AssessmentResponse.assessment_instance_id==item.id)): raise ValueError("assessment already submitted")
    response=AssessmentResponse(assessment_instance_id=item.id,response_text=response_text,response_format="plain",client_action_id=client_action_id,structured_response=structured_payload,response_schema_version=schema_ver)
    db.add(response); item.status="AWAITING_EVALUATION"; item.submitted_at=datetime.now(timezone.utc); attempt.status="AWAITING_EVALUATION"; session.phase="ASSESSMENT_AWAITING_EVALUATION"; runtime._event(db,session,"ASSESSMENT_SUBMITTED",{"assessment_id":str(item.id)},attempt.id); return response
