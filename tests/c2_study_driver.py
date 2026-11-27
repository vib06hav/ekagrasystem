"""Test helper (not a test module): drives the REAL engine with a scripted LLM and records every prompt it is sent.

Used by the C2 versioning / answer-isolation / question-restoration tests.  No provider, no network; SQLite.
"""
from __future__ import annotations

import asyncio
import json
import uuid

from sqlalchemy import select

import test_unified_c1_c4_sqlite_runtime as harness
from solo_harness.db.models import AssessmentInstance, SubsectionProgress
from solo_harness.runtime.ai import AIExecutionRuntime, RawLLMResponse
from solo_harness.runtime.controlled_executor import contract, state
from solo_harness.runtime.assessment_persistence import submit_f1_response


class RecordingLLM(harness._ScriptedLLM):
    """The scripted LLM plus a log of every system prompt, and (optionally) a Tutor that echoes the authored question it was given."""

    def __init__(self, echo_questions: bool = False):
        super().__init__()
        self.prompts: list[tuple[str, str]] = []                 # (logical_role, system prompt)
        self.echo_questions = echo_questions

    async def send(self, prepared):
        request = prepared.request
        system = request.messages[0].content
        self.prompts.append((request.logical_role, system))
        raw = await super().send(prepared)
        if self.echo_questions and request.logical_role == "TUTOR" and "[ACTIVE_MOVE_CONTEXT]" in system:
            context = json.loads(system.split("[ACTIVE_MOVE_CONTEXT]")[1].split("[OUTPUT_SCHEMA]")[0])
            if context.get("first_guided_question_turn"):
                payload = {"learner_message": context["active_move"]["guided_question"], "ready_for_judge": False}
                return RawLLMResponse(None, 200, json.dumps(payload), {"choices": [{"message": {"parsed": payload}}]}, payload, "stop", False, {}, 1)
        return raw


def open_db():
    """The harness's in-memory SQLite test database, with a JSON serializer that accepts UUIDs.  The stock one cannot store the learner-history
    snapshot that the engine writes when it opens a SECOND attempt (a SQLite-test-only limitation); PostgreSQL has no such problem."""
    original = harness.create_engine
    harness.create_engine = lambda url, **kw: original(url, json_serializer=lambda obj: json.dumps(obj, default=str), **kw)
    try:
        return harness._db()
    finally:
        harness.create_engine = original


def context_of(system_prompt: str) -> dict:
    return json.loads(system_prompt.split("[ACTIVE_MOVE_CONTEXT]")[1].split("[OUTPUT_SCHEMA]")[0])


def new_session(db, pedagogy="P2", llm=None):
    compiled = harness.compile_v051(harness.load_scientific_v051(harness.SCIENTIFIC))
    version = harness.activate(db, compiled, make_active=True, allow_unified_candidate=True)
    runtime = harness.SessionRuntime(harness.SimpleNamespace(load=lambda *_: compiled))
    created = runtime.create_v051_internal_test_session(db, version.id, unified_controlled_study=True, initial_pedagogy_id=pedagogy)
    llm = llm or RecordingLLM()
    ai = AIExecutionRuntime(runtime, llm, harness._settings())
    return runtime, created, ai, llm


def _active(db, session_id, subsection_id):
    return db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == session_id, SubsectionProgress.subsection_id == subsection_id,
                                                      SubsectionProgress.status == "ACTIVE"))


def play_section(db, runtime, ai, session_id, section, pedagogy, *, stop_after_move=None, after_move=None, reply="I do not know"):
    """Teach every move of ``section`` (guided moves get ``reply``).  ``after_move(move_id)`` runs after each move is approved and before
    *Next*; ``stop_after_move`` ends the walk right after that move is approved.  Returns the move ids played."""
    played = []
    subsections = list(contract(section)["subsections"])
    for subsection_id in subsections:
        moves = contract(section)["subsections"][subsection_id]["moves_by_pedagogy"][pedagogy]
        for i, move in enumerate(moves):
            asyncio.run(ai.execute(db, ai.reserve_tutor(db, session_id)))
            active = _active(db, session_id, subsection_id)
            assert active is not None, (subsection_id, i)
            if move["learner_response_policy"] == "guided":
                assert state(active)["status"] == "AWAITING_LEARNER", move["id"]
                asyncio.run(ai.execute(db, ai.reserve_tutor(db, session_id, learner_text=reply)))
                db.refresh(active)
            assert state(active)["status"] == "APPROVED_AWAITING_NEXT", (move["id"], state(active)["status"])
            played.append(move["id"])
            if after_move:
                after_move(move["id"])
            if stop_after_move == move["id"]:
                return played
            runtime.continue_controlled_c11_move(db, session_id, state(active)["approval_version"])
        db.refresh(active)
    return played


def finish_section(db, runtime, ai, session_id, section, *, fail=False):
    """Paas, the frozen assessment, the Judge, and (on a pass) the explicit advance to the next section.  ``fail=True`` answers every MCQ
    wrongly so the attempt FAILS and the engine opens a second attempt (a new pedagogy)."""
    build = ai.reserve_paas_assessment(db, session_id, 5, commit=True)
    asyncio.run(ai.execute(db, build))
    attempt_id = db.get(harness.Session, session_id).current_attempt_id
    assessment = db.scalar(select(AssessmentInstance).where(AssessmentInstance.attempt_id == attempt_id))
    keys = {item["id"]: next(p["correct_option_id"] for p in assessment.frozen_private_snapshot["mcqs"] if p["id"] == item["id"])
            for item in assessment.frozen_public_snapshot["mcqs"]}
    answers = {qid: (next(o["id"] for o in next(i for i in assessment.frozen_public_snapshot["mcqs"] if i["id"] == qid)["options"] if o["id"] != key)
                     if fail else key) for qid, key in keys.items()}
    response = submit_f1_response(db, runtime, session_id, answers, "The complete receiver rule was applied correctly.", uuid.uuid4())
    db.commit()
    asyncio.run(ai.execute(db, ai.reserve_f1_judge(db, session_id, response, commit=True)))
    if section != "C4" and not fail:
        runtime.advance_section(db, session_id)


def play_to_c2(db, pedagogy="P2", llm=None):
    """A real session taken through all of C1, ending with C2 just started (no C2 move played)."""
    runtime, created, ai, llm = new_session(db, pedagogy, llm)
    play_section(db, runtime, ai, created.id, "C1", pedagogy)
    finish_section(db, runtime, ai, created.id, "C1")
    return runtime, created, ai, llm
