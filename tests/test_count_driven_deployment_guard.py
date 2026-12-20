"""Fail-fast guard: when count-driven C1/C2 is required, a missing or invalid bank must stop startup,
and the runtime must never silently fall back to the old 3+1 banks. Default (off) behaviour is unchanged."""
import json
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from solo_harness.config import Settings
from solo_harness.runtime import count_driven_assessment as cd

ROOT = Path(__file__).resolve().parents[1]
REAL_DIR = Path(os.environ.get("EKAGRA_CANDIDATE_BANK_DIR", ROOT / "local-artifacts" / "assessment_banks"))
needs_real_banks = pytest.mark.skipif(not REAL_DIR.is_dir(), reason="candidate bank directory not available")


def _settings(directory=None, required=False):
    return SimpleNamespace(count_driven_bank_dir=directory, require_count_driven_assessment=required)


def test_default_is_off_and_keeps_the_legacy_fallback():
    s = _settings()
    assert cd.verify_deployment(s) == {}
    assert cd.enabled_for(s, "C1") is False and cd.enabled_for(s, "C2") is False      # legacy 3+1 path, unchanged
    assert cd.enabled_for(SimpleNamespace(count_driven_bank_dir=None), "C1") is False   # settings without the new field


def test_settings_field_defaults_false_and_reads_the_environment(monkeypatch):
    base = dict(database_url="postgresql+psycopg://u:p@localhost:1/none", study_dir=ROOT / "studies")
    assert Settings(**base).require_count_driven_assessment is False
    monkeypatch.setenv("REQUIRE_COUNT_DRIVEN_ASSESSMENT", "true")
    monkeypatch.setenv("COUNT_DRIVEN_BANK_DIR", "/var/lib/ekagra/candidate-banks")
    s = Settings(**base)
    assert s.require_count_driven_assessment is True and str(s.count_driven_bank_dir) == "/var/lib/ekagra/candidate-banks"


def test_required_without_a_directory_never_falls_back():
    s = _settings(None, required=True)
    with pytest.raises(cd.CountDrivenConfigurationError):
        cd.verify_deployment(s)
    for section in ("C1", "C2"):
        with pytest.raises(cd.CountDrivenConfigurationError):
            cd.enabled_for(s, section)
    assert cd.enabled_for(s, "C3") is False and cd.enabled_for(s, "C4") is False       # C3/C4 are never affected


def test_required_with_a_missing_directory_fails(tmp_path):
    with pytest.raises(cd.CountDrivenConfigurationError):
        cd.verify_deployment(_settings(tmp_path / "nope", required=True))


def test_required_with_an_empty_directory_fails(tmp_path):
    with pytest.raises(cd.CandidateBankError):
        cd.verify_deployment(_settings(tmp_path, required=True))


@needs_real_banks
def test_required_with_valid_banks_returns_their_hashes():
    hashes = cd.verify_deployment(_settings(REAL_DIR, required=True))
    assert set(hashes) == {"C1", "C2"} and all(len(h) == 64 for h in hashes.values())
    assert all(hashes[s] == cd.load_candidate_bank(REAL_DIR, s)[1] for s in hashes)
    assert cd.enabled_for(_settings(REAL_DIR, required=True), "C1") is True


@needs_real_banks
def test_required_with_one_missing_bank_fails(tmp_path):
    shutil.copy(next(REAL_DIR.glob("EKAGRAAI_C1_*CONTENT_CANDIDATE*.json")), tmp_path)   # C2 bank deliberately absent
    with pytest.raises(cd.CandidateBankError):
        cd.verify_deployment(_settings(tmp_path, required=True))


@needs_real_banks
def test_required_with_a_corrupted_bank_fails_and_names_the_problem(tmp_path):
    for f in REAL_DIR.glob("EKAGRAAI_C*_*CONTENT_CANDIDATE*.json"):
        shutil.copy(f, tmp_path)
    c2 = next(tmp_path.glob("EKAGRAAI_C2_*.json"))
    data = json.loads(c2.read_text())
    del data["sets"]["B"]["public"]["mcqs"][5]                                      # one question lost from set B
    c2.write_text(json.dumps(data))
    with pytest.raises(cd.CandidateBankError) as err:
        cd.verify_deployment(_settings(tmp_path, required=True))
    assert err.value.issues


@needs_real_banks
def test_the_guard_does_not_modify_the_banks():
    before = {p.name: p.read_bytes() for p in REAL_DIR.glob("*.json")}
    cd.verify_deployment(_settings(REAL_DIR, required=True))
    assert {p.name: p.read_bytes() for p in REAL_DIR.glob("*.json")} == before


def test_app_startup_runs_the_guard_before_the_database():
    src = (ROOT / "src" / "solo_harness" / "main.py").read_text()
    assert src.index("verify_deployment(") < src.index("bootstrap(get_settings())")


def test_blank_bank_dir_means_unset_not_the_current_directory(monkeypatch):
    monkeypatch.setenv("COUNT_DRIVEN_BANK_DIR", "")
    s = Settings(database_url="postgresql+psycopg://u:p@localhost:1/none", study_dir=ROOT / "studies")
    assert s.count_driven_bank_dir is None and cd.enabled_for(s, "C1") is False
