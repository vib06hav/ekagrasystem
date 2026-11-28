# C2 Phase 4.5 — Test Report

Evidence class: **deterministic / mock-provider**. No real model, no network, no credentials.

| Run | Result |
|---|---|
| Full non-browser suite, SQLite harness (earlier in phase) | 2370 passed, 36 skipped, 10 xfailed |
| Full non-browser suite with a throwaway local PostgreSQL 16 (migrated with Alembic to head; `EKAGRA_STAGE3_DATABASE_URL`) — final state of code | **2394 passed, 12 skipped, 10 xfailed, 0 failed** (3 m 57 s) |
| `tests/e2e` (Playwright Chrome, own process) | 8 passed |
| `tests/e2e_c2` (own process) | 33 passed, 1 failed on first run (see below) → the failing test passed on 2 consecutive isolated re-runs |

Skips/xfails are pre-existing (superseded C1 v2.2 prompt tests; guided-only visual cases; the 10 xfails are the documented C2-PH-01 hint targets).

## The one e2e failure
`test_live_full_p3_section_then_the_real_freeze_uses_the_pinned_bank[D]` asserted `"TEACHING COMPLETE"` immediately after `wait_for_function(... innerText.includes('effort') ...)`. The text "effort" is also in the preceding button "Continue to effort rating", so the wait can return before the page swaps to the effort screen. Stub provider (no model), benign text, no validator hold involved (the page body shows the final lesson move and the continue button). Classified as a **pre-existing timing race in the test**, not a Phase 4.5 regression; I did not modify the test. Residual risk: the claim "not caused by Phase 4.5" rests on that diagnosis plus two clean re-runs, not on a root-cause fix.

## New Phase 4.5 tests
`test_c2_phase45_claims.py` 42, `…_runtime_gating.py` 6, `…_math_independence.py` 3, `…_visual_integrity.py` (per-version parametrised), plus the updated `test_c2_visual_rendering.py` case. See ADVERSARIAL report for the matrix.

## Not run
Browser validation of a *held* turn or of the new visual identity attributes in the live Docker service (18090 untouched); real-model replay.
