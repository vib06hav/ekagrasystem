# C2 Phase 4.2 — Test Report

## Environment (reproducible)
Python 3.11 venv (dependencies exactly as in `pyproject.toml`, dev extras included); Chrome 158 via Playwright for browser tests. PostgreSQL: a **fresh disposable server** (initdb in the session scratchpad, 127.0.0.1:54329, database `ekagra_p42`), migrated to head `0010_v051_conversation_judge` with the repo's alembic migrations run from a temp working directory containing only symlinks to `alembic.ini` and `migrations/` and a minimal environment (`DATABASE_URL`, `STUDY_DIR`), so no `.env` could be read. The e2e harness created and dropped its own `ekagra_e2e_*` databases on the same server. The server was stopped and its data directory deleted afterwards (port 54329 verified closed). No existing database, no provider, no Docker rebuild, port 18090 untouched.

## Commands
```
# full suite, PostgreSQL-gated tests enabled
EKAGRA_STAGE3_DATABASE_URL=postgresql+psycopg://…@127.0.0.1:54329/ekagra_p42 PYTHONPATH=src:tests python -m pytest tests --ignore=tests/e2e -q -rsx
# e2e browser tests (disposable server)
EKAGRA_E2E_PG_ADMIN_URL=postgresql+psycopg://…@127.0.0.1:54329/postgres PYTHONPATH=src:tests python -m pytest tests/e2e -q -rs
# Phase 4.2 browser checks + screenshots
PYTHONPATH=src:tests python tools/research/capture_c2_phase42_screens.py
# independent assessment verification / C2-029 audit / builder check
python tools/research/verify_c2_bank_v2.py ; PYTHONPATH=src python tools/research/audit_c2_cross_move_facts.py --version V4 ; PYTHONPATH=src python tools/research/build_c2_contract_v4.py --check
```
## Results
| Run | Result |
|---|---|
| Baseline before any edit, no PostgreSQL | 2008 passed, 36 skipped, 10 xfailed, 0 failed |
| **Final full suite, PostgreSQL-gated tests running** | **2126 passed, 12 skipped, 10 xfailed, 0 failed** (176 s) |
| e2e browser tests | **8 passed** |
| New Phase 4.2 tests | 94 (hints/C2-029: 26; assessment bank: 42; browser: 26) — included in the 2126 (2032 in Phase 4.1 + 94) |
| `verify_c2_bank_v2.py` | 0 failures |
| `audit_c2_cross_move_facts.py --version V4` | 0 foreign-evidence moves of 60 |
Skipped (12): 10 superseded by C1's own V3 prompt-contract tests, 2 intentional ("only guided moves have a question stage"); **0 PostgreSQL skips**. Expected failures (10): the strict xfails in `test_c2_phase3_pedagogy.py` that encode V3's hint findings; they stay xfail because V3 is unchanged. **Unexpected failures: none.** One intermediate run failed a Phase 4.1 test that asserted the candidate was referenced nowhere; that was the intended supersession (see the integrity report §4).

## By area
| Area | Tests | Result |
|---|---|---|
| Hint ladder, leakage, answer isolation (existing) | `test_c2_hint_ladder.py` (121), `test_c2_answer_isolation.py` (270) | pass, re-run after the wording change |
| Hint final content (new) | exact wording, 44/20 shape, 10 authored verbatim vs V3, P1/P3 none, grading, no coordinates, no conclusions | pass |
| C2-029 (new) | all 60 moves 0 foreign; V3 pinned; C2.3-P2-M02 fix; scope; 10 P3 selections; P3 non-interactive | pass |
| Validator/loader (new) | accepts candidate; v1 validator rejects it; v1 bank is not a v2 bank; 22 malformed-bank mutations rejected; unknown/foreign versions; pin enforced | pass |
| Metadata/versioning (new) | identity fields for both banks; distinguishable; independent of contract; historical snapshot unaffected; shuffling preserves correctness (25×3×2); public snapshot leak-free; SUB1 byte-identical | pass |
| Rendering (new) | markup (Jinja), CSS rules, escaping, original C2 renders without option grids; existing `test_assessment_structured_rendering.py` | pass |
| Browser (new) | see browser report | 26 pass |
| Contract versioning, tutor/judge context, question restoration, C1/C3/C4, Master Console, research export | existing | pass |
## Not tested
Real Tutor/Judge/model behaviour; real learners; a live V4 session or V2-bank session in a running app; Python 3.12 specifically; browsers other than Chrome; load/concurrency.
