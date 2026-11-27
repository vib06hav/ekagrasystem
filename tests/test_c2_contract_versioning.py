"""C2 contract versioning: V2 is preserved, V3 is the active version for new sessions, and a session keeps the version it is bound to.

Covers: byte-identical V2; the exact V2->V3 difference; active-version selection; new vs existing session binding; refresh stability;
tamper detection; and REAL engine sessions (scripted LLM) that cross a version switch, including a second attempt.  No provider.
"""
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select

import c2_study_driver as driver
import test_unified_c1_c4_sqlite_runtime as harness
from solo_harness.db.models import Message, SubsectionProgress
from solo_harness.runtime import controlled_c2_visuals as visuals
from solo_harness.runtime import controlled_executor as executor
from solo_harness.runtime.controlled_executor import (ACTIVE_CONTRACT_ID, CONTRACT_FILES, LEGACY_CONTRACT_ID, active_move, bound_contract_id, contract,
                                                      contract_hash, contract_sha256, initial_state, moves, state, visual_descriptor)
from solo_harness.runtime.controlled_unified_prompts import tutor_prompt

ROOT = Path(__file__).resolve().parents[1]
STUDIES = ROOT / "src/solo_harness/studies"
V2, V3 = "EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3"
V2_FILE_SHA256 = "c174aee42768504036fe3e027754c32d82ace14e03b6032a284eae02293068dd"       # the original file, byte for byte
V2_CONTRACT_SHA256 = "11f96f6c7f717898c44df5a6812b1caaae758770b0a2f6d64a4cbe8bc15df45a"      # what every persisted V2 session recorded
V3_CONTRACT_SHA256 = "e81e7e6a7300e5c9f789ab2b23d875025c0f68544b0de4deeb1ef165a4648092"


