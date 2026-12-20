"""Guards the adoption of upstream's consolidated single-path runtime (replaces test_merge_resolution_integrity.py).

It pins what the integration decided: removed pilot/legacy APIs stay removed, every section carries its overlay pin,
the C3 pin follows the same state-key pattern as C1/C2/C4, and no conflict markers or dead references remain.
"""
import inspect
import subprocess
from pathlib import Path

import pytest

from solo_harness import config, web
from solo_harness.runtime import controlled_executor as executor
from solo_harness.runtime.engine import SessionRuntime

SRC = Path(__file__).parent.parent / "src" / "solo_harness"


def test_no_conflict_markers_remain_in_source_or_tests():
    for root in (SRC, Path(__file__).parent):
        for path in root.rglob("*.py"):
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                assert not line.startswith(("<<<<<<< ", ">>>>>>> ")), f"{path}: {line}"


@pytest.mark.parametrize("name", ["enable_c1_isolated_pilot", "enable_c2_isolated_pilot", "enable_c3_isolated_pilot",
                                  "enable_c4_isolated_pilot", "enable_c1_conversation_context",
                                  "enable_controlled_c11_pilot", "enable_controlled_c1_full_pilot",
                                  "enable_v051_unified_study"])
def test_per_section_pilot_settings_are_gone(name):
    assert name not in config.Settings.model_fields


def test_session_creation_takes_no_pilot_arguments():
    parameters = set(inspect.signature(SessionRuntime.create_v051_internal_test_session).parameters)
    assert not {p for p in parameters if "pilot" in p or p in ("unified_controlled_study", "c1_conversation_context")}


@pytest.mark.parametrize("name", ["isolated_c3", "c3_expected_overlay_hash", "isolated_c2", "isolated_c4"])
def test_old_pilot_specific_executor_apis_are_not_restored(name):
    assert not hasattr(executor, name)


def test_move_visual_projection_is_not_restored():
    assert not hasattr(web, "project_move_visuals") and not hasattr(web, "_is_isolated_pilot_trace")


@pytest.mark.parametrize("section", ["C1", "C2", "C3", "C4"])
def test_every_section_state_pins_the_overlay_hash(section):
    state = executor.initial_state(f"{section}.1")
    record = next(iter(state.values()))
    assert len(record["execution_overlay_sha256"]) == 64
    assert ("execution_overlay_id" in record) == (section == "C3")      # the id is a C3-only addition


def test_c3_pin_uses_the_loaded_overlay_identity_and_canonical_hash():
    from solo_harness.runtime import controlled_c3_pilot_prompts as c3
    record = executor.initial_state("C3.1")["controlled_executor"]
    assert record["execution_overlay_id"] == c3.OVERLAY_ID == "C3_ISOLATED_PILOT_OVERLAY_V1"
    assert record["execution_overlay_sha256"] == c3.overlay_hash()


def test_validate_audit_no_longer_exempts_c3():
    assert 'section != "C3"' not in inspect.getsource(executor.validate_audit)


def test_session_snapshot_stamps_the_word_cap_policy_and_no_pilot_markers(tmp_path):
    source = inspect.getsource(SessionRuntime.create_v051_internal_test_session)
    assert '"word_cap_policy": WORD_CAP_POLICY' in source
    assert "isolated_pilot_version" not in source and "unified_controlled_study" not in source


def test_participant_slot_flow_is_present():
    from solo_harness.studies import participant_slots
    assert participant_slots.SLOTS and callable(participant_slots.schedule_for)
