"""Versioned, learner-reported Paas-style mental-effort instrument.

This is an EkagraAI wording adaptation of the 9-category mental-effort rating,
not a claim that this sentence was verbatim in Paas (1992). Final participant
wording and placement require approval in the research protocol.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select

from solo_harness.db.models import Attempt, PaasResponse, Session


INSTRUMENT_ID = "EKAGRAAI_PAAS_MENTAL_EFFORT_9"
INSTRUMENT_VERSION = "1.0"
QUESTION = "How much mental effort did you invest in the teaching activity you just completed?"
ANCHORS = (
    "Very, very low mental effort",
    "Very low mental effort",
    "Low mental effort",
    "Rather low mental effort",
    "Neither low nor high mental effort",
    "Rather high mental effort",
    "High mental effort",
    "Very high mental effort",
    "Very, very high mental effort",
)

NASA_TLX_INSTRUMENT_ID = "EKAGRAAI_MODIFIED_NASA_TLX_6"
NASA_TLX_INSTRUMENT_VERSION = "1.0"
NASA_TLX_DIMENSIONS = (
    {
        "id": "mental_demand",
        "number": 1,
        "title": "Mental Demand",
        "prompt": "How mentally demanding was the task?",
        "low_anchor": "Very Low (0)",
        "high_anchor": "Very High (100)",
        "min": 0, "max": 100, "step": 5, "default": 50,
    },
    {
        "id": "physical_demand",
        "number": 2,
        "title": "Physical Demand",
        "prompt": "How physically demanding was the task?",
        "low_anchor": "Very Low (0)",
        "high_anchor": "Very High (100)",
        "min": 0, "max": 100, "step": 5, "default": 50,
    },
    {
        "id": "temporal_demand",
        "number": 3,
        "title": "Temporal Demand",
        "prompt": "How hurried or rushed was the pace of the task?",
        "low_anchor": "Very Low (0)",
        "high_anchor": "Very High (100)",
        "min": 0, "max": 100, "step": 5, "default": 50,
    },
    {
        "id": "performance",
        "number": 4,
        "title": "Performance",
        "prompt": "How successful were you in accomplishing what you were asked to do?",
        "low_anchor": "Failure / Very Low Success (0)",
        "high_anchor": "Perfect / Very High Success (100)",
        "min": 0, "max": 100, "step": 5, "default": 50,
        "note": "Performance is scored on a directional scale from Failure (0) to Perfect (100).",
    },
    {
        "id": "effort",
        "number": 5,
        "title": "Effort",
        "prompt": "How hard did you have to work to accomplish your level of performance?",
        "low_anchor": "Very Low (0)",
        "high_anchor": "Very High (100)",
        "min": 0, "max": 100, "step": 5, "default": 50,
    },
    {
        "id": "frustration",
        "number": 6,
        "title": "Frustration",
        "prompt": "How insecure, discouraged, irritated, stressed, and annoyed were you?",
        "low_anchor": "Very Low (0)",
        "high_anchor": "Very High (100)",
        "min": 0, "max": 100, "step": 5, "default": 50,
    },
)


def nasa_tlx_snapshot() -> dict:
    return {
        "instrument_id": NASA_TLX_INSTRUMENT_ID,
        "instrument_version": NASA_TLX_INSTRUMENT_VERSION,
        "title": "Task Workload Rating (Modified NASA-TLX)",
        "scale_rule": "0 to 100 in steps of 5 (21 tick marks), all dimensions running in the same direction from Low / Failure (0) to High / Perfect (100).",
        "dimensions": list(NASA_TLX_DIMENSIONS),
        "referent": "JUST_COMPLETED_TUTOR_INTERVENTION",
    }


def validate_tlx_data(tlx_data: dict) -> dict[str, int]:
    """Validate that all six NASA-TLX dimensions are ints on 0..100 in steps of 5."""
    if not isinstance(tlx_data, dict):
        raise ValueError("NASA-TLX data must be a mapping")
    cleaned: dict[str, int] = {}
    for dim in NASA_TLX_DIMENSIONS:
        dim_id = dim["id"]
        val = tlx_data.get(dim_id)
        if type(val) is not int or not 0 <= val <= 100 or val % 5 != 0:
            raise ValueError(f"NASA-TLX dimension '{dim_id}' must be an integer from 0 to 100 in steps of 5")
        cleaned[dim_id] = val
    return cleaned


def instrument_snapshot() -> dict:
    return {
        "instrument_id": INSTRUMENT_ID,
        "instrument_version": INSTRUMENT_VERSION,
        "question": QUESTION,
        "anchors": [{"value": i, "label": label} for i, label in enumerate(ANCHORS, 1)],
        "referent": "JUST_COMPLETED_TUTOR_INTERVENTION",
    }


def validate_rating(value: int) -> int:
    # bool is a subtype of int but is not a response category.
    if type(value) is not int or not 1 <= value <= 9:
        raise ValueError("Paas response must be one integer from 1 through 9")
    return value


def record_paas_response(db, session_id, rating: int, *, commit: bool = False, tlx_data: dict | None = None) -> PaasResponse:
    """Record exactly one rating for the current attempt under its session lock.

    Call with `begin_assessment_after_paas` and build reservation in the SAME
    outer database transaction. This function never triggers provider work.
    """
    rating = validate_rating(rating)
    cleaned_tlx = validate_tlx_data(tlx_data) if tlx_data is not None else None
    session = db.scalar(select(Session).where(Session.id == session_id).with_for_update())
    if session is None or session.phase != "PAAS_PENDING" or session.status != "ACTIVE":
        raise ValueError("Paas rating is not expected in the current session phase")
    attempt = db.get(Attempt, session.current_attempt_id)
    if attempt is None or attempt.session_id != session.id or attempt.completion_reason is None:
        raise ValueError("Paas requires a completed teaching attempt")
    already = db.scalar(select(PaasResponse.id).where(PaasResponse.attempt_id == attempt.id))
    if already is not None:
        raise ValueError("Paas rating has already been submitted for this attempt")
    if cleaned_tlx is not None:
        inst_id = NASA_TLX_INSTRUMENT_ID
        inst_ver = NASA_TLX_INSTRUMENT_VERSION
        question = "Task Workload Rating (Modified NASA-TLX, 6 dimensions, 0-100 step 5)"
        anchors = {
            "scale": "0-100-step-5",
            "responses": cleaned_tlx,
            "performance_scoring_note": "Performance is scored on a flipped Failure (0) -> Perfect (100) scale",
        }
    else:
        snapshot = instrument_snapshot()
        inst_id = INSTRUMENT_ID
        inst_ver = INSTRUMENT_VERSION
        question = snapshot["question"]
        anchors = snapshot["anchors"]
    response = PaasResponse(
        session_id=session.id,
        attempt_id=attempt.id,
        transition_id=attempt.transition_id,
        pedagogy_id=attempt.pedagogy_id,
        completion_reason=attempt.completion_reason,
        instrument_id=inst_id,
        instrument_version=inst_ver,
        rating=rating,
        question_snapshot=question,
        anchors_snapshot=anchors,
    )
    db.add(response)
    db.flush()
    if commit:
        db.commit()
    return response
