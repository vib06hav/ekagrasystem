"""Private-bank distribution: the pinned manifest, the install/verify/package script, and the startup hash check.
Synthetic files are used wherever the real private banks are not needed; real-bank cases skip when absent."""
import hashlib
import importlib.util
import os
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from solo_harness.runtime import count_driven_assessment as cd

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "assessment" / "count_driven_banks.sha256"
REAL_DIR = Path(os.environ.get("EKAGRA_CANDIDATE_BANK_DIR", ROOT / "local-artifacts" / "assessment_banks"))
needs_real_banks = pytest.mark.skipif(not REAL_DIR.is_dir(), reason="candidate bank directory not available")

_spec = importlib.util.spec_from_file_location("assessment_banks_script", ROOT / "scripts" / "assessment_banks.py")
script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(script)

C1 = "EKAGRAAI_C1_ASSESSMENT_BANK_A_B_C_V9_CONTENT_CANDIDATE.json"
C2 = "EKAGRAAI_C2_ASSESSMENT_BANK_A_B_C_V9_CONTENT_CANDIDATE.json"


def _synthetic(tmp_path, c1=b'{"c":1}', c2=b'{"c":2}'):
    src = tmp_path / "src"
    src.mkdir()
    (src / C1).write_bytes(c1)
    (src / C2).write_bytes(c2)
    manifest = tmp_path / "m.sha256"
    manifest.write_text(f"# test\n{hashlib.sha256(b'{\"c\":1}').hexdigest()}  {C1}\n{hashlib.sha256(b'{\"c\":2}').hexdigest()}  {C2}\n")
    return src, manifest


def test_repository_manifest_is_hash_only_and_lists_exactly_one_bank_per_section():
    entries = cd.parse_manifest(MANIFEST)
    assert sorted(n.split("_")[1] for n in entries) == ["C1", "C2", "C3", "C4"]  # C3/C4 = optional contract-driven REVIEW candidates
    assert all(len(h) == 64 for h in entries.values())
    assert entries["EKAGRAAI_C1_ASSESSMENT_BANK_A_B_C_V3.3_FINAL_CONTENT_CANDIDATE.json"].startswith("62dd0022")
    assert entries["EKAGRAAI_C2_ASSESSMENT_BANK_A_B_C_V1.0_CONTENT_CANDIDATE.json"].startswith("41afb3a8")
    assert entries["EKAGRAAI_C3_ASSESSMENT_BANK_A_B_C_V1.7_4MCQ_1SUB_REVIEW_CANDIDATE.json"].startswith("829008db")
    assert MANIFEST.stat().st_size < 2500                       # a manifest, not content


@needs_real_banks
def test_real_banks_match_the_pinned_manifest_and_the_startup_guard_accepts_them():
    assert script.check(REAL_DIR, script.read_manifest(MANIFEST)) == []
    settings = SimpleNamespace(count_driven_bank_dir=REAL_DIR, require_count_driven_assessment=True, count_driven_manifest=MANIFEST)
    assert cd.verify_deployment(settings) == {"C1": "62dd002237208ade18cd9325ff50c1bbd9f9cb14744a36d0df2db5989ef5c231",
                                              "C2": "41afb3a8614c42519a13d889dabeaf50f033f6c2780513aeb2a64b4c77a76621"}


@needs_real_banks
def test_a_one_byte_different_real_bank_is_refused_at_startup(tmp_path):
    for f in REAL_DIR.glob("EKAGRAAI_C*.json"):
        data = f.read_bytes()
        (tmp_path / f.name).write_bytes(data + b"\n" if f.name.startswith("EKAGRAAI_C2") else data)   # still valid JSON, different hash
    settings = SimpleNamespace(count_driven_bank_dir=tmp_path, require_count_driven_assessment=True, count_driven_manifest=MANIFEST)
    with pytest.raises(cd.CountDrivenConfigurationError, match="does not match the manifest"):
        cd.verify_deployment(settings)


def test_unusable_manifests_stop_startup(tmp_path):
    for body in ("garbage line\n", f"{'a' * 64}  {C1}\n", ""):          # malformed / no C2 / empty
        bad = tmp_path / "bad.sha256"
        bad.write_text(body)
        with pytest.raises(cd.CountDrivenConfigurationError):
            cd.parse_manifest(bad)
    with pytest.raises(cd.CountDrivenConfigurationError, match="cannot be read"):
        cd.parse_manifest(tmp_path / "absent.sha256")


