# C2 Phase 3 — Final Test Report (approved changes)

*Python 3.12 venv, SQLite in-memory for engine tests, disposable PostgreSQL (127.0.0.1:54329) for the 8 existing browser tests only; no real AI provider; no migration; no Docker rebuild. All test infrastructure was stopped afterwards (ports 8790 and 54329 verified closed).*

## Totals
| Run | Result |
|---|---|
| Full non-browser suite (`tests --ignore=tests/e2e`) | **1764 passed, 36 skipped, 10 xfailed, 0 failed** |
| Existing e2e browser tests (PostgreSQL) | **8 passed** |
| Real-app Playwright walks (P1, P2, P3 light; P2 mobile): 20 moves each, figure on every move | **0 layout problems, 0 console errors, 0 page errors** |

## By area (A–F)
| Area | Tests | Result |
|---|---|---|
| A. Contract (V2 pinned, V3 generated/pinned, ids, hashes, structure, allow-list diff) | `test_c2_contract_versioning.py` 18; `test_c2_phase3_pedagogy.py` 17 | pass |
| B. Mathematics (R2C3, uniqueness, correction, no overlap with C2.2/C2.4, 66 two-flip pairs) | `test_parity_grid_math.py` 27; `test_c2_visual_model.py` 212; `test_c2_fact_check.py` 8 | pass |
| C. Tutor isolation, all 18 affected moves (+2 unaffected controls), serialized payloads, real-engine prompts | `test_c2_answer_isolation.py` 237; `test_c2_tutor_judge_context.py` 187 | pass |
| D. Judge keeps ground truth (20 P2 moves, V2 and V3) | included in the two files above | pass |
| E. Question restoration (4 restored, 16 unchanged, V2/C3/C4 unchanged, reaches stored message and rendered markup) | `test_c2_question_restoration.py` 34 | pass |
| F. Regression: C1/C3/C4, Phase 1 assessment rendering, Phase 2 grid, persistence, navigation, telemetry | full suite; `test_c2_visual_rendering.py` 145; `test_c2_visual_journey.py` 13 (+1 skip); `test_c2_visual_layout_browser.py` 7 | pass |

Live-app confirmations (from the walks): new sessions bind to V3 (16 progress rows, 120 Tutor traces, hash `e81e7e6a…`); C2.3 shows R2C3; the C2.3 question stage shows no located/changed marker, which appears only after the reply; C2.2 still shows R1C2; the ≠ legend reads "(not equal to)".

## Skipped / expected-failure tests, reported separately
- **36 skipped:** 24 PostgreSQL-gated (not run in this suite; the 8 e2e tests ran separately against PostgreSQL); 10 superseded by V3 (checks of V2-only values); 2 intentional. *(Same breakdown as the corrected Phase 2 statement.)*
- **10 strict xfails** (`test_c2_phase3_pedagogy.py`): hint findings (C2-022: authored hints that state their answer, etc.), **not part of the approved changes**; they stay documented targets.
- Not tested: PostgreSQL versions of the engine/versioning tests; any real model behaviour; Docker dev stack.

## Protected-file verification [V]
HEAD `3a3da19`, branch unchanged; combined diff of `config.py`, `engine.py`, `session.html`, `web.py` byte-identical to baseline (306 lines, checksum `2cb79585…`); all Master Console file checksums identical; V2 contract file `c174aee4…` and C2 assessment bank `43c73759…` unchanged; nothing staged by me; two pre-existing stashes untouched.

## Findings made by the tests during this phase (all fixed)
1. Real answer leak: objective C2.4.O03 repeated the answer verbatim → withheld on the question turn.
2. Second-attempt session would silently switch to V3 → per-session pin (negative control proves necessity).
3. Lazily computed fixed-case instance used the active, not bound, contract → now bound version.
4. Over-broad C2.4 isolation paths → table made exact per move (guard test).
5. Fact-checker mis-parsed "row 101" → fixed; 0 false positives on 150 texts.

---
# Final sign-off run (supersedes the totals above)
After the final payload audit (see `C2_FINAL_TUTOR_PAYLOAD_AUDIT.md`) the isolation module gained an objective-withholding table and wording-only protection for C2.1-P2-M05; `test_c2_answer_isolation.py` grew from 237 to 270 tests.

| Run | Result |
|---|---|
| Full suite with a **disposable, freshly migrated PostgreSQL** (`EKAGRA_STAGE3_DATABASE_URL`) | **1821 passed, 12 skipped, 10 xfailed, 0 failed** |
| e2e browser tests (own disposable PostgreSQL) | **8 passed** |
| PostgreSQL-gated tests that now ran | `test_controlled_c11_pilot_contract`, `test_unified_c1_c4_sqlite_runtime` (PG lifecycle ×3), `test_v051_conversation_judge`, `test_v051_subsection_lifecycle`, plus all C2 versioning / isolation / restoration tests: 359 passed in the targeted run |

**The database:** a throwaway database on a local PostgreSQL instance created from scratch for this run (not the production or development database). Alembic was applied **to that throwaway database only**, to give the gated tests their schema (head `0010_v051_conversation_judge`); no migration was run anywhere else and none was added. The instance and database were removed/stopped afterwards. Docker was not rebuilt; the AI was a local stub or scripted; no provider was called.

**Skips, separately (12):**
- 10 — `test_c11_v22_prompt_regressions` etc.: superseded by **C1's** V3 all-52-move prompt contract tests (a C1 prompt generation, unrelated to the C2 contract V3; this wording was ambiguous in my earlier report).
- 2 — `test_c2_visual_journey`: "only guided moves have a question stage" (intentional).
- The earlier 24 PostgreSQL-gated skips **no longer skip** in this run.

**10 strict xfails:** C2-022 hint findings, not part of the approved changes.

**Untested categories:** real-model (Tutor/Judge) behaviour; the Docker dev stack; the browser walks were **not re-run** after the final prompt-only change (it touches no template or visual; the earlier walks and 8 e2e tests stand); load/concurrency; PostgreSQL with a pre-existing V2 production-like dataset (the in-flight V2 session test used SQLite and, in the targeted run, PostgreSQL via the same test file).
