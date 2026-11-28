# C2 Phase 4 — Test Report

Python 3.12 venv; engine tests on in-memory SQLite; a fresh disposable PostgreSQL (127.0.0.1:54329, created for this run, migrated to head `0010` with the repo's own migrations **on that throwaway database only**) for the PostgreSQL-gated tests and the e2e tests; local scripted/stub AI only; no provider; no Docker rebuild. PostgreSQL and its database were stopped and removed afterwards (port closed).

## Totals
| Run | Result |
|---|---|
| Full suite (`tests --ignore=tests/e2e`) with the disposable PostgreSQL | **1951 passed, 12 skipped, 10 xfailed, 0 failed** (Phase 3 baseline: 1821 passed; +123 hint-ladder, +7 assessment alignment) |
| e2e browser tests | **8 passed** |

## By area
| Area | Tests | Result |
|---|---|---|
| Hint ladder: contract/builder, authored-verbatim, answer safety of every level, conclusion-phrase checks, ladder state, one-level-per-turn, hint rules gated by policy, P1/P3 none, doubt none, Judge ground truth, real-engine multi-turn | `test_c2_hint_ladder.py` 123 | pass |
| Answer isolation (18 moves, 2 exceptions, objectives, coordinates) | `test_c2_answer_isolation.py` 270 | pass (unchanged by Phase 4) |
| C2.4-P2-M05 profile p4 (outcomes and five objectives withheld; full evidence after the reply; V3 residual pinned) | in `test_c2_hint_ladder.py` (2) | pass |
| Contract regression: V2/V3 byte pins, versioning, session pins, second attempt | `test_c2_contract_versioning.py` 18; `test_c2_hint_ladder.py` (3) | pass |
| Tutor/Judge prompt contract, V2 and V3 | `test_c2_tutor_judge_context.py` 187; C1 conversation tests | pass |
| Question restoration (4 restored, 16 unchanged) | `test_c2_question_restoration.py` 34 | pass |
| Assessment alignment (bank hash/scoring pinned, coverage, reuse, rubric structure, proposed items verified) | `test_c2_phase4_assessment_alignment.py` 7 | pass |
| Existing assessment/scoring (36 boundary cases, frozen sets, rendering) | `test_c2_c3_fixed_assessment.py`, `test_c1/c4_fixed_assessment.py`, `test_assessment_structured_rendering.py` | pass, unchanged |
| C1 / C3 / C4 regression | whole suite incl. the 135-prompt digest (C2 evaluated under V2) | pass |
| Phase 1 assessment rendering; Phase 2 grid model/rendering/browser | `test_c2_visual_*`, `test_parity_grid_math.py` | pass |
| All 60 C2 moves / persistence / navigation / telemetry | `test_unified_c1_c4_sqlite_runtime.py` (real engine, 3 pedagogies, SQLite **and PostgreSQL**) | pass |

## Skipped (12) and expected failures (10), separately
- **10 skipped:** superseded by C1's own V3 prompt-contract tests (`test_c11_v22_prompt_regressions` etc.), pre-existing.
- **2 skipped:** intentional ("only guided moves have a question stage").
- **0 PostgreSQL-gated skips** in this run (all ran).
- **10 strict xfails** (`test_c2_phase3_pedagogy.py`): V3's hint findings (C2-022). They stay expected failures because V3 is unchanged; V4 addresses the same findings (the ladder tests encode the same intent for V4; the xfails themselves were not re-pointed).

## Not tested (untested categories)
- Real-model Tutor and Judge behaviour: whether hints are faithful to their level, whether a hint turn leaks, whether "unsure" is detected, whether equivalent subjective answers are graded equally.
- Real learners; any learning-outcome claim.
- A browser walk **of a V4 session** (V4 is inactive and changes no template or visual; the earlier V3 walks and 8 e2e tests stand; the new code paths are prompt-only).
- The Docker dev stack (not rebuilt; port 18090 untouched).
- Load/concurrency.

## Known limitations
See the implementation report §7.

## Protected-file verification [V]
HEAD `224e86a`, branch unchanged. The four protected files' combined diff is byte-identical to the baseline recorded at the start of Phase 4 (306 lines, checksum prefix `2cb79585…`); every Master Console file checksum identical; V2 file `c174aee4…` and V3 file `e16748d6…` unchanged; the assessment bank `43c73759…` unchanged; nothing staged; the two pre-existing stashes untouched.
