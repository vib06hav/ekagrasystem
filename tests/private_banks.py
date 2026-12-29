"""Where tests find the private C1-C4 assessment banks: only in the folder named by ``EKAGRA_CANDIDATE_BANK_DIR``.

The banks hold answer keys, so they live outside the repository and there is no in-repository fallback. Without the
variable, tests that need the real banks are skipped with ``NO_BANKS`` as the reason; everything else still runs.
See docs/count_driven_assessment_banks.md ("Running the tests against the real banks").
"""
import os
from pathlib import Path

_configured = os.environ.get("EKAGRA_CANDIDATE_BANK_DIR", "").strip()
# Unset: a path that cannot exist, so every ``is_file()`` / ``is_dir()`` guard is simply False.
BANK_DIR = Path(_configured).expanduser() if _configured else Path(os.devnull) / "EKAGRA_CANDIDATE_BANK_DIR-is-not-set"
NO_BANKS = ("private assessment banks are not available: set EKAGRA_CANDIDATE_BANK_DIR to the external bank folder "
            f"(currently {_configured or 'unset'})")
