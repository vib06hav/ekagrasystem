"""Phase 4.6: review-package generator (blind sheet really is blind, 44 levels), and the read-only alignment audit (banks untouched)."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/research"))
import audit_c2_alignment_phase46 as align  # noqa: E402
import build_c2_review_package as pkg  # noqa: E402

BANKS = [align.ORIGINAL, align.CANDIDATE]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def test_review_package_is_generated_and_hint_sheet_is_blind(tmp_path):
    assert pkg.main(["--out", str(tmp_path)]) == 0
    sheet = (tmp_path / "HINT_REVIEW_SHEET.md").read_text()
    key = json.loads((tmp_path / "evidence/hint_review_key.json").read_text())
    assert key["levels"] == 44 and sum(1 for line in sheet.splitlines() if line.startswith("| ") and line.split("|")[1].strip().isdigit()) == 44
    for leak in ("withheld", "derived", "orientation", "Derived from"):
        assert leak not in sheet.split("## Blinding")[0] + sheet.split("## Sheet")[1]
    for w in key["withheld_authored_hints"]:
        assert w["text"] not in sheet
    expert = (tmp_path / "EXPERT_CONTENT_REVIEW_PROTOCOL.md").read_text()
    assert all(f"## {s} —" in expert for s in ("C2.1", "C2.2", "C2.3", "C2.4")) and "NO review has been performed" in expert


def test_alignment_audit_is_read_only_and_reports_both_banks(tmp_path):
    before = [sha(b) for b in BANKS]
    assert align.main(["--out", str(tmp_path)]) == 0
    assert [sha(b) for b in BANKS] == before
    report = json.loads((tmp_path / "alignment_phase46.json").read_text())
    assert report["read_only"] is True and set(report["banks"]) == {"original", "C2_BANK_V2"}
    diff = report["coverage_difference"]
    assert diff["MCQ3"]["same_role"] is False and diff["MCQ1"]["same_role"] is True      # the banks are NOT item-for-item equivalent