def test_install_from_zip_verifies_then_copies_and_is_idempotent(tmp_path):
    src, manifest = _synthetic(tmp_path)
    pkg = tmp_path / "p.zip"
    assert script.main(["--manifest", str(manifest), "package", str(src), str(pkg)]) == 0
    dest = tmp_path / "dest"
    assert script.main(["--manifest", str(manifest), "install", str(pkg), "--dest", str(dest)]) == 0
    assert sorted(p.name for p in dest.iterdir()) == sorted([C1, C2])
    assert script.main(["--manifest", str(manifest), "install", str(pkg), "--dest", str(dest)]) == 0
    assert script.main(["--manifest", str(manifest), "verify", str(dest)]) == 0


def test_package_is_reproducible_byte_for_byte(tmp_path):
    src, manifest = _synthetic(tmp_path)
    a, b = tmp_path / "a.zip", tmp_path / "b.zip"
    script.main(["--manifest", str(manifest), "package", str(src), str(a)])
    script.main(["--manifest", str(manifest), "package", str(src), str(b)])
    assert a.read_bytes() == b.read_bytes()


def test_tampered_missing_or_extra_files_are_refused_and_nothing_is_installed(tmp_path, capsys):
    src, manifest = _synthetic(tmp_path)
    (src / C2).write_bytes(b'{"c":"tampered"}')
    dest = tmp_path / "dest"
    assert script.main(["--manifest", str(manifest), "install", str(src), "--dest", str(dest)]) == 1
    assert "HASH MISMATCH" in capsys.readouterr().out and not dest.exists()
    (src / C2).unlink()
    assert script.main(["--manifest", str(manifest), "install", str(src), "--dest", str(dest)]) == 1
    assert "missing" in capsys.readouterr().out and not dest.exists()


def test_a_different_bank_already_in_the_destination_blocks_install_without_deleting_it(tmp_path, capsys):
    src, manifest = _synthetic(tmp_path)
    dest = tmp_path / "dest"
    dest.mkdir()
    old = dest / "EKAGRAAI_C1_ASSESSMENT_BANK_A_B_C_V3.2_OLD_CONTENT_CANDIDATE.json"
    old.write_bytes(b"{}")
    assert script.main(["--manifest", str(manifest), "install", str(src), "--dest", str(dest)]) == 1
    assert old.exists() and "already holds other bank files" in capsys.readouterr().out
    assert not (dest / C1).exists()


def test_zip_member_paths_are_flattened_and_unlisted_members_ignored(tmp_path):
    src, manifest = _synthetic(tmp_path)
    pkg = tmp_path / "evil.zip"
    with zipfile.ZipFile(pkg, "w") as z:
        z.writestr(f"../../escape/{C1}", (src / C1).read_bytes())
        z.writestr(C2, (src / C2).read_bytes())
        z.writestr("extra.txt", b"x")
    dest = tmp_path / "dest"
    assert script.main(["--manifest", str(manifest), "install", str(pkg), "--dest", str(dest)]) == 0
    assert sorted(p.name for p in dest.iterdir()) == sorted([C1, C2]) and not (tmp_path.parent / "escape").exists()


def test_settings_treats_blank_manifest_as_unset_and_reads_the_variable(monkeypatch):
    from solo_harness.config import Settings
    base = dict(database_url="postgresql+psycopg://u:p@localhost:1/none", study_dir=ROOT / "studies")
    monkeypatch.setenv("COUNT_DRIVEN_MANIFEST", "")
    assert Settings(**base).count_driven_manifest is None
    monkeypatch.setenv("COUNT_DRIVEN_MANIFEST", "/etc/ekagra/count_driven_banks.sha256")
    assert str(Settings(**base).count_driven_manifest) == "/etc/ekagra/count_driven_banks.sha256"


def test_without_a_manifest_behaviour_is_unchanged(tmp_path):
    settings = SimpleNamespace(count_driven_bank_dir=None, require_count_driven_assessment=False)   # no manifest attribute at all
    assert cd.verify_deployment(settings) == {}
