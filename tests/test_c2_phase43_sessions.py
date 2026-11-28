"""Phase 4.3: the four configurations (A-D) through the REAL engine with the deterministic scripted provider (no network, no real model).

Teaching contract and assessment bank are pinned independently at session creation; the global activation is deliberately set to the OPPOSITE
version while the session runs to prove the session never re-resolves the global default."""
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select

import c2_study_driver as driver
import test_unified_c1_c4_sqlite_runtime as harness
from solo_harness.db.models import AssessmentInstance, ProtocolEvent, Session, SubsectionProgress
from solo_harness.runtime import controlled_executor as executor
from solo_harness.runtime import fixed_assessment as fa
from solo_harness.runtime import research_versions as rv
from solo_harness.runtime.ai import AIExecutionRuntime
from solo_harness.runtime.master_console import create_master_session

CONFIGS = {"A": ("V3", fa.C2_BANK_V1), "B": ("V3", fa.C2_BANK_V2), "C": ("V4", fa.C2_BANK_V1), "D": ("V4", fa.C2_BANK_V2)}
CONTRACT = {"V3": "EKAGRAAI_CONTROLLED_C2_V3", "V4": "EKAGRAAI_CONTROLLED_C2_V4"}
OPERATOR = rv.operator_identity("test_harness", credential="not-a-secret", authentication="test")


def settings_for(tmp_path):
    return SimpleNamespace(enable_research_version_selection=True, app_environment="test", research_data_dir=tmp_path)


def build(db, tmp_path, config, pedagogy, monkeypatch, *, flip_global=True):
    teaching, bank = CONFIGS[config]
    compiled = harness.compile_v051(harness.load_scientific_v051(harness.SCIENTIFIC))
    version = harness.activate(db, compiled, make_active=True, allow_unified_candidate=True)
    runtime = harness.SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
    selection = rv.select_for_new_session(teaching=teaching, bank=bank, settings=settings_for(tmp_path), operator=OPERATOR, compiled=compiled)
    session = create_master_session(db, runtime, version.id, section="C2", pedagogy=pedagogy, mode="teaching", selection=selection,
                                    operator=OPERATOR, research_dir=tmp_path, environment="test")
    if flip_global:                                                   # the global default changes AFTER the session exists
        monkeypatch.setitem(executor.ACTIVE_CONTRACT_ID, "C2", CONTRACT["V4" if teaching == "V3" else "V3"])
    llm = driver.RecordingLLM()
    return compiled, runtime, session, AIExecutionRuntime(runtime, llm, harness._settings()), llm


def c2_rows(db, session_id):
    return db.scalars(select(SubsectionProgress).where(SubsectionProgress.session_id == session_id, SubsectionProgress.subsection_id.like("C2.%"))).all()


@pytest.mark.parametrize("config", list(CONFIGS))
def test_configuration_teaches_with_its_pinned_contract_whatever_the_global_default_is(config, tmp_path, monkeypatch):
    teaching, bank = CONFIGS[config]
    pinned_id, other_id = CONTRACT[teaching], CONTRACT["V4" if teaching == "V3" else "V3"]
    db = driver.open_db()
    try:
        compiled, runtime, created, ai, llm = build(db, tmp_path, config, "P2", monkeypatch)
        pin = rv.session_pin(created)
        assert pin["configuration_id"] == config and pin["teaching"]["version"] == teaching and pin["assessment"]["bank_version"] == bank
        assert executor.ACTIVE_CONTRACT_ID["C2"] == other_id                                            # the global now points at the OTHER version
        played = driver.play_section(db, runtime, ai, created.id, "C2", "P2")
        assert len(played) == 20
        pinned_hash = executor.contract_sha256(executor.contract("C2", pinned_id))
        other_hash = executor.contract_sha256(executor.contract("C2", other_id))
        assert pinned_hash == pin["teaching"]["contract_sha256"]
        rows = c2_rows(db, created.id)
        assert len(rows) == 4 and {executor.bound_contract_id(r) for r in rows} == {pinned_id}
        assert {state["contract_sha256"] for state in (executor.state(r) for r in rows)} == {pinned_hash}
        tutor = [p for role, p in llm.prompts if role == "TUTOR" and "C2." in p.split("[ACTIVE_MOVE_CONTEXT]")[-1][:400]]
        assert tutor and all(pinned_hash in p and other_hash not in p for p in tutor)
        judge = [p for role, p in llm.prompts if role != "TUTOR" and "C2." in p]
        assert all(other_hash not in p for p in judge)
        assert (teaching == "V4") == any('"hint_policy"' in p for p in tutor)                         # the hint ladder exists only under V4
        for row in rows:                                                                               # prompts and the visual model resolve the SAME version
            db.refresh(row)
            move, _ = executor.active_move(compiled, row)
            assert move["contract_id"] == pinned_id
        # trace of every Tutor message carries the pinned full hash
        from solo_harness.db.models import Attempt, Message
        attempt_ids = [a.id for a in db.scalars(select(Attempt).where(Attempt.session_id == created.id)).all()]
        traces = [m.instructional_trace for m in db.scalars(select(Message).where(Message.attempt_id.in_(attempt_ids))).all()
                  if m.instructional_trace and str(m.instructional_trace.get("pilot_move_id", "")).startswith("C2.")]
        assert traces and all(t.get("pilot_contract_sha256") == pinned_hash for t in traces)
        events = db.scalars(select(ProtocolEvent).where(ProtocolEvent.session_id == created.id, ProtocolEvent.event_type == "RESEARCH_VERSIONS_PINNED")).all()
        assert len(events) == 1 and events[0].payload["configuration_id"] == config and events[0].payload["contract_sha256"] == pinned_hash
    finally:
        harness._close_db(db)


