#!/usr/bin/env python3
"""Install, verify or package the private C1/C2 count-driven assessment banks (standard library only).

The banks are NOT in this repository (it is public and they hold answer keys and rubrics). They travel as a
separate package; this script checks every file against the hash-only manifest that IS in the repository
(assessment/count_driven_banks.sha256) and refuses anything that does not match byte for byte.

  python scripts/assessment_banks.py install  <package.zip | folder>   verify, then copy into local-artifacts/assessment_banks
  python scripts/assessment_banks.py verify   [folder]                 check an installed folder (default: the install folder)
  python scripts/assessment_banks.py package  <source folder> <out.zip>  build a reproducible package (maintainers)

Contract-driven C3 (a REVIEW candidate, not human-approved) is optional and never touched unless asked:
  python scripts/assessment_banks.py --only-c3 install <folder | zip>   install just the C3 bank (C1/C2 files untouched)
  python scripts/assessment_banks.py --include-c3 verify                check C1, C2 and C3 together

Exit code 0 only when everything matches. Bank content is never printed.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "assessment" / "count_driven_banks.sha256"
DEFAULT_DEST = ROOT / "local-artifacts" / "assessment_banks"
SECTIONS = ("C1", "C2")
OPTIONAL_SECTIONS = ("C3",)      # contract-driven C3 REVIEW candidate: only handled with --include-c3, so C1/C2 packages are unaffected


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_manifest(path: Path, include_optional: bool = False, only_optional: bool = False) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r"([0-9a-f]{64}) [ *](\S+)", line)
        if not m or m.group(2) in entries:
            raise SystemExit(f"error: invalid or duplicate manifest entry: {line[:80]}")
        entries[m.group(2)] = m.group(1)
    for section in (() if only_optional else SECTIONS) + (OPTIONAL_SECTIONS if include_optional else ()):
        if not [n for n in entries if n.startswith(f"EKAGRAAI_{section}_")]:
            raise SystemExit(f"error: manifest lists no {section} bank")
    if only_optional:                              # --only-c3: install/verify/package just the C3 review-candidate bank
        entries = {n: h for n, h in entries.items() if any(n.startswith(f"EKAGRAAI_{s}_") for s in OPTIONAL_SECTIONS)}
    elif not include_optional:                       # default view: exactly the C1/C2 entries, byte-for-byte as before
        entries = {n: h for n, h in entries.items() if not any(n.startswith(f"EKAGRAAI_{s}_") for s in OPTIONAL_SECTIONS)}
    return entries


def _sections(manifest: dict[str, str]) -> tuple[str, ...]:
    return tuple(s for s in SECTIONS + OPTIONAL_SECTIONS if any(n.startswith(f"EKAGRAAI_{s}_") for n in manifest))


def check(folder: Path, manifest: dict[str, str]) -> list[str]:
    """Problems found in ``folder`` (empty list = exact match). Extra bank-like files count as problems."""
    problems = []
    for name, expected in manifest.items():
        f = folder / name
        if not f.is_file():
            problems.append(f"missing: {name}")
        elif sha256(f) != expected:
            problems.append(f"HASH MISMATCH: {name} (expected {expected[:12]}…, found {sha256(f)[:12]}…)")
    for section in _sections(manifest):
        for f in sorted(folder.glob(f"EKAGRAAI_{section}_*.json")):
            if f.name not in manifest:
                problems.append(f"unexpected {section} bank (would make the app refuse to start): {f.name}")
    return problems


def cmd_verify(folder: Path, manifest_path: Path, include_c3: bool = False, only_c3: bool = False) -> int:
    manifest = read_manifest(manifest_path, include_c3 or only_c3, only_c3)
    problems = check(folder, manifest)
    for name, digest in manifest.items():
        print(f"{'OK  ' if not any(name in p for p in problems) else 'FAIL'} {digest}  {name}")
    for p in problems:
        print("  " + p)
    print("VERIFIED: banks match the manifest." if not problems else "NOT VERIFIED.")
    return 1 if problems else 0


def cmd_install(source: Path, dest: Path, manifest_path: Path, include_c3: bool = False, only_c3: bool = False) -> int:
    manifest = read_manifest(manifest_path, include_c3 or only_c3, only_c3)
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp)
        if source.is_dir():
            files = {f.name: f for f in source.rglob("*.json")}
        elif zipfile.is_zipfile(source):
            with zipfile.ZipFile(source) as z:
                for member in z.infolist():
                    base = Path(member.filename).name            # flatten: never trust paths inside the archive
                    if base in manifest and not member.is_dir():
                        (staged / base).write_bytes(z.read(member))
            files = {f.name: f for f in staged.iterdir()}
        else:
            print(f"error: {source} is neither a folder nor a zip file")
            return 2
        picked = {n: files[n] for n in manifest if n in files}
        folder = staged / "verify"
        folder.mkdir()
        for n, f in picked.items():
            shutil.copyfile(f, folder / n)
        problems = check(folder, manifest)
        if problems:
            print("Refusing to install: the package does not match this branch's manifest.")
            for p in problems:
                print("  " + p)
            return 1
        dest.mkdir(parents=True, exist_ok=True)
        clash = [p.name for s in _sections(manifest) for p in dest.glob(f"EKAGRAAI_{s}_*.json") if p.name not in manifest]
        if clash:
            print(f"Refusing to install: {dest} already holds other bank files: {', '.join(clash)}")
            print("Move them out of that folder, then run this again (nothing was changed).")
            return 1
        for n in manifest:
            shutil.copyfile(folder / n, dest / n)
    print(f"Installed {len(manifest)} banks into {dest}")
    return cmd_verify(dest, manifest_path, include_c3, only_c3)


def cmd_package(source: Path, out: Path, manifest_path: Path, include_c3: bool = False, only_c3: bool = False) -> int:
    manifest = read_manifest(manifest_path, include_c3 or only_c3, only_c3)
    problems = check(source, manifest)
    if problems:
        print("Refusing to package: the source folder does not match the manifest.")
        for p in problems:
            print("  " + p)
        return 1
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:       # fixed timestamps + order = reproducible bytes
        for n in sorted(manifest):
            info = zipfile.ZipInfo(n, (1980, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, (source / n).read_bytes())
        info = zipfile.ZipInfo("count_driven_banks.sha256", (1980, 1, 1, 0, 0, 0))
        info.external_attr = 0o644 << 16
        z.writestr(info, manifest_path.read_bytes())
    print(f"Wrote {out}\npackage sha256 {sha256(out)}\nKEEP THIS PACKAGE PRIVATE: it contains answer keys and rubrics.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    ap.add_argument("--include-c3", action="store_true", help="also install/verify/package the contract-driven C3 REVIEW candidate bank")
    ap.add_argument("--only-c3", action="store_true", help="install/verify/package ONLY the C3 REVIEW candidate bank (C1/C2 files untouched)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("install"); i.add_argument("source", type=Path); i.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    v = sub.add_parser("verify"); v.add_argument("folder", type=Path, nargs="?", default=DEFAULT_DEST)
    p = sub.add_parser("package"); p.add_argument("source", type=Path); p.add_argument("out", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "install":
        return cmd_install(a.source, a.dest, a.manifest, a.include_c3, a.only_c3)
    if a.cmd == "verify":
        return cmd_verify(a.folder, a.manifest, a.include_c3, a.only_c3)
    return cmd_package(a.source, a.out, a.manifest, a.include_c3, a.only_c3)


if __name__ == "__main__":
    sys.exit(main())