def _builder():
    spec = importlib.util.spec_from_file_location("build_c2_contract_v3", ROOT / "tools/research/build_c2_contract_v3.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _progress(contract_id, subsection="C2.3", pedagogy="P2", index=2):
    data = contract("C2", contract_id)
    return SimpleNamespace(subsection_id=subsection, pedagogy_id=pedagogy, status="ACTIVE",
                           required_move_ids=[m["id"] for m in data["subsections"][subsection]["moves_by_pedagogy"][pedagogy]],
                           instructional_state={"controlled_executor": {"section": "C2", "contract_id": contract_id, "contract_sha256": contract_sha256(data),
                                                                         "move_index": index, "status": "TEACHING", "approval_version": 0}})


# ----------------------------------------------------------------------------------------------------- A. the contracts
def test_v2_is_preserved_byte_for_byte_and_keeps_its_identity():
    assert hashlib.sha256((STUDIES / "controlled_c2_contracts.json").read_bytes()).hexdigest() == V2_FILE_SHA256
    v2 = contract("C2", V2)
    assert v2["contract_id"] == V2 and contract_sha256(v2) == V2_CONTRACT_SHA256
    assert CONTRACT_FILES["C2"][V2] == "controlled_c2_contracts.json"                       # the original file name is untouched


def test_v3_has_a_distinct_id_a_recorded_hash_and_is_exactly_the_builders_output():
    v3 = contract("C2", V3)
    assert v3["contract_id"] == V3 != V2 and v3["supersedes"] == V2
    assert contract_sha256(v3) == V3_CONTRACT_SHA256
    assert _builder().build(json.loads((STUDIES / "controlled_c2_contracts.json").read_text())) == json.loads((STUDIES / "controlled_c2_contracts_v3.json").read_text())
    assert v3["prompt_policy"] == {"restore_full_authored_question": True, "question_stage_answer_isolation": True}
    assert "prompt_policy" not in contract("C2", V2)                                          # V2 sessions never gain the new behaviours


def _differences(a, b, path=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            out += [f"{path}{k} (added)"] if k not in a else [f"{path}{k} (removed)"] if k not in b else _differences(a[k], b[k], f"{path}{k}.")
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            out += _differences(x, y, f"{path}[{i}].")
    elif a != b:
        out.append(path[:-1])
    return out


def test_v3_differs_from_v2_only_in_the_approved_places():
    diff = _differences(contract("C2", V2), contract("C2", V3))
    allowed_text = {f"subsections.C2.3.moves_by_pedagogy.{ped}.[{i}].{field}" for ped, i, field in
                    [("P1", 0, "exact_delivery"), ("P1", 1, "exact_delivery"), ("P1", 2, "exact_delivery"), ("P1", 3, "exact_delivery"),
                     ("P2", 1, "exact_delivery"), ("P2", 2, "exact_delivery"), ("P2", 2, "completion_evidence"), ("P2", 3, "exact_delivery"),
                     ("P2", 3, "completion_evidence"), ("P3", 0, "exact_delivery"), ("P3", 1, "exact_delivery"), ("P3", 2, "exact_delivery"),
                     ("P3", 3, "exact_delivery")]}
    allowed_fixed = {"fixed_cases.C2.3.localized_position", "fixed_cases.C2.3.receiver_corruption.changed_position",
                     "fixed_cases.C2.3.receiver_corruption.received_grid.[0]", "fixed_cases.C2.3.receiver_corruption.received_grid.[1]",
                     "fixed_cases.C2.3.receiver_corruption.failed_groups.[0]", "fixed_cases.C2.3.receiver_corruption.failed_groups.[1]"}
    allowed_meta = {"contract_id", "supersedes (added)", "prompt_policy (added)", "v3_changes (added)"}
    assert set(diff) == allowed_text | allowed_fixed | allowed_meta, set(diff) ^ (allowed_text | allowed_fixed | allowed_meta)
    assert len(allowed_text) == 13                                                           # 13 authored text fields across 11 moves


def test_ids_counts_policies_references_hints_and_c2_1_c2_2_c2_4_are_identical_in_both_versions():
    v2, v3 = contract("C2", V2), contract("C2", V3)
    for sid in v2["subsections"]:
        for ped in ("P1", "P2", "P3"):
            for a, b in zip(v2["subsections"][sid]["moves_by_pedagogy"][ped], v3["subsections"][sid]["moves_by_pedagogy"][ped]):
                assert (a["id"], a["required_content_refs"], a["learner_response_policy"], a.get("visual")) == (b["id"], b["required_content_refs"], b["learner_response_policy"], b.get("visual"))
                if sid != "C2.3":
                    assert a == b, a["id"]
    for sid in ("C2.1", "C2.2", "C2.4"):
        assert v2["fixed_cases"][sid] == v3["fixed_cases"][sid]
    assert list(v2["subsections"]) == list(v3["subsections"])                                # engine/web read structure only: identical


def test_the_new_c2_3_example_is_the_approved_independent_one():
    f2, f3 = contract("C2", V2)["fixed_cases"], contract("C2", V3)["fixed_cases"]
    new, old = f3["C2.3"]["receiver_corruption"], f3["C2.2"]["receiver_corruption"]
    assert f2["C2.2"] == f3["C2.2"]                                                          # the original C2.2 example is unchanged
    assert (new["changed_position"], new["received_grid"], new["failed_groups"], f3["C2.3"]["localized_position"]) == \
           ("R2C3", ["1010", "0111", "1111"], ["R2", "C3"], "R2C3")
    assert old["changed_position"] == "R1C2" and not set(new["failed_groups"]) & set(old["failed_groups"])
    assert "R2C3" not in {p for c in f3["C2.4"]["two_bit_cases"] for p in c["flipped_positions"]}
    for sid, ped, i in [("C2.3", ped, i) for ped in ("P1", "P2", "P3") for i in range(5)]:
        move = contract("C2", V3)["subsections"][sid]["moves_by_pedagogy"][ped][i]
        assert "R1C2" not in move["exact_delivery"] + move["completion_evidence"] and "1110" not in move["exact_delivery"], move["id"]


# ------------------------------------------------------------------------------------------- B. active-version selection
def test_the_active_version_is_v3_for_new_sessions_and_legacy_is_v2():
    assert ACTIVE_CONTRACT_ID["C2"] == V3 and LEGACY_CONTRACT_ID["C2"] == V2
    assert contract("C2")["contract_id"] == V3 and contract("C2", V2)["contract_id"] == V2
    with pytest.raises(ValueError):
        contract("C2", "EKAGRAAI_CONTROLLED_C2_V9")


@pytest.mark.parametrize("section", ["C3", "C4"])
def test_other_sections_are_unaffected(section):
    path = STUDIES / f"controlled_{section.lower()}_contracts.json"
    assert contract(section) == json.loads(path.read_text()) and section not in CONTRACT_FILES
    assert contract(section, None) is contract(section)


def test_new_progress_state_binds_the_active_version_and_records_its_hash(monkeypatch):
    for active, expected in ((V3, V3_CONTRACT_SHA256), (V2, V2_CONTRACT_SHA256)):
        monkeypatch.setitem(ACTIVE_CONTRACT_ID, "C2", active)
        record = initial_state("C2.1", unified=True)["controlled_executor"]
        assert (record["contract_id"], record["contract_sha256"]) == (active, expected)


# --------------------------------------------------------------------------------------- C. a bound session keeps its version
@pytest.mark.parametrize("bound,cell,failed", [(V2, "R1C2", ["R1", "C2"]), (V3, "R2C3", ["R2", "C3"])])
@pytest.mark.parametrize("active", [V2, V3])
def test_a_bound_session_resolves_its_own_version_whatever_is_active(monkeypatch, bound, cell, failed, active):
    monkeypatch.setitem(ACTIVE_CONTRACT_ID, "C2", active)
    progress = _progress(bound)
    assert bound_contract_id(progress) == bound and contract_hash(progress) == (V2_CONTRACT_SHA256 if bound == V2 else V3_CONTRACT_SHA256)
    move, index = active_move(None, progress)
    assert move["id"] == "C2.3-P2-M03" and move["contract_id"] == bound and "exact_delivery" not in move
    assert [m["id"] for m in moves(progress)] == progress.required_move_ids
    ctx = json.loads(tutor_prompt(None, {}, [], None, executor.instance("C2.3", "P2", bound), move, index,
                                  response_mode="MOVE").split("[ACTIVE_MOVE_CONTEXT]")[1].split("[OUTPUT_SCHEMA]")[0])
    assert ctx["source_contract_sha256"] == contract_hash(progress)                           # the prompt is stamped with the session's hash
    # the learner has replied: full facts (the Tutor needs them to explain) belong to the session's own example
    replied = tutor_prompt(None, {}, [{"id": "1", "role": "TUTOR", "content": "q", "instructional_trace": {"pilot_move_id": move["id"], "pilot_response_mode": "MOVE"}},
                                      {"id": "2", "role": "LEARNER", "content": "a", "instructional_trace": None}],
                           None, executor.instance("C2.3", "P2", bound), move, index)
    assert cell in replied
    descriptor = visual_descriptor(move, {}, "complete")
    located = [(r, c) for r, row in enumerate(descriptor["c2_grid"]["panels"][0]["rows"]) for c, cell_ in enumerate(row) if "located" in cell_["flags"]]
    assert located == [(int(cell[1]) - 1, int(cell[3]) - 1)]


def test_the_binding_is_checked_against_the_bound_contract_so_tampering_is_still_detected():
    progress = _progress(V2)
    progress.instructional_state["controlled_executor"]["contract_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="differs"):
        active_move(None, progress)
    progress = _progress(V2)
    progress.instructional_state["controlled_executor"]["contract_id"] = "EKAGRAAI_CONTROLLED_C2_V9"
    with pytest.raises(ValueError, match="not available"):
        active_move(None, progress)


def test_refresh_is_stable_the_same_session_resolves_identically_every_time(monkeypatch):
    progress = _progress(V2)
    first = active_move(None, progress)
    for active in (V3, V2, V3):
        monkeypatch.setitem(ACTIVE_CONTRACT_ID, "C2", active)
        assert active_move(None, progress) == first and contract_hash(progress) == V2_CONTRACT_SHA256


# --------------------------------------------------------------------------- D. REAL sessions crossing a version switch
def _c2_rows(db, session_id):
    return db.scalars(select(SubsectionProgress).where(SubsectionProgress.session_id == session_id, SubsectionProgress.subsection_id.like("C2.%"))).all()


def _c2_prompts(llm):
    return [(role, system) for role, system in llm.prompts if role == "TUTOR" and "[ACTIVE_MOVE_CONTEXT]" in system and '"id":"C2.' in system]


def test_a_new_session_in_a_v3_world_binds_v3_throughout_c2():
    db = harness._db()
    try:
        runtime, created, ai, llm = driver.play_to_c2(db, "P2")
        driver.play_section(db, runtime, ai, created.id, "C2", "P2")
        rows = _c2_rows(db, created.id)
        assert len(rows) == 4 and {state(r)["contract_id"] for r in rows} == {V3} and {state(r)["contract_sha256"] for r in rows} == {V3_CONTRACT_SHA256}
        traces = [m.instructional_trace for m in db.scalars(select(Message).where(Message.role == "TUTOR")).all() if str((m.instructional_trace or {}).get("pilot_move_id", "")).startswith("C2.")]
        assert traces and {t["pilot_contract_sha256"] for t in traces} == {V3_CONTRACT_SHA256}
        c23 = next(t for t in traces if t["pilot_move_id"] == "C2.3-P2-M03" and t.get("pilot_visual"))
        assert c23["pilot_visual"]["c2_grid"]["version"] == visuals.VERSION
    finally:
        harness._close_db(db)


def test_an_in_flight_v2_session_keeps_v2_when_v3_becomes_active_and_a_second_attempt_stays_on_v2(monkeypatch):
    db = driver.open_db()
    try:
        monkeypatch.setitem(ACTIVE_CONTRACT_ID, "C2", V2)                                    # the world BEFORE the new version
        runtime, created, ai, llm = driver.play_to_c2(db, "P2")
        switched = []

        def after_move(move_id):                                                             # the new version is deployed mid-C2
            if move_id == "C2.2-P2-M03" and not switched:
                monkeypatch.setitem(ACTIVE_CONTRACT_ID, "C2", V3)
                switched.append(move_id)
        driver.play_section(db, runtime, ai, created.id, "C2", "P2", after_move=after_move)
        assert switched == ["C2.2-P2-M03"] and ACTIVE_CONTRACT_ID["C2"] == V3
        rows = _c2_rows(db, created.id)
        assert {state(r)["contract_id"] for r in rows} == {V2} and {state(r)["contract_sha256"] for r in rows} == {V2_CONTRACT_SHA256}   # all four subsections
        # every Tutor prompt of the whole C2 section, before AND after the switch, is stamped with V2 and the V2 example
        prompts = _c2_prompts(llm)
        assert len(prompts) >= 20 and {json.loads(s.split("[ACTIVE_MOVE_CONTEXT]")[1].split("[OUTPUT_SCHEMA]")[0])["source_contract_sha256"] for _, s in prompts} == {V2_CONTRACT_SHA256}
        def changed_cell(system):                                # the FACT value, not any mention (R2C3 is also just a data-cell name in a list)
            return driver.context_of(system)["verified_facts_for_active_move_only"].get("receiver_corruption", {}).get("changed_position")
        c23 = [s for _, s in prompts if '"id":"C2.3-P2-M02"' in s]
        assert c23 and {changed_cell(s) for s in c23} == {"R1C2"}                            # after the switch, still V2: never the new example
        c23_reply = [s for _, s in prompts if '"id":"C2.3-P2-M03"' in s and '"first_guided_question_turn":false' in s]
        assert c23_reply and {changed_cell(s) for s in c23_reply} == {"R1C2"}
        # persisted visuals are V2's too
        shown = [m.instructional_trace["pilot_visual"] for m in db.scalars(select(Message).where(Message.role == "TUTOR")).all()
                 if (m.instructional_trace or {}).get("pilot_move_id") == "C2.3-P2-M03" and (m.instructional_trace or {}).get("pilot_visual")]
        located = [[(r, c) for r, row in enumerate(v["c2_grid"]["panels"][0]["rows"]) for c, cell in enumerate(row) if "located" in cell["flags"]] for v in shown]
        assert shown and all(loc in ([], [(0, 1)]) for loc in located) and [(0, 1)] in located      # V2's cell R1C2 only; never R2C3
        # the C2 assessment fails -> the engine opens a SECOND C2 attempt while V3 is active
        driver.finish_section(db, runtime, ai, created.id, "C2", fail=True)
        attempts = {r.attempt_id for r in _c2_rows(db, created.id)}
        assert len(attempts) == 2
        # the second attempt's rows were created while V3 was active ...
        assert {state(r)["contract_id"] for r in _c2_rows(db, created.id) if r.status != "COMPLETED"} <= {V2, V3}
        # ... and the pin makes them V2 as soon as they are first used
        second = db.get(harness.Session, created.id).current_attempt_id
        pedagogy2 = db.scalar(select(harness.Attempt.pedagogy_id).where(harness.Attempt.id == second))
        created_as = {state(r)["contract_id"] for r in _c2_rows(db, created.id) if r.attempt_id == second}
        assert created_as == {V3}, created_as       # without the pin, this attempt would run on V3: the engine binds the ACTIVE version at creation
        driver.play_section(db, runtime, ai, created.id, "C2", pedagogy2, stop_after_move=f"C2.1-{pedagogy2}-M02")
        second_rows = [r for r in _c2_rows(db, created.id) if r.attempt_id == second]
        first_subsection = next(r for r in second_rows if r.subsection_id == "C2.1")
        assert state(first_subsection)["contract_id"] == V2 and state(first_subsection)["contract_sha256"] == V2_CONTRACT_SHA256
        instance = first_subsection.instructional_state["verified_instructional_instance"]
        assert instance["public"]["fixed_cases"] == contract("C2", V2)["fixed_cases"]["C2.1"]        # the lazily computed instance is V2's, not the active version's
    finally:
        harness._close_db(db)


def test_pinning_only_rebinds_a_pristine_row_and_never_one_in_progress(monkeypatch):
    db = harness._db()
    try:
        monkeypatch.setitem(ACTIVE_CONTRACT_ID, "C2", V2)
        runtime, created, ai, llm = driver.play_to_c2(db, "P2")
        driver.play_section(db, runtime, ai, created.id, "C2", "P2", stop_after_move="C2.1-P2-M02")
        monkeypatch.setitem(ACTIVE_CONTRACT_ID, "C2", V3)
        rows = {r.subsection_id: r for r in _c2_rows(db, created.id)}
        # a V3-bound row created for the same session while V3 is active
        fresh = SubsectionProgress(session_id=created.id, attempt_id=rows["C2.1"].attempt_id, subsection_id="C2.1", order_in_attempt=99, pedagogy_id="P1",
                                   status="ACTIVE", required_move_ids=rows["C2.1"].required_move_ids, required_content_ids=[], move_evidence={}, content_evidence={},
                                   instructional_state=initial_state("C2.1", unified=True))
        assert state(fresh)["contract_id"] == V3
        assert executor.pin_to_session_version(db, fresh) is True and state(fresh)["contract_id"] == V2 and state(fresh)["contract_sha256"] == V2_CONTRACT_SHA256
        assert executor.pin_to_session_version(db, rows["C2.1"]) is False                      # in progress (and already V2): untouched
        in_progress = SubsectionProgress(session_id=created.id, attempt_id=rows["C2.1"].attempt_id, subsection_id="C2.1", order_in_attempt=98, pedagogy_id="P1",
                                         status="ACTIVE", required_move_ids=rows["C2.1"].required_move_ids, required_content_ids=[], move_evidence={}, content_evidence={},
                                         instructional_state=initial_state("C2.1", unified=True))
        in_progress.instructional_state["controlled_executor"]["move_index"] = 2
        assert executor.pin_to_session_version(db, in_progress) is False and state(in_progress)["contract_id"] == V3   # never rebinds a row already in use
    finally:
        harness._close_db(db)
