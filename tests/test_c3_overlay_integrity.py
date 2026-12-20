"""C3 isolated-pilot overlay integrity: deterministic hash, pinning, drift detection and audit stamping.

All runtime tests use the in-memory SQLite harness and a scripted client: no provider, database server or service.
"""
import asyncio
import copy
import hashlib
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from solo_harness.runtime import controlled_c3_pilot_prompts as c3
from solo_harness.runtime import controlled_executor as executor

PILOT = "C3_ISOLATED_PROMPT_SEPARATION_V1"


class _Client:
    def __init__(self, payloads, on_judge=None):
        self.responses = iter(payloads)
        self.on_judge = on_judge          # runs while the Judge request is "in flight" (e.g. a redeploy changing the overlay)

    def prepare(self, request):
        from solo_harness.runtime.ai import PreparedLLMRequest
        return PreparedLLMRequest(request, {}, "{}", {})

    async def send(self, prepared):
        from solo_harness.runtime.ai import RawLLMResponse
        if prepared.request.logical_role != "TUTOR" and self.on_judge:
            self.on_judge()
        payload = next(self.responses)
        return RawLLMResponse(None, 200, json.dumps(payload), {}, payload, "stop", False, {}, 1)


def _world():
    from test_unified_c1_c4_sqlite_runtime import SCIENTIFIC, _db
    from solo_harness.runtime.engine import SessionRuntime
    from solo_harness.studies.activation import activate
    from solo_harness.studies.scientific_v051 import load_scientific_v051
    from solo_harness.studies.v051_native_compiler import compile_v051
    db = _db()
    compiled = compile_v051(load_scientific_v051(SCIENTIFIC))
    version = activate(db, compiled, make_active=True, allow_unified_candidate=True)
    return db, version, SessionRuntime(SimpleNamespace(load=lambda *_: compiled))


def _session(db, version, runtime, *, pilot=True, section="C3", pedagogy="P1", **flags):
    return runtime.create_v051_internal_test_session(
        db, version.id, unified_controlled_study=True, starting_transition_id=section,
        initial_pedagogy_id=pedagogy, **({"c3_isolated_pilot": True} if pilot else {}), **flags)


def _progress(db, session, subsection="C3.1"):
    from solo_harness.db.models import SubsectionProgress
    return db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id,
                                                       SubsectionProgress.subsection_id == subsection))


_ORIGINAL_RAW = c3._raw_overlay          # captured before any monkeypatch
_ORIGINAL_HASH = c3.overlay_hash()


def _drifted_raw():
    data = copy.deepcopy(_ORIGINAL_RAW())
    data["moves"][0]["drift_probe"] = True          # any content change must change the hash
    return data


# ---------------------------------------------------------------------------------------------- hash
def test_overlay_hash_is_deterministic_and_matches_the_exact_file_content():
    path = c3.Path(c3.__file__).parent.parent / "studies" / "controlled_c3_isolated_pilot_overlay_v1.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    expected = hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    assert c3.overlay_hash() == c3.overlay_hash() == expected and len(expected) == 64


def test_overlay_hash_ignores_key_order_but_not_content(monkeypatch):
    original = c3.overlay_hash()
    reordered = {key: _ORIGINAL_RAW()[key] for key in reversed(list(_ORIGINAL_RAW()))}
    monkeypatch.setattr(c3, "_raw_overlay", lambda: reordered)
    assert c3.overlay_hash() == original
    monkeypatch.setattr(c3, "_raw_overlay", _drifted_raw)
    assert c3.overlay_hash() != original


def test_existing_overlay_validation_still_loads_all_thirty_moves():
    assert len(c3._overlay()) == 30


