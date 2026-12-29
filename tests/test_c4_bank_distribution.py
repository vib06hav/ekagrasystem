"""C4 V2.0 distribution: the pinned manifest line, scripts/assessment_banks.py (--only-c4 / --include-c4 /
--allow-review-candidate) and the startup hash guard for an opted-in C4. The C1/C2 and C3 views must be unchanged.
Never writes to the live bank folder: every install goes to tmp_path."""
import hashlib
import importlib.util
import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from private_banks import NO_BANKS                                      # noqa: E402
from test_c4_contract_driven_runtime import C4_FILE, C4_NAME, C4_SHA   # noqa: E402
from test_count_driven_c1_c2 import make_bank                           # noqa: E402

from solo_harness.runtime import count_driven_assessment as cd          # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "assessment" / "count_driven_banks.sha256"
_spec = importlib.util.spec_from_file_location("assessment_banks_script_c4", ROOT / "scripts" / "assessment_banks.py")
script = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(script)
needs_bank = pytest.mark.skipif(not C4_FILE.is_file(), reason=NO_BANKS)
sections = lambda entries: sorted(n.split("_")[1] for n in entries)


def test_manifest_pins_the_exact_c4_review_candidate_hash_only():
    entries = cd.parse_manifest(MANIFEST)
    assert entries[C4_NAME] == C4_SHA == "0b6867d33aaac00af33934ab148d90111ec3f1fa22aae0639da22e47247d8000"
    assert "REVIEW_CANDIDATE" in C4_NAME and "{" not in MANIFEST.read_text()
    assert [n for n in entries if n.startswith("EKAGRAAI_C4_")] == [C4_NAME]


def test_existing_views_are_unchanged_and_c4_only_appears_when_asked():
    assert sections(script.read_manifest(MANIFEST)) == ["C1", "C2"]
    assert sections(script.read_manifest(MANIFEST, True)) == ["C1", "C2", "C3"]
    assert sections(script.read_manifest(MANIFEST, True, True)) == ["C3"]
    assert sections(script.read_manifest(MANIFEST, c4="include")) == ["C1", "C2", "C4"]
    assert sections(script.read_manifest(MANIFEST, c4="only")) == ["C4"]
    assert sections(script.read_manifest(MANIFEST, True, False, "include")) == ["C1", "C2", "C3", "C4"]


def test_a_manifest_without_c4_is_refused_only_when_c4_is_requested(tmp_path):
    m = tmp_path / "m.sha256"
    m.write_text("".join(line + "\n" for line in MANIFEST.read_text().splitlines() if "_C4_" not in line))
    assert sections(script.read_manifest(m, True)) == ["C1", "C2", "C3"]
    for mode in ("include", "only"):
        with pytest.raises(SystemExit, match="lists no C4"):
            script.read_manifest(m, c4=mode)


@needs_bank
def test_install_refuses_a_review_candidate_without_the_explicit_flag_and_changes_nothing(tmp_path, capsys):
    src = tmp_path / "src"; src.mkdir(); shutil.copyfile(C4_FILE, src / C4_NAME)
    dest = tmp_path / "dest"
    assert script.main(["--only-c4", "install", str(src), "--dest", str(dest)]) == 1
    assert "REVIEW CANDIDATE" in capsys.readouterr().out and not dest.exists()
    assert script.main(["--only-c4", "--allow-review-candidate", "install", str(src), "--dest", str(dest)]) == 0
    assert [p.name for p in dest.iterdir()] == [C4_NAME] and hashlib.sha256((dest / C4_NAME).read_bytes()).hexdigest() == C4_SHA
    assert "[REVIEW CANDIDATE - not human-approved]" in capsys.readouterr().out


@needs_bank
def test_a_one_byte_different_c4_bank_is_refused_by_install_verify_and_startup(tmp_path, capsys):
    src = tmp_path / "src"; src.mkdir()
    (src / C4_NAME).write_bytes(C4_FILE.read_bytes() + b"\n")                  # still valid JSON, different hash
    assert script.main(["--only-c4", "--allow-review-candidate", "install", str(src), "--dest", str(tmp_path / "d")]) == 1
    assert "HASH MISMATCH" in capsys.readouterr().out and not (tmp_path / "d").exists()
    assert script.main(["--only-c4", "verify", str(src)]) == 1
    settings = SimpleNamespace(count_driven_bank_dir=src, require_count_driven_assessment=False, count_driven_optin_sections="C4",
                               count_driven_manifest=MANIFEST)
    with pytest.raises(cd.CountDrivenConfigurationError, match="does not match the manifest"):
        cd.verify_deployment(settings)


@needs_bank
def test_startup_guard_accepts_the_pinned_c4_bank_beside_c1_c2_and_c3_only_when_opted_in(tmp_path):
    d = tmp_path / "banks"; d.mkdir()
    for section in ("C1", "C2"):
        (d / f"EKAGRAAI_{section}_ASSESSMENT_BANK_A_B_C_TEST_CONTENT_CANDIDATE.json").write_text(json.dumps(make_bank(section)))
    shutil.copyfile(C4_FILE, d / C4_NAME)
    opted = SimpleNamespace(count_driven_bank_dir=d, require_count_driven_assessment=False, count_driven_optin_sections="C4",
                            count_driven_manifest=MANIFEST)
    assert cd.verify_deployment(opted) == {"C4": C4_SHA}
    off = SimpleNamespace(count_driven_bank_dir=d, require_count_driven_assessment=False, count_driven_optin_sections="",
                          count_driven_manifest=MANIFEST)
    assert cd.verify_deployment(off) == {}                                      # not opted in: the C4 file is not even read


def test_c5_stays_unsupported_by_the_tooling_and_the_runtime(tmp_path):
    assert "C5" not in script.SECTIONS + script.OPTIONAL_SECTIONS + script.C4_SECTIONS
    with pytest.raises(cd.CountDrivenConfigurationError, match="C5"):
        cd.optin_sections(SimpleNamespace(count_driven_bank_dir=tmp_path, require_count_driven_assessment=False,
                                          count_driven_optin_sections="C5", count_driven_manifest=None))
