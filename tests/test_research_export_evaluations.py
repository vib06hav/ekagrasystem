"""P5-A / D1: the research export must include assessment evaluations (phase2_evaluations).

Real ORM runtime end to end (real Paas, assessment freeze, submission, grading and evaluation rows) on the SQLite harness, plus one
PostgreSQL-gated run through the exporter's real REPEATABLE READ path. No provider call, no migration."""
from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).parent))

import test_unified_c1_c4_sqlite_runtime as h  # noqa: E402  (the existing real-flow harness)
import solo_harness.research_export as export  # noqa: E402
from solo_harness.db.models import AssessmentInstance, AssessmentResponse, Attempt, V04Evaluation  # noqa: E402
from solo_harness.runtime.assessment_persistence import submit_f1_response  # noqa: E402
from solo_harness.runtime.controlled_executor import contract, state  # noqa: E402

# Every top-level key of the schema-1.5 export. Schema 1.6 must keep ALL of them (additive change only).
KEYS_1_5 = {"session", "study_version", "attempts", "learner_history_snapshots", "messages", "paas_responses", "assessment_instances",
            "assessment_responses", "llm_calls", "judgments", "rubric_evaluations", "participant_ui_events", "protocol_events",
            "derived_transition_scientific_outcomes", "idempotency_records", "research_artifacts", "subsection_progress",
            "conversation_judge_decisions"}


def _world(db):
    compiled = h.compile_v051(h.load_scientific_v051(h.SCIENTIFIC))
    version = h.activate(db, compiled, make_active=True, allow_unified_candidate=True)
    runtime = h.SessionRuntime(h.SimpleNamespace(load=lambda *_: compiled))
    return runtime, version


def _c1_session(db, runtime, version, stage, scripted_judge_points=None):
    """A real P1 session taken through C1 teaching to `stage`: created | assessment_submitted | evaluated."""
    created = runtime.create_v051_internal_test_session(db, version.id, unified_controlled_study=True, initial_pedagogy_id="P1")
    if stage == "created":
        return created.id
    ai = h.AIExecutionRuntime(runtime, h._ScriptedLLM(), h._settings())
    sid = created.id
    for subsection_id, block in contract("C1")["subsections"].items():
        moves = block["moves_by_pedagogy"]["P1"]
        for i, _ in enumerate(moves):
            asyncio.run(ai.execute(db, ai.reserve_tutor(db, sid)))
            active = db.scalar(select(h.SubsectionProgress).where(h.SubsectionProgress.session_id == sid,
                                                                  h.SubsectionProgress.subsection_id == subsection_id,
                                                                  h.SubsectionProgress.status == "ACTIVE"))
            runtime.continue_controlled_c11_move(db, sid, state(active)["approval_version"])
    build = ai.reserve_paas_assessment(db, sid, 5, commit=True)
    asyncio.run(ai.execute(db, build))
    assessment = db.scalar(select(AssessmentInstance).where(AssessmentInstance.session_id == sid))
    answers = {q["id"]: next(p["correct_option_id"] for p in assessment.frozen_private_snapshot["mcqs"] if p["id"] == q["id"])
               for q in assessment.frozen_public_snapshot["mcqs"]}
    response = submit_f1_response(db, runtime, sid, answers, "The complete receiver rule was applied correctly.", uuid.uuid4())
    db.commit()
    if stage == "assessment_submitted":
        return sid
    asyncio.run(ai.execute(db, ai.reserve_f1_judge(db, sid, response, commit=True)))
    return sid


def _export(monkeypatch, db, sid):
    engine = db.get_bind()
    monkeypatch.setattr(export, "make_engine", lambda url: engine)
    return export.build_session_export("sqlite://", sid)


def _evaluation_rows(db, sid):
    return db.execute(select(V04Evaluation, AssessmentResponse, AssessmentInstance)
                      .join(AssessmentResponse, AssessmentResponse.id == V04Evaluation.assessment_response_id)
                      .join(AssessmentInstance, AssessmentInstance.id == AssessmentResponse.assessment_instance_id)
                      .where(AssessmentInstance.session_id == sid)).all()


def test_export_without_any_assessment_has_an_empty_evaluation_list_and_schema_16(monkeypatch):
    db = h._db()
    try:
        runtime, version = _world(db)
        sid = _c1_session(db, runtime, version, "created")
        doc = _export(monkeypatch, db, sid)
        assert doc["export_schema_version"] == "1.6"
        assert doc["data"]["phase2_evaluations"] == []                           # key present, empty: not omitted
        assert KEYS_1_5 <= set(doc["data"]), sorted(KEYS_1_5 - set(doc["data"]))  # every existing key survives
        assert set(doc["data"]) == KEYS_1_5 | {"phase2_evaluations"}               # and nothing else was added
    finally:
        h._close_db(db)


def test_a_submitted_assessment_with_no_evaluation_yet_exports_the_response_but_no_evaluation(monkeypatch):
    db = h._db()
    try:
        runtime, version = _world(db)
        sid = _c1_session(db, runtime, version, "assessment_submitted")
        data = _export(monkeypatch, db, sid)["data"]
        assert len(data["assessment_responses"]) == 1 and data["phase2_evaluations"] == []
        assert _evaluation_rows(db, sid) == []                                    # the database agrees: there is genuinely none
    finally:
        h._close_db(db)


