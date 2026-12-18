"""Study allocation, real enrollment, fixed assessment, persistence and progression."""
import asyncio
import hashlib
import json
import os
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from starlette.middleware.sessions import SessionMiddleware

from solo_harness.db.base import Base
from solo_harness.db.models import AssessmentInstance, Attempt, Session, V04Evaluation
from solo_harness.research_export import build_session_export
from solo_harness.runtime.ai import AIExecutionRuntime
from solo_harness.runtime.assessment_persistence import submit_f1_response
from solo_harness.runtime.controlled_executor import active_move, state, implementation
from solo_harness.runtime.engine import SessionRuntime
from solo_harness.runtime.paas import NASA_TLX_DIMENSIONS
from solo_harness.studies import participant_slots as slots
from solo_harness.studies.activation import activate
from solo_harness.studies.scientific_v051 import load_scientific_v051
from solo_harness.studies.v051_native_compiler import compile_v051
from solo_harness.web import ParticipantApplication, participant_router
from test_unified_c1_c4_sqlite_runtime import SCIENTIFIC, _db, _close_db, _ScriptedLLM, _settings


def test_exact_allocation_and_all_216_lookups():
    raw = Path(slots.__file__).with_name("participant_slots.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "6ab402b994d2ecf50856a8818998f03dcd183278d3df46247a202239d12d305c"
    table = json.loads(raw)
    slots.validate_slots(table)
    for number, schedule in table.items():
        snapshot = {"participant_slot": int(number), "participant_schedule": schedule}
        for section, plan in schedule.items():
            for i, row in enumerate(plan, 1):
                assert slots.assignment(snapshot, section, i) == (row["pedagogy"], section + "-SET-" + row["assessment"])
    for invalid in (None, 0, 19, "1", True, 1.5):
        with pytest.raises(ValueError):
            slots.schedule_for(invalid)
    for invalid in (0, 4, True):
        with pytest.raises(ValueError):
            slots.assignment(snapshot, "C1", invalid)
    table["1"]["C1"][0]["assessment"], table["1"]["C1"][1]["assessment"] = "B", "A"
    with pytest.raises(ValueError):
        slots.validate_slots(table)
    with pytest.raises(ValueError):
        slots.assignment({"participant_slot": 1, "participant_schedule": table["1"]}, "C1", 1)


@pytest.fixture(scope="module")
def compiled():
    return compile_v051(load_scientific_v051(SCIENTIFIC))


@pytest.fixture
def database(compiled, tmp_path):
    adapter = _db()
    url = "sqlite:///" + str(tmp_path / "study.db")
    engine = create_engine(url, json_serializer=lambda obj: json.dumps(obj, default=str))
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        with factory() as db:
            version = activate(db, compiled, make_active=True, allow_unified_candidate=True)
            yield factory, version.id, url
    finally:
        engine.dispose()
        _close_db(adapter)


def participant_runtime(compiled):
    selector = Mock()
    selector.choose.side_effect = AssertionError("participant random selection")
    return SessionRuntime(SimpleNamespace(load=lambda *_: compiled), selector=selector)


def test_enrollment_and_production_access(database, compiled):
    factory, _, _ = database
    backend = ParticipantApplication.__new__(ParticipantApplication)
    backend.factory = factory
    backend.execution = SimpleNamespace(runtime=participant_runtime(compiled))
    backend.settings = SimpleNamespace(app_environment="production", enable_v051_internal_testing=True,
        participant_study_title="Study", require_active_capture=False, enable_f1_v04_development=False,
        app_build_id="test")
    app = FastAPI()
    app.add_middleware(SessionMiddleware, secret_key="test")
    app.include_router(participant_router(backend))
    client = TestClient(app)
    for path in ("/", "/join"):
        page = client.get(path)
        assert "Participant slot" in page.text and "welcome-step" not in page.text
        assert all(f'value="{n}"' in page.text for n in slots.SLOTS)
        assert "P1" not in page.text and "C1" not in page.text
    assert client.get("/internal/master").status_code == 404
    for path in ("/internal/master/launch", "/internal/v051/session"):
        assert client.post(path).status_code == 404
    form = dict(institutional_id="RESEARCH-1", acknowledged="yes", age="22",
                gender="other", educational_qualification="undergraduate")
    assert client.post("/join", data=form).status_code == 422
    for bad in ("0", "19", "01", "2.5", "x"):
        assert client.post("/slot", data={"slot": bad}).status_code == 422
    assert 'action="/slot/back"' in client.post("/slot", data={"slot": "3"}).text
    assert client.post("/join/consent", json={"acknowledged": "yes"}).json()["consented"]
    assert "Participant slot" in client.post("/slot/back").text
    assert client.post("/join", data=form).status_code == 422
    assert "welcome-step" in client.post("/slot", data={"slot": "12"}).text
    assert client.post("/join/consent", json={"acknowledged": "yes"}).json()["consented"]
    assert client.post("/join", data={**form, "slot": "2"}, follow_redirects=False).status_code == 303
    assert client.post("/slot/back").status_code == 409
    assert client.post("/slot", data={"slot": "2"}).status_code == 409
    assert client.get("/join", follow_redirects=False).headers["location"] == "/session"
    with factory() as db:
        session = db.scalar(select(Session).where(Session.institutional_id == "RESEARCH-1"))
        assert session.runtime_config_snapshot["participant_slot"] == 12
        assert session.runtime_config_snapshot["consent_acknowledged"]
        assert session.age == 22 and db.get(Attempt, session.current_attempt_id).pedagogy_id == "P1"


def run_path(db, compiled, version, url, slot, failures, teach=False):
    runtime = participant_runtime(compiled)
    session = runtime.create_session(db, version, runtime_config={"participant_slot": slot})
    schedule = slots.schedule_for(slot)
    assert session.runtime_config_snapshot["participant_schedule"] == schedule
    assert "internal_v051_testing" not in session.runtime_config_snapshot
    sid = session.id
    count = 0
    formal = session.formal_state_id
    for section, failed in zip(slots.SECTIONS, failures, strict=True):
        for n in range(1, min(failed + 1, 3) + 1):
            count += 1
            ai = AIExecutionRuntime(runtime, _ScriptedLLM(), _settings())
            attempt = db.get(Attempt, session.current_attempt_id)
            row = schedule[section][n-1]
            assert (attempt.transition_id, attempt.sequence_in_transition, attempt.pedagogy_id) == (section, n, row["pedagogy"])
            ledger = runtime.inspect_v051_subsections(db, sid)
            assert ledger[0].subsection_id == section + ".1" and ledger[0].status == "ACTIVE"
            assert all(p.status == "PENDING" for p in ledger[1:])
            for p in ledger:
                assert not p.move_evidence and state(p)["move_index"] == 0
                assert "verified_instructional_instance" not in p.instructional_state
                assert not any(k.endswith("_guided") for k in state(p))
                assert active_move(compiled, p)[0]["id"] == f"{p.subsection_id}-{attempt.pedagogy_id}-M01"
            if teach:
                for p in ledger:
                    for mid in p.required_move_ids:
                        asyncio.run(ai.execute(db, ai.reserve_tutor(db, sid)))
                        db.refresh(p)
                        if state(p)["status"] == "AWAITING_LEARNER":
                            asyncio.run(ai.execute(db, ai.reserve_tutor(db, sid, learner_text="I am unsure.")))
                            db.refresh(p)
                        assert state(p)["approved_move_id"] == mid
                        runtime.continue_controlled_c11_move(db, sid, state(p)["approval_version"])
            else:
                # Isolate progression from model execution for the full allocation matrix.
                for p in ledger:
                    p.status = "COMPLETED"
                db.flush()
                runtime.complete_intervention(db, sid)
            tlx = {dimension["id"]: 50 for dimension in NASA_TLX_DIMENSIONS}
            asyncio.run(ai.execute(db, ai.reserve_paas_assessment(db, sid, 5, tlx_data=tlx)))
            item = db.scalar(select(AssessmentInstance).where(AssessmentInstance.attempt_id == attempt.id))
            assert item.assessment_form_id == section + "-SET-" + row["assessment"]
            assert item.selection_method == "participant_slot" and item.status == "ACTIVE"
            passed = n > failed
            answers = {private["id"]: (private["correct_option_id"] if passed else
                       next(o["id"] for o in public["options"] if o["id"] != private["correct_option_id"]))
                       for public, private in zip(item.frozen_public_snapshot["mcqs"], item.frozen_private_snapshot["mcqs"])}
            response = submit_f1_response(db, runtime, sid, answers, "A checking rule.", uuid.uuid4())
            db.commit()
            asyncio.run(ai.execute(db, ai.reserve_f1_judge(db, sid, response)))
            db.refresh(session)
            assert db.scalar(select(V04Evaluation.passed).where(V04Evaluation.assessment_response_id == response.id)) is passed
            transition = compiled.knowledge_slices[section]["transition"]
            if passed and formal == transition["from_state_id"]:
                formal = transition["target_state_id"]
            assert session.formal_state_id == formal
        assert session.phase == "SECTION_COMPLETE"
        if section != "C4":
            runtime.advance_section(db, sid)
    runtime.finish_session(db, sid)
    assert session.status == ("UNRESOLVED" if 3 in failures else "COMPLETED")
    assert count == sum(min(f+1, 3) for f in failures)
    data = build_session_export(url, sid)["data"]
    assert data["session"]["runtime_config_snapshot"]["participant_schedule"] == schedule
    assert {a["id"] for a in data["attempts"]} == {p["attempt_id"] for p in data["paas_responses"]}
    assert {r["id"] for r in data["assessment_responses"]} == {e["assessment_response_id"] for e in data["assessment_evaluations"]}
    for key in ("attempts", "paas_responses", "assessment_instances", "assessment_responses", "assessment_evaluations"):
        assert len(data[key]) == count
    assert [e["payload"]["scientific_outcome"] for e in data["protocol_events"] if e["event_type"] == "SECTION_COMPLETED"] == [
        "UNRESOLVED" if f == 3 else "PASSED" for f in failures]


@pytest.mark.parametrize("slot", slots.SLOTS)
def test_all_slots(database, compiled, slot):
    factory, version, url = database
    cases = [(0,)*4, (1,)*4, (2,)*4, (3,)*4, (0, 2, 1, 0), (3, 0, 0, 0)]
    with factory() as db:
        run_path(db, compiled, version, url, slot, cases[(slot-1) % len(cases)])


def test_slot_12_all_moves(database, compiled):
    factory, version, url = database
    with factory() as db:
        run_path(db, compiled, version, url, 12, (0,)*4, teach=True)


@pytest.mark.skipif(not os.getenv("EKAGRA_STAGE3_DATABASE_URL"), reason="requires disposable PostgreSQL")
def test_postgres_correction_and_unresolved(compiled):
    from solo_harness.db.engine import make_session_factory
    url = os.environ["EKAGRA_STAGE3_DATABASE_URL"]
    with make_session_factory(url)() as db:
        version = activate(db, compiled)
        run_path(db, compiled, version.id, url, 12, (3, 0, 1, 0), teach=True)


@pytest.mark.parametrize("section", slots.SECTIONS)
@pytest.mark.parametrize("pedagogy", slots.PEDAGOGIES)
def test_same_teaching_in_both_modes(database, compiled, section, pedagogy):
    import re
    from solo_harness.db.models import LLMCall, Message
    from solo_harness.runtime.master_console import create_master_session

    factory, version, _ = database
    runtime = participant_runtime(compiled)
    slot = next(n for n in slots.SLOTS if slots.schedule_for(n)[section][0]["pedagogy"] == pedagogy)

    def first_move(db, session):
        ai = AIExecutionRuntime(runtime, _ScriptedLLM(), _settings())
        progress = runtime.inspect_v051_subsections(db, session.id)[0]
        assert progress.pedagogy_id == pedagogy
        before = progress.instructional_state
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id)))
        db.refresh(progress)
        if state(progress)["status"] == "AWAITING_LEARNER":
            asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id, learner_text="I am unsure.")))
            db.refresh(progress)
        assert state(progress)["status"] == "APPROVED_AWAITING_NEXT"
        calls = db.scalars(select(LLMCall).where(LLMCall.attempt_id == progress.attempt_id)
                           .order_by(LLMCall.started_at)).all()
        assert calls[0].purpose == "TUTOR" and calls[-1].purpose == "CONVERSATION_JUDGE"
        for call in calls:
            audit = call.request_payload["audit"]
            assert audit[section.lower() + "_isolated_pilot_version"] == implementation(section).PILOT_VERSION
            assert audit["pilot_contract_sha256"] == state(progress)["contract_sha256"]
            assert "participant_schedule" not in call.compiled_prompt_text
        prompts = [re.sub(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", "<uuid>", c.compiled_prompt_text)
                   for c in calls]
        visuals = [m.instructional_trace.get("pilot_visual") for m in db.scalars(select(Message).where(
            Message.attempt_id == progress.attempt_id, Message.role == "TUTOR").order_by(Message.sequence_no))]
        return before, prompts, visuals

    with factory() as db:
        participant = runtime.create_session(db, version, runtime_config={"participant_slot": slot})
        while participant.current_transition_id != section:
            # Exercise section entry without paying for unrelated prior turns.
            participant.phase = "SECTION_COMPLETE"
            runtime.advance_section(db, participant.id)
        dev = create_master_session(db, runtime, version, section=section, pedagogy=pedagogy, mode="teaching")
        assert "participant_slot" not in dev.runtime_config_snapshot
        assert first_move(db, participant) == first_move(db, dev)