# ----------------------------------------------------------------------------------- pin and drift
def test_pilot_session_pins_overlay_identity_and_hash_in_initial_state():
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        for subsection in ("C3.1", "C3.2"):
            record = _progress(db, session, subsection).instructional_state["controlled_executor"]
            assert record["execution_overlay_id"] == c3.OVERLAY_ID
            assert record["execution_overlay_sha256"] == c3.overlay_hash()
            assert record["contract_sha256"] == executor.contract_hash(_progress(db, session, subsection))  # contract pin unchanged
        assert executor.isolated_c3(_progress(db, session)) == c3.overlay_hash()
    finally:
        _close_db(db)


def test_drifted_overlay_fails_closed_for_a_pinned_session(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        progress = _progress(db, _session(db, version, runtime))
        monkeypatch.setattr(c3, "_raw_overlay", _drifted_raw)
        with pytest.raises(ValueError, match="persisted isolated C3 overlay differs"):
            executor.isolated_c3(progress)
        with pytest.raises(ValueError, match="persisted isolated C3 overlay differs"):
            executor.c3_expected_overlay_hash(progress)
    finally:
        _close_db(db)


def test_changed_overlay_identity_fails_closed(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        progress = _progress(db, _session(db, version, runtime))
        monkeypatch.setattr(c3, "OVERLAY_ID", "C3_ISOLATED_PILOT_OVERLAY_V2")
        with pytest.raises(ValueError, match="overlay differs"):
            executor.isolated_c3(progress)
    finally:
        _close_db(db)


def test_non_isolated_and_non_c3_sessions_carry_no_pin_and_never_fail(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        legacy = _session(db, version, runtime, pilot=False)
        legacy_progress = _progress(db, legacy)
        record = legacy_progress.instructional_state["controlled_executor"]
        assert "execution_overlay_sha256" not in record and "execution_overlay_id" not in record
        c2 = _progress(db, _session(db, version, runtime, pilot=False, section="C2", c2_isolated_pilot=True), "C2.1")
        monkeypatch.setattr(c3, "_raw_overlay", _drifted_raw)          # drift is irrelevant to them
        assert executor.isolated_c3(legacy_progress) is None
        assert executor.isolated_c3(c2) is None
    finally:
        _close_db(db)


# ----------------------------------------------------------------- runtime: audit, trace, consistency
def _run_tutor(ai, db, session, text=None):
    call = ai.reserve_tutor(db, session.id, learner_text=text)
    asyncio.run(ai.execute(db, call))
    return call


def _ai(runtime, payloads, on_judge=None):
    from test_unified_c1_c4_sqlite_runtime import _settings
    from solo_harness.runtime.ai import AIExecutionRuntime
    return AIExecutionRuntime(runtime, _Client(payloads, on_judge), _settings())


def test_tutor_and_judge_audits_and_trace_carry_the_pinned_overlay_and_pilot_version():
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall, Message
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        ai = _ai(runtime, [{"learner_message": "Two bits changed, so rows and columns react.", "ready_for_judge": False},
                           {"decision": "ADVANCE", "guidance": "Complete."}])
        _run_tutor(ai, db, session)
        tutor = db.scalar(select(LLMCall).where(LLMCall.purpose == "TUTOR"))
        judge = db.scalar(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE"))
        assert judge is not None, "C3 normal moves are Judge-reviewed"
        for call in (tutor, judge):
            audit = call.request_payload["audit"]
            assert audit["c3_isolated_pilot_version"] == PILOT
            assert audit["c3_execution_overlay_sha256"] == c3.overlay_hash()
            assert audit["pilot_contract_sha256"]          # existing contract stamp unchanged
        message = db.scalar(select(Message).where(Message.role == "TUTOR"))
        assert message.instructional_trace["c3_isolated_pilot_version"] == PILOT
        assert message.instructional_trace["c3_execution_overlay_sha256"] == c3.overlay_hash()
        assert judge.status == "SUCCEEDED"                          # an unchanged overlay lets the chained Judge complete
        # research export serialises whole rows, so the new identity fields are exported without a schema change
        from solo_harness.research_export import _row
        assert _row(message)["instructional_trace"]["c3_execution_overlay_sha256"] == c3.overlay_hash()
        assert _row(tutor)["request_payload"]["audit"]["c3_execution_overlay_sha256"] == c3.overlay_hash()
        assert _row(_progress(db, session))["instructional_state"]["controlled_executor"]["execution_overlay_sha256"] == c3.overlay_hash()
    finally:
        _close_db(db)


def test_overlay_drift_after_the_tutor_call_blocks_the_judge(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        drift = lambda: monkeypatch.setattr(c3, "_raw_overlay", _drifted_raw)
        ai = _ai(runtime, [{"learner_message": "Two bits changed, so rows and columns react.", "ready_for_judge": False},
                           {"decision": "ADVANCE", "guidance": "Complete."}], on_judge=drift)
        _run_tutor(ai, db, session)                       # the Judge is chained; the overlay changes while it is in flight
        judge = db.scalar(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE"))
        assert judge.status == "INVALID_OUTPUT" and "C3 overlay differs" in judge.error_message
        assert _progress(db, session).instructional_state["controlled_executor"]["status"] != "APPROVED_AWAITING_NEXT"
    finally:
        _close_db(db)


def test_overlay_drift_blocks_a_new_tutor_reservation(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        ai = _ai(runtime, [])
        monkeypatch.setattr(c3, "_raw_overlay", _drifted_raw)
        with pytest.raises(ValueError, match="persisted isolated C3 overlay differs"):
            ai.reserve_tutor(db, session.id, learner_text=None)
    finally:
        _close_db(db)


def test_overlay_drift_between_tutor_reservation_and_response_is_stale(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall, Message
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        ai = _ai(runtime, [{"learner_message": "Two bits changed, so rows and columns react.", "ready_for_judge": False}])
        call = ai.reserve_tutor(db, session.id, learner_text=None)
        monkeypatch.setattr(c3, "_raw_overlay", _drifted_raw)
        asyncio.run(ai.execute(db, call))
        assert db.scalar(select(Message).where(Message.role == "TUTOR")) is None       # nothing learner-visible persisted
        assert db.get(LLMCall, call).status != "SUCCEEDED"
    finally:
        _close_db(db)


def test_pilot_sessions_created_before_pinning_keep_working_and_still_detect_cross_call_drift(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        progress = _progress(db, session)
        for subsection in ("C3.1", "C3.2"):
            row = _progress(db, session, subsection)
            record = {k: v for k, v in row.instructional_state["controlled_executor"].items()
                      if k not in ("execution_overlay_id", "execution_overlay_sha256")}
            row.instructional_state = {**row.instructional_state, "controlled_executor": record}
        db.commit()
        assert executor.isolated_c3(progress) is None
        drift = lambda: monkeypatch.setattr(c3, "_raw_overlay", _drifted_raw)
        ai = _ai(runtime, [{"learner_message": "Two bits changed, so rows and columns react.", "ready_for_judge": False},
                           {"decision": "ADVANCE", "guidance": "Complete."}], on_judge=drift)
        _run_tutor(ai, db, session)                       # no pin: the Tutor call works and stamps the loaded hash
        tutor = db.scalar(select(LLMCall).where(LLMCall.purpose == "TUTOR"))
        assert tutor.request_payload["audit"]["c3_execution_overlay_sha256"] == _ORIGINAL_HASH
        judge = db.scalar(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE"))
        # unpinned: the loaded overlay then changed before the Judge result was applied, so the Tutor-vs-Judge check refuses it
        assert judge.status == "INVALID_OUTPUT" and "stale C3 execution overlay" in judge.error_message
    finally:
        _close_db(db)


# ------------------------------------------------------------------------------------ legacy C3
def test_legacy_c3_execution_without_the_pilot_is_unchanged(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall, Message
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime, pilot=False)
        ai = _ai(runtime, [{"learner_message": "Two bits changed, so rows and columns react.", "ready_for_judge": False}])
        monkeypatch.setattr(c3, "_raw_overlay", _drifted_raw)          # an overlay change cannot affect legacy C3
        _run_tutor(ai, db, session)
        tutor = db.scalar(select(LLMCall).where(LLMCall.purpose == "TUTOR"))
        assert tutor.status == "SUCCEEDED"
        audit = tutor.request_payload["audit"]
        assert "c3_isolated_pilot_version" not in audit and "c3_execution_overlay_sha256" not in audit
        trace = db.scalar(select(Message).where(Message.role == "TUTOR")).instructional_trace
        assert "c3_isolated_pilot_version" not in trace and "c3_execution_overlay_sha256" not in trace
    finally:
        _close_db(db)


def test_a_session_whose_c3_contract_changed_fails_safely_and_clearly():
    """Existing contract pinning is unchanged: a persisted C3 ledger that no longer matches the source cannot continue."""
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        for pilot in (False, True):
            session = _session(db, version, runtime, pilot=pilot)
            progress = _progress(db, session)
            compiled = runtime._compiled(db, session)
            assert executor.active_move(compiled, progress)[1] == 0                 # healthy session resolves
            record = dict(progress.instructional_state["controlled_executor"])
            record["contract_sha256"] = "0" * 64                                  # as if the contract file had changed
            progress.instructional_state = {**progress.instructional_state, "controlled_executor": record}
            with pytest.raises(ValueError, match="persisted controlled contract differs from current section contract"):
                executor.active_move(compiled, progress)
    finally:
        _close_db(db)


# --------------------------------------------------------------- visual projection with the new trace
def _msg(seq, move, visual, **trace):
    return SimpleNamespace(role="TUTOR", sequence_no=seq, instructional_trace={
        "pilot_move_id": move, "pilot_visual": {"component": "parity_grid", "stage": visual}, **trace})


def test_projection_is_identical_with_and_without_the_new_c3_trace_fields():
    from solo_harness.web import project_move_visuals
    guided_old = [_msg(1, "M", "prompt", c3_guided_stage="QUESTION"), _msg(3, "M", "complete", c3_guided_stage="FINAL")]
    stamp = {"c3_isolated_pilot_version": PILOT, "c3_execution_overlay_sha256": "0" * 64}
    guided_new = [_msg(1, "M", "prompt", c3_guided_stage="QUESTION", **stamp),
                  _msg(3, "M", "complete", c3_guided_stage="FINAL", **stamp)]
    assert sorted(project_move_visuals(guided_old)) == sorted(project_move_visuals(guided_new)) == [1, 3]
    single_old, single_new = [_msg(1, "N", "complete")], [_msg(1, "N", "complete", **stamp)]
    assert project_move_visuals(single_old).keys() == project_move_visuals(single_new).keys() == {1}


# ----------------------------------------------------------------------- C2 / C4 unchanged
@pytest.mark.parametrize("section,flag,module,hash_name", [
    ("C2", "c2_isolated_pilot", "solo_harness.runtime.controlled_c2_prompt_context", "isolated_c2"),
    ("C4", "c4_isolated_pilot", "solo_harness.runtime.controlled_c4_prompt_context", "isolated_c4"),
])
def test_c2_and_c4_overlay_pins_are_unchanged_and_still_fail_closed(monkeypatch, section, flag, module, hash_name):
    import importlib
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime, pilot=False, section=section, **{flag: True})
        progress = _progress(db, session, f"{section}.1")
        context = importlib.import_module(module)
        record = progress.instructional_state["controlled_executor"]
        assert record["execution_overlay_sha256"] == context.execution_overlay_hash()
        assert "execution_overlay_id" not in record                           # C3-only addition
        assert getattr(executor, hash_name)(progress) is True
        monkeypatch.setattr(context, "execution_overlay_hash", lambda: "0" * 64)
        with pytest.raises(ValueError, match="differs from current source"):
            getattr(executor, hash_name)(progress)
    finally:
        _close_db(db)