def test_one_evaluation_is_exported_with_its_scores_and_links_to_its_response_and_attempt(monkeypatch):
    db = h._db()
    try:
        runtime, version = _world(db)
        sid = _c1_session(db, runtime, version, "evaluated")
        data = _export(monkeypatch, db, sid)["data"]
        (evaluation,) = data["phase2_evaluations"]
        (stored, response, instance) = _evaluation_rows(db, sid)[0]
        assert evaluation["id"] == str(stored.id) and evaluation["status"] == "FINALIZED"
        assert (evaluation["mcq_score"], evaluation["subjective_score"], evaluation["passed"]) == (stored.mcq_score, stored.subjective_score, True)
        assert evaluation["mcq_score"] == 3                                      # all three MCQs were answered correctly
        assert evaluation["evaluation_version"] == stored.evaluation_version and evaluation["judge_findings"] == stored.judge_findings
        assert evaluation["mcq_results"] == stored.mcq_results and evaluation["created_at"] and evaluation["finalized_at"]
        # association: evaluation -> exported response -> exported assessment instance -> exported attempt
        exported_response = next(r for r in data["assessment_responses"] if r["id"] == evaluation["assessment_response_id"])
        exported_instance = next(i for i in data["assessment_instances"] if i["id"] == exported_response["assessment_instance_id"])
        exported_attempt = next(a for a in data["attempts"] if a["id"] == exported_instance["attempt_id"])
        assert exported_attempt["transition_id"] == "C1" and exported_attempt["status"] == "PASSED" and exported_instance["session_id"] == str(sid)
        json.dumps(evaluation, default=str)
    finally:
        h._close_db(db)


def test_sessions_never_leak_each_others_evaluations(monkeypatch):
    db = h._db()
    try:
        runtime, version = _world(db)
        evaluated = _c1_session(db, runtime, version, "evaluated")
        untouched = _c1_session(db, runtime, version, "created")
        other = _c1_session(db, runtime, version, "evaluated")
        assert len(_export(monkeypatch, db, evaluated)["data"]["phase2_evaluations"]) == 1
        assert _export(monkeypatch, db, untouched)["data"]["phase2_evaluations"] == []
        mine = _export(monkeypatch, db, other)["data"]["phase2_evaluations"]
        theirs = _export(monkeypatch, db, evaluated)["data"]["phase2_evaluations"]
        assert len(mine) == 1 and mine[0]["id"] != theirs[0]["id"]
    finally:
        h._close_db(db)


def test_multiple_evaluations_across_a_whole_study_are_all_exported_in_a_stable_order(monkeypatch):
    db = h._db()
    try:
        h._run_complete_study(db, "P1")                                            # C1..C4: four sections, four evaluations
        sid = db.scalars(select(Attempt.session_id)).first()
        data = _export(monkeypatch, db, sid)["data"]
        rows = data["phase2_evaluations"]
        assert len(rows) == 4 == len(_evaluation_rows(db, sid))
        attempts = {a["id"]: a["transition_id"] for a in data["attempts"]}
        instances = {i["id"]: attempts[i["attempt_id"]] for i in data["assessment_instances"]}
        responses = {r["id"]: instances[r["assessment_instance_id"]] for r in data["assessment_responses"]}
        assert sorted(responses[e["assessment_response_id"]] for e in rows) == ["C1", "C2", "C3", "C4"]    # one per section, correctly linked
        assert all(e["status"] == "FINALIZED" and e["passed"] is True and e["mcq_score"] == 3 for e in rows)
        assert sorted(e["subjective_score"] for e in rows) == sorted(s.subjective_score for s, _, _ in _evaluation_rows(db, sid))
        assert [e["created_at"] for e in rows] == sorted(e["created_at"] for e in rows)                     # deterministic ordering
        again = _export(monkeypatch, db, sid)["data"]["phase2_evaluations"]
        assert [e["id"] for e in again] == [e["id"] for e in rows]
    finally:
        h._close_db(db)


def test_existing_export_fields_are_unchanged_by_the_additive_key(monkeypatch):
    """Row-level compatibility: every pre-existing key still matches the database rows exactly (counts and ids)."""
    db = h._db()
    try:
        runtime, version = _world(db)
        sid = _c1_session(db, runtime, version, "evaluated")
        data = _export(monkeypatch, db, sid)["data"]
        assert [a["id"] for a in data["attempts"]] == [str(a.id) for a in db.scalars(select(Attempt).where(Attempt.session_id == sid).order_by(Attempt.assigned_at, Attempt.id))]
        assert len(data["assessment_instances"]) == 1 and data["assessment_instances"][0]["status"] == "CLOSED"
        assert len(data["paas_responses"]) == 1 and data["paas_responses"][0]["rating"] == 5
        assert data["session"]["id"] == str(sid) and "institutional_id" not in data["session"]                # privacy rule unchanged
    finally:
        h._close_db(db)


@pytest.mark.skipif(not os.environ.get("EKAGRA_STAGE3_DATABASE_URL"),
                    reason="set EKAGRA_STAGE3_DATABASE_URL (disposable, migrated PostgreSQL) for the PostgreSQL export run")
def test_postgresql_export_includes_all_four_evaluations_under_repeatable_read():
    from solo_harness.db.engine import make_session_factory
    url = os.environ["EKAGRA_STAGE3_DATABASE_URL"]
    with make_session_factory(url)() as db:
        h._run_complete_study(db, "P2")
        sid = db.scalars(select(Attempt.session_id).order_by(Attempt.assigned_at.desc())).first()
        stored = len(_evaluation_rows(db, sid))
    doc = export.build_session_export(url, sid)                                        # the exporter's own engine: REPEATABLE READ
    assert doc["export_schema_version"] == "1.6" and stored == 4
    assert len(doc["data"]["phase2_evaluations"]) == stored
    assert KEYS_1_5 <= set(doc["data"])
