"""Run the Phase 4.2 browser checks and keep their screenshots (docs/audits/c2/phase4_2/evidence/screenshots).
Usage (repo root):  PYTHONPATH=src:tests python tools/research/capture_c2_phase42_screens.py [OUT_DIR]"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/audits/c2/phase4_2/evidence/screenshots"
sys.path.insert(0, str(ROOT / "tests"))
import test_c2_phase42_browser as browser_tests  # noqa: E402

browser_tests.SHOT_DIR = OUT
sys.exit(pytest.main([str(ROOT / "tests/test_c2_phase42_browser.py"), "-q", "-p", "no:cacheprovider", "-rs"]))