@pytest.mark.parametrize("pedagogy", ["P1", "P3"])
@pytest.mark.parametrize("config", ["C", "D"])
def test_v4_p1_and_p3_have_no_ladder_and_p3_stays_non_interactive(config, pedagogy, tmp_path, monkeypatch):
    db = driver.open_db()
    try:
        compiled, runtime, created, ai, llm = build(db, tmp_path, config, pedagogy, monkeypatch)
        played = driver.play_section(db, runtime, ai, created.id, "C2", pedagogy)
        assert len(played) == 20
        tutor = [p for role, p in llm.prompts if role == "TUTOR" and "C2." in p.split("[ACTIVE_MOVE_CONTEXT]")[-1][:400]]
        assert tutor and not any('"hint_policy"' in p for p in tutor)
        if pedagogy == "P3":                                                                           # play_section would have asserted AWAITING_LEARNER otherwise
            moves = executor.contract("C2", CONTRACT["V4"])["subsections"]
            assert all(m["learner_response_policy"] == "compare" for c in moves.values() for m in c["moves_by_pedagogy"]["P3"])
    finally:
        harness._close_db(db)


@pytest.mark.parametrize("config", list(CONFIGS))
def test_assessment_freezes_the_pinned_bank_reload_and_second_attempt_keep_it(config, tmp_path, monkeypatch):
    teaching, bank = CONFIGS[config]
    db = driver.open_db()
    try:
        compiled, runtime, created, ai, llm = build(db, tmp_path, config, "P2", monkeypatch)
        driver.play_section(db, runtime, ai, created.id, "C2", "P2")
        driver.finish_section(db, runtime, ai, created.id, "C2", fail=True)                            # fails -> a second attempt opens
        db.expire_all()
        first = db.scalars(select(AssessmentInstance).where(AssessmentInstance.session_id == created.id).order_by(AssessmentInstance.frozen_at)).all()
        assert len(first) == 1
        meta = first[0].frozen_metadata_snapshot
        want_set = {fa.C2_BANK_V1: "C2-SET-", fa.C2_BANK_V2: "C2B2-SET-"}[bank]
        assert meta["assessment_bank_version"] == bank and meta["assessment_set_id"].startswith(want_set)
        assert meta["assessment_bank_sha256"] == rv.ASSESSMENT_BANKS[bank]["bank_sha256"] == meta["fixed_bank_source_hash"]
        assert meta["assessment_schema_version"] == rv.ASSESSMENT_BANKS[bank]["schema_version"] and meta["research_configuration_id"] == config
        assert meta["assessment_bank_selected_at"] and len(first[0].frozen_package_fingerprint) == 64
        mcq3 = first[0].frozen_public_snapshot["mcqs"][2]["options"]
        assert all(" / " in o["text"] for o in mcq3) == (bank == fa.C2_BANK_V2)                       # MCQ3 grid options exist only in the V2 bank
        snapshot = json.dumps([first[0].frozen_public_snapshot, first[0].frozen_private_snapshot, meta, first[0].frozen_package_fingerprint], sort_keys=True)
        # reload with fresh objects: the frozen snapshot is unchanged and the pin is unchanged
        db.expire_all()
        again = db.get(AssessmentInstance, first[0].id)
        assert json.dumps([again.frozen_public_snapshot, again.frozen_private_snapshot, again.frozen_metadata_snapshot, again.frozen_package_fingerprint],
                          sort_keys=True) == snapshot
        reloaded = db.get(Session, created.id)
        assert rv.session_pin(reloaded)["configuration_id"] == config and rv.pinned_contract_id(reloaded) == CONTRACT[teaching]
        # second attempt (new pedagogy): play it with a RESUMED runtime and verify both pinned versions again
        resumed_runtime = harness.SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
        resumed_ai = AIExecutionRuntime(resumed_runtime, driver.RecordingLLM(), harness._settings())
        attempt2 = db.get(Session, created.id)
        assert attempt2.current_attempt_number == 2
        from solo_harness.db.models import Attempt
        pedagogy2 = db.get(Attempt, attempt2.current_attempt_id).pedagogy_id
        driver.play_section(db, resumed_runtime, resumed_ai, created.id, "C2", pedagogy2)
        pinned_id = CONTRACT[teaching]
        assert {executor.bound_contract_id(r) for r in c2_rows(db, created.id)} == {pinned_id}         # the second attempt's rows too
        driver.finish_section(db, resumed_runtime, resumed_ai, created.id, "C2", fail=True)
        db.expire_all()
        everything = db.scalars(select(AssessmentInstance).where(AssessmentInstance.session_id == created.id)).all()
        assert len(everything) == 2
        assert {a.frozen_metadata_snapshot["assessment_bank_version"] for a in everything} == {bank}
        assert {a.frozen_metadata_snapshot["assessment_bank_sha256"] for a in everything} == {rv.ASSESSMENT_BANKS[bank]["bank_sha256"]}
    finally:
        harness._close_db(db)


