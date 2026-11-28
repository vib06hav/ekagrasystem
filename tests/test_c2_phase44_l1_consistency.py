"""Phase 4.4 (L-1): a C2 row is bound to its session's pinned contract AT CREATION, never to the global default, even before its first use."""
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

import c2_study_driver as driver
import test_unified_c1_c4_sqlite_runtime as harness
from solo_harness.db.models import Attempt, Session, SubsectionProgress
from solo_harness.runtime import controlled_executor as executor
from solo_harness.runtime import research_versions as rv
from solo_harness.runtime.ai import AIExecutionRuntime
from test_c2_phase43_sessions import CONFIGS, CONTRACT, build, c2_rows


def stored(db, session_id):
    db.expire_all()
    return [(r.attempt_id, r.subsection_id, r.instructional_state["controlled_executor"]["contract_id"],
             r.instructional_state["controlled_executor"]["contract_sha256"], r.instructional_state["controlled_executor"]["move_index"])
            for r in c2_rows(db, session_id)]


@pytest.mark.parametrize("config", list(CONFIGS))
def test_rows_created_after_pinning_start_on_the_pinned_contract_before_any_execution(config, tmp_path, monkeypatch):
    teaching, _ = CONFIGS[config]
    pinned_id = CONTRACT[teaching]
    pinned_hash = rv.TEACHING_VERSIONS[teaching]["contract_sha256"]
    db = driver.open_db()
    try:
        compiled, runtime, created, ai, llm = build(db, tmp_path, config, "P2", monkeypatch)        # global default = the OTHER version
        assert executor.ACTIVE_CONTRACT_ID["C2"] != pinned_id
        assert {(r[2], r[3]) for r in stored(db, created.id)} == {(pinned_id, pinned_hash)}          # attempt 1, pinned eagerly
        driver.play_section(db, runtime, ai, created.id, "C2", "P2")
        driver.finish_section(db, runtime, ai, created.id, "C2", fail=True)                          # opens attempt 2: the engine creates NEW rows
        rows = stored(db, created.id)
        attempts = {r[0] for r in rows}
        assert len(attempts) == 2 and len(rows) == 8                                                 # multiple rows, two attempts
        fresh = [r for r in rows if r[4] == 0 and r[0] == db.get(Session, created.id).current_attempt_id]
        assert len(fresh) == 4                                                                       # the second attempt's rows are still unused (move 0)
        assert {(r[2], r[3]) for r in fresh} == {(pinned_id, pinned_hash)}                           # ...and ALREADY on the pinned contract (the L-1 fix)
        assert {(r[2], r[3]) for r in rows} == {(pinned_id, pinned_hash)}
        # reload before the first execution of those rows, with fresh runtime objects, after the global default changed again
        monkeypatch.setitem(executor.ACTIVE_CONTRACT_ID, "C2", CONTRACT["V4" if teaching == "V3" else "V3"])
        resumed = harness.SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
        llm2 = driver.RecordingLLM()
        ai2 = AIExecutionRuntime(resumed, llm2, harness._settings())
        assert {(r[2], r[3]) for r in stored(db, created.id) if r[0] in attempts} == {(pinned_id, pinned_hash)}
        pedagogy2 = db.get(Attempt, db.get(Session, created.id).current_attempt_id).pedagogy_id
        driver.play_section(db, resumed, ai2, created.id, "C2", pedagogy2)
        assert {(r[2], r[3]) for r in stored(db, created.id)} == {(pinned_id, pinned_hash)}
        other_hash = rv.TEACHING_VERSIONS["V4" if teaching == "V3" else "V3"]["contract_sha256"]
        tutor = [p for role, p in llm2.prompts if role == "TUTOR" and "C2." in p.split("[ACTIVE_MOVE_CONTEXT]")[-1][:400]]
        judge = [p for role, p in llm2.prompts if role != "TUTOR" and "C2." in p]
        assert tutor and all(pinned_hash in p and other_hash not in p for p in tutor)
        assert all(other_hash not in p for p in judge)
        for row in c2_rows(db, created.id):                                                          # Tutor, Judge and visuals all read the move's contract_id
            move, _ = executor.active_move(compiled, row) if executor.state(row)["move_index"] < 5 else ({"contract_id": pinned_id}, 0)
            assert move["contract_id"] == pinned_id
    finally:
        harness._close_db(db)


def test_a_session_without_a_pin_behaves_as_before_rows_follow_the_active_contract(monkeypatch):
    db = driver.open_db()
    try:
        runtime, created, ai, llm = driver.new_session(db, "P2")
        assert rv.session_pin(created) is None
        ids = {r.instructional_state.get("controlled_executor", {}).get("contract_id") for r in db.scalars(
            select(SubsectionProgress).where(SubsectionProgress.session_id == created.id)).all()} - {None}
        assert ids <= {CONTRACT["V3"]}                                                                # created under the default; the hook did nothing
        assert executor.ACTIVE_CONTRACT_ID["C2"] == CONTRACT["V3"]
    finally:
        harness._close_db(db)


def test_a_legacy_row_without_a_ledger_is_untouched_and_a_damaged_pin_fails_loudly(tmp_path, monkeypatch):
    db = driver.open_db()
    try:
        compiled, runtime, created, ai, llm = build(db, tmp_path, "D", "P2", monkeypatch, flip_global=False)
        legacy = SubsectionProgress(session_id=created.id, attempt_id=created.current_attempt_id, subsection_id="C2.9", order_in_attempt=98, pedagogy_id="P2", status="PENDING",
                                    required_move_ids=[], required_content_ids=[], instructional_state={})
        db.add(legacy)
        db.flush()
        assert legacy.instructional_state == {}                                                       # no ledger -> nothing to rebind
        snapshot = dict(created.runtime_config_snapshot)
        snapshot["research_selection"] = {**snapshot["research_selection"], "pin_sha256": "0" * 64}
        created.runtime_config_snapshot = snapshot
        db.flush()
        bad = SubsectionProgress(session_id=created.id, attempt_id=created.current_attempt_id, subsection_id="C2.8", order_in_attempt=99, pedagogy_id="P2", status="PENDING",
                                 required_move_ids=[], required_content_ids=[],
                                 instructional_state={"controlled_executor": {"section": "C2", "contract_id": CONTRACT["V3"], "contract_sha256": "x", "move_index": 0, "status": "TEACHING"}})
        db.add(bad)
        with pytest.raises(rv.SelectionError) as info:
            db.flush()
        assert info.value.code == "PIN_TAMPERED"                                                      # never silently bound to the default
        db.rollback()
    finally:
        harness._close_db(db)


def test_only_c2_rows_are_affected(tmp_path, monkeypatch):
    db = driver.open_db()
    try:
        compiled, runtime, created, ai, llm = build(db, tmp_path, "D", "P2", monkeypatch, flip_global=False)
        rows = db.scalars(select(SubsectionProgress).where(SubsectionProgress.session_id == created.id)).all()
        assert all(not r.subsection_id.startswith("C1.") or "controlled_executor" not in (r.instructional_state or {}) for r in rows)
    finally:
        harness._close_db(db)
