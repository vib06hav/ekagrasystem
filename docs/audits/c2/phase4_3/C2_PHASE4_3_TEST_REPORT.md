# C2 Phase 4.3 — Test Report

## Environment and commands
Python 3.11 venv (deps as in `pyproject.toml` incl. dev extras); Chrome 158 via Playwright `channel="chrome"`; PostgreSQL: disposable server at 127.0.0.1:54329 (initdb in the session scratchpad), databases `ekagra_p43` (migrated to `0010`) and per-run `ekagra_e2e_*` (created and dropped by the fixtures); the admin URL must be loopback (enforced by the existing safety module).
```
# full suite with the PostgreSQL-gated tests
EKAGRA_STAGE3_DATABASE_URL=postgresql+psycopg://…@127.0.0.1:54329/ekagra_p43 PYTHONPATH=src:tests python -m pytest tests --ignore=tests/e2e --ignore=tests/e2e_c2 -q -rsx
# original e2e
EKAGRA_E2E_PG_ADMIN_URL=postgresql+psycopg://…@127.0.0.1:54329/postgres PYTHONPATH=src:tests python -m pytest tests/e2e -q
# new live-session suite (screenshots with EKAGRA_C2_SHOTS=<dir>)
EKAGRA_E2E_PG_ADMIN_URL=… PYTHONPATH=src:tests python -m pytest tests/e2e_c2 -q
# builder reproducibility
PYTHONPATH=src python tools/research/build_c2_contract_v4.py --check
```
## Results
| Run | Result |
|---|---|
| Full suite | **2230 passed, 12 skipped, 10 xfailed, 0 failed** (210 s) |
| `tests/e2e` | **8 passed** |
| `tests/e2e_c2` | **34 passed** (180 s) |
| V4 builder `--check` | exit 0 |

## New tests (105 in the unit/engine/HTTP suite + 34 live)
| File | Tests | Level | Covers |
|---|---|---|---|
| `test_c2_phase43_o3_sequence.py` | 26 | [T] | O-3: M01 facts, no early method in any prompt, M03–M05 keep it, V3 pinned, only-declared differences |
| `test_c2_phase43_selector.py` | 42 | [T] | registry hashes, defaults, independence, authorization, unknown versions, missing/changed/hash/schema failures for both factors, pin contents, re-pin refusal, tamper/incomplete pin, audit fields, hash-chain tamper detection, audit-write failure |
| `test_c2_phase43_sessions.py` | 15 | [T] real engine + scripted provider | configurations A–D × 20 P2 moves with the global default flipped, V4 P1/P3, frozen bank + reload + second attempt (A–D), no switch after creation, row-in-progress mismatch, direct-assessment pin |
| `test_c2_phase43_security.py` | 22 | [H] HTTP layer | selector off/on, non-development, CSRF, malicious values, invalid artifact, audit failure (503, no session), rollback, existing sessions unaffected, wording of states, internal route auth, learner routes |
| `tests/e2e_c2/test_live_sessions.py` | 34 | [B] live app + Chrome + stub | selector UI, A–D live P2 sessions (pin, Tutor hash, hints, reload, other launches), V4 P3, assessments in 6 variants × 4 configurations, full P3 → PAAS → real freeze, audit chain |
(105 new tests were collected, but the suite total rose by 104 (2126 → 2230); I did not reconcile the one-test difference with the Phase 4.2 figure.)

## Defects found by the tests and fixed
1. Pre-created C2 rows stayed bound to the global default until first use (found by the live run) → pin now rebinds pristine rows immediately.
2. A first draft applied the bank-identity check to non-C2 direct assessments, breaking an existing Master Console test → scoped to C2.
3. Three Phase 4.1/4.2 tests that pinned C2.3-M01 as unchanged were updated for the approved O-3 change (declared, not silent).
Test-rig problems (not product defects): a star-import that re-collected every test; favicon console noise; a Begin-study click race (retry added); wrong assumptions about the P3 composer and unused rows.

## Not tested
Python 3.12; real Tutor/Judge models; real learners; complete live walks of every move/configuration; concurrency; other browsers.