def test_a_row_in_progress_under_another_version_is_an_error_not_a_silent_switch(tmp_path, monkeypatch):
    db = driver.open_db()
    try:
        compiled, runtime, created, ai, llm = build(db, tmp_path, "D", "P2", monkeypatch, flip_global=False)
        row = c2_rows(db, created.id)[0]
        state = dict(row.instructional_state)
        record = dict(state["controlled_executor"], contract_id=CONTRACT["V3"], contract_sha256="x", move_index=2)
        row.instructional_state = {**state, "controlled_executor": record}
        with pytest.raises(rv.SelectionError) as info:
            executor.pin_to_session_version(db, row)
        assert info.value.code == "SESSION_PIN_MISMATCH"
    finally:
        harness._close_db(db)


def test_a_session_cannot_switch_contract_or_bank_after_creation(tmp_path, monkeypatch):
    db = driver.open_db()
    try:
        compiled, runtime, created, ai, llm = build(db, tmp_path, "C", "P2", monkeypatch, flip_global=False)
        with pytest.raises(rv.SelectionError) as info:
            rv.pin_session(created, rv.resolve_selection("V3", fa.C2_BANK_V2, authorized=True, compiled=compiled), operator=OPERATOR, environment="x")
        assert info.value.code == "SESSION_ALREADY_PINNED"
        with pytest.raises(rv.SelectionError):
            rv.blueprint_with_pinned_bank(created, {"transition_id": "C2", "fixed_bank_set_id": "A", "assessment_bank_version": fa.C2_BANK_V2})
        assert rv.session_pin(created)["configuration_id"] == "C"
    finally:
        harness._close_db(db)


def test_direct_assessment_mode_pins_and_freezes_the_chosen_bank(tmp_path, monkeypatch):
    db = driver.open_db()
    try:
        compiled = harness.compile_v051(harness.load_scientific_v051(harness.SCIENTIFIC))
        version = harness.activate(db, compiled, make_active=True, allow_unified_candidate=True)
        runtime = harness.SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
        selection = rv.select_for_new_session(teaching="V3", bank=fa.C2_BANK_V2, settings=settings_for(tmp_path), operator=OPERATOR, compiled=compiled)
        session = create_master_session(db, runtime, version.id, section="C2", pedagogy="P1", mode="assessment", assessment_set="B", selection=selection,
                                        operator=OPERATOR, research_dir=tmp_path, environment="test")
        item = db.scalar(select(AssessmentInstance).where(AssessmentInstance.session_id == session.id))
        meta = item.frozen_metadata_snapshot
        assert meta["assessment_bank_version"] == fa.C2_BANK_V2 and meta["assessment_set_id"] == "C2B2-SET-B" and meta["research_configuration_id"] == "B"
        assert item.blueprint_snapshot["assessment_bank_version"] == fa.C2_BANK_V2
        assert rv.verify_audit_chain(tmp_path)[1] == 2                                                 # ACCEPTED + SESSION_PINNED
        c3 = create_master_session(db, runtime, version.id, section="C3", pedagogy="P1", mode="assessment", assessment_set="A", selection=selection,
                                   operator=OPERATOR, research_dir=tmp_path, environment="test")
        c3_meta = db.scalar(select(AssessmentInstance).where(AssessmentInstance.session_id == c3.id)).frozen_metadata_snapshot
        assert "assessment_bank_version" not in c3_meta                                                 # the selector only affects C2
    finally:
        harness._close_db(db)
