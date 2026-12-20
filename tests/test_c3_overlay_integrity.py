"""C3 overlay integrity on the consolidated single-path runtime: hash, pin, fail-closed drift and audit stamping.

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


def _session(db, version, runtime, *, section="C3", pedagogy="P1"):
    return runtime.create_v051_internal_test_session(
        db, version.id, starting_transition_id=section, initial_pedagogy_id=pedagogy)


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
def _rewrite_state(db, session, mutate, subsections=("C3.1", "C3.2")):
    for subsection in subsections:
        row = _progress(db, session, subsection)
        record = mutate(dict(row.instructional_state["controlled_executor"]))
        row.instructional_state = {**row.instructional_state, "controlled_executor": record}
    db.commit()


def _strip_pin(record):
    return {k: v for k, v in record.items() if k not in ("execution_overlay_id", "execution_overlay_sha256")}


def test_new_c3_sessions_pin_overlay_identity_and_hash_in_initial_state():
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        for subsection in ("C3.1", "C3.2"):
            progress = _progress(db, session, subsection)
            record = progress.instructional_state["controlled_executor"]
            assert record["execution_overlay_id"] == c3.OVERLAY_ID
            assert record["execution_overlay_sha256"] == c3.overlay_hash()
            assert record["contract_sha256"] == executor.contract_hash(progress)      # contract pin unchanged
            executor.check_c3_overlay_pin(progress)                                    # healthy pin passes
    finally:
        _close_db(db)


@pytest.mark.parametrize("tamper", [
    lambda r: {**r, "execution_overlay_sha256": "0" * 64},                 # wrong hash
    lambda r: {**r, "execution_overlay_id": "C3_ISOLATED_PILOT_OVERLAY_V2"},   # wrong identity
    lambda r: {k: v for k, v in r.items() if k != "execution_overlay_sha256"},  # id without hash
    lambda r: {k: v for k, v in r.items() if k != "execution_overlay_id"},      # hash without id
    lambda r: {**r, "execution_overlay_sha256": None},                      # present but invalid
], ids=["bad-hash", "bad-id", "id-only", "hash-only", "null-hash"])
def test_a_present_but_invalid_or_mismatched_pin_fails_closed_everywhere(tamper):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        _rewrite_state(db, session, tamper)
        progress = _progress(db, session)
        compiled = runtime._compiled(db, session)
        audit = {"c3_isolated_pilot_version": PILOT}
        with pytest.raises(ValueError, match="C3 overlay pin differs"):
            executor.check_c3_overlay_pin(progress)
        with pytest.raises(ValueError, match="C3 overlay pin differs"):
            executor.validate_audit(progress, audit)
        with pytest.raises(ValueError, match="C3 overlay pin differs"):
            executor.active_move(compiled, progress)
        with pytest.raises(ValueError, match="C3 overlay pin differs"):
            _ai(runtime, []).reserve_tutor(db, session.id, learner_text=None)
    finally:
        _close_db(db)


def test_drifted_loaded_overlay_fails_closed_for_a_pinned_session(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        progress = _progress(db, session)
        monkeypatch.setattr(c3, "_raw_overlay", _drifted_raw)
        with pytest.raises(ValueError, match="C3 overlay pin differs"):
            executor.check_c3_overlay_pin(progress)
        with pytest.raises(ValueError, match="C3 overlay pin differs"):
            _ai(runtime, []).reserve_tutor(db, session.id, learner_text=None)
    finally:
        _close_db(db)


def test_changed_overlay_identity_fails_closed(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        progress = _progress(db, _session(db, version, runtime))
        monkeypatch.setattr(c3, "OVERLAY_ID", "C3_ISOLATED_PILOT_OVERLAY_V2")
        with pytest.raises(ValueError, match="C3 overlay pin differs"):
            executor.check_c3_overlay_pin(progress)
    finally:
        _close_db(db)


def test_validate_audit_rejects_an_audit_stamp_that_disagrees_with_the_pin():
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        progress = _progress(db, _session(db, version, runtime))
        good = {"c3_isolated_pilot_version": PILOT, "c3_execution_overlay_sha256": c3.overlay_hash()}
        executor.validate_audit(progress, good)
        for bad in ({**good, "c3_execution_overlay_sha256": "0" * 64},
                    {"c3_isolated_pilot_version": PILOT}):                         # pin exists, audit lacks the stamp
            with pytest.raises(ValueError, match="stale execution overlay"):
                executor.validate_audit(progress, bad)
    finally:
        _close_db(db)


def test_historical_unpinned_c3_sessions_remain_accepted_without_a_stamp(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        _rewrite_state(db, session, _strip_pin)
        progress = _progress(db, session)
        monkeypatch.setattr(c3, "_raw_overlay", _drifted_raw)          # drift is undetectable and irrelevant without a pin
        executor.check_c3_overlay_pin(progress)
        executor.validate_audit(progress, {"c3_isolated_pilot_version": PILOT})
        ai = _ai(runtime, [{"learner_message": "Two bits changed, so rows and columns react.", "ready_for_judge": False},
                           {"decision": "ADVANCE", "guidance": "Complete."}])
        _run_tutor(ai, db, session)
        for call in db.scalars(select(LLMCall)).all():
            assert call.status == "SUCCEEDED"
            assert "c3_execution_overlay_sha256" not in call.request_payload["audit"]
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


_TUTOR_OK = {"learner_message": "Two bits changed, so rows and columns react.", "ready_for_judge": False}
_JUDGE_OK = {"decision": "ADVANCE", "guidance": "Complete."}


def test_tutor_and_judge_audits_and_trace_carry_the_pinned_overlay_and_pilot_version():
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall, Message
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        _run_tutor(_ai(runtime, [_TUTOR_OK, _JUDGE_OK]), db, session)
        tutor = db.scalar(select(LLMCall).where(LLMCall.purpose == "TUTOR"))
        judge = db.scalar(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE"))
        assert judge is not None and judge.status == "SUCCEEDED"
        for call in (tutor, judge):
            audit = call.request_payload["audit"]
            assert audit["c3_isolated_pilot_version"] == PILOT
            assert audit["c3_execution_overlay_sha256"] == c3.overlay_hash()
            assert audit["pilot_contract_sha256"]
        trace = db.scalar(select(Message).where(Message.role == "TUTOR")).instructional_trace
        assert trace["c3_isolated_pilot_version"] == PILOT
        assert trace["c3_execution_overlay_sha256"] == c3.overlay_hash()
    finally:
        _close_db(db)


def test_overlay_drift_after_the_tutor_call_blocks_the_judge(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        drift = lambda: monkeypatch.setattr(c3, "_raw_overlay", _drifted_raw)
        _run_tutor(_ai(runtime, [_TUTOR_OK, _JUDGE_OK], on_judge=drift), db, session)
        judge = db.scalar(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE"))
        assert judge.status == "INVALID_OUTPUT" and "C3 overlay pin differs" in judge.error_message
        assert _progress(db, session).instructional_state["controlled_executor"]["status"] != "APPROVED_AWAITING_NEXT"
    finally:
        _close_db(db)


def test_tutor_judge_overlay_inconsistency_blocks_the_judge():
    """The reviewed Tutor trace must carry the same overlay hash as the Judge audit."""
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall, Message
    db, version, runtime = _world()

    def corrupt_tutor_trace():
        message = db.scalar(select(Message).where(Message.role == "TUTOR"))
        message.instructional_trace = {**message.instructional_trace, "c3_execution_overlay_sha256": "f" * 64}
        db.flush()
    try:
        session = _session(db, version, runtime)
        _run_tutor(_ai(runtime, [_TUTOR_OK, _JUDGE_OK], on_judge=corrupt_tutor_trace), db, session)
        judge = db.scalar(select(LLMCall).where(LLMCall.purpose == "CONVERSATION_JUDGE"))
        assert judge.status == "INVALID_OUTPUT" and "overlay between Tutor and Judge" in judge.error_message
        assert _progress(db, session).instructional_state["controlled_executor"]["status"] != "APPROVED_AWAITING_NEXT"
    finally:
        _close_db(db)


def test_overlay_drift_between_tutor_reservation_and_response_is_stale(monkeypatch):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    from solo_harness.db.models import LLMCall, Message
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        ai = _ai(runtime, [_TUTOR_OK])
        call = ai.reserve_tutor(db, session.id, learner_text=None)
        monkeypatch.setattr(c3, "_raw_overlay", _drifted_raw)
        asyncio.run(ai.execute(db, call))
        assert db.scalar(select(Message).where(Message.role == "TUTOR")) is None
        assert db.get(LLMCall, call).status != "SUCCEEDED"
    finally:
        _close_db(db)


def test_a_session_whose_c3_contract_changed_fails_safely_and_clearly():
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        session = _session(db, version, runtime)
        progress = _progress(db, session)
        compiled = runtime._compiled(db, session)
        assert executor.active_move(compiled, progress)[1] == 0
        record = dict(progress.instructional_state["controlled_executor"])
        record["contract_sha256"] = "0" * 64
        progress.instructional_state = {**progress.instructional_state, "controlled_executor": record}
        with pytest.raises(ValueError, match="persisted controlled contract differs from current section contract"):
            executor.active_move(compiled, progress)
    finally:
        _close_db(db)


# ----------------------------------------------------------------------- C2 / C4 unchanged
@pytest.mark.parametrize("section,module", [
    ("C2", "solo_harness.runtime.controlled_c2_prompt_context"),
    ("C4", "solo_harness.runtime.controlled_c4_prompt_context"),
])
def test_c2_and_c4_overlay_pins_are_unchanged_and_still_fail_closed(monkeypatch, section, module):
    import importlib
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        progress = _progress(db, _session(db, version, runtime, section=section), f"{section}.1")
        context = importlib.import_module(module)
        record = progress.instructional_state["controlled_executor"]
        assert record["execution_overlay_sha256"] == context.execution_overlay_hash()
        assert "execution_overlay_id" not in record                           # C3-only addition
        executor.progress_contract(progress)
        monkeypatch.setattr(context, "execution_overlay_hash", lambda: "0" * 64)
        with pytest.raises(ValueError, match="differs from current source"):
            executor.progress_contract(progress)
    finally:
        _close_db(db)
