# C2 Phase 4.1 — Test Report

Python 3.12 venv. Engine tests on in-memory SQLite and, for the PostgreSQL-gated tests, a **fresh disposable PostgreSQL** (127.0.0.1:54329) created for this run and migrated to head `0010` with the repo's own migrations **on that throwaway database only**; e2e tests use their own disposable databases. Local scripted/stub AI only; no provider call; no Docker rebuild. PostgreSQL was stopped and its data removed afterwards (port verified closed). The Docker dev site on 18090 was not touched.

## Totals (final content)
| Run | Result |
|---|---|
| Full suite (`tests --ignore=tests/e2e`) with the PostgreSQL-gated tests running | **2032 passed, 12 skipped, 10 xfailed, 0 failed** (Phase 4 baseline 1951: +69 corrections, +14 bank candidate, −2 hint-ladder after de-duplication) |
| e2e browser tests | **8 passed** (one earlier e2e run showed 1 failure while I was editing the V4 contract file at the same time; re-running on the final files twice gave 8/8. I attribute it to that overlap, **[J]**, not to a defect, but I did not reproduce the failure) |

## By requested area
| Area | Tests | Result |
|---|---|---|
| Hint leakage; all 44 hint content checks (authored verbatim, withheld set, no answer value/coordinate/bit string, no fallback reuse, conclusion phrases for the 10 answer-giving moves incl. the revised C2.3/C2.4-M05, ladder state, one level per turn, policy gating, Judge ground truth, real-engine multi-turn) | `test_c2_hint_ladder.py` 121 | pass |
| C2-026 / C2-029 regression: exact cases for 12 moves; no 001101 in any C2.1 M01–M04 Tutor/Judge prompt, authored text or visual; V3 defect pinned; generic "no case before it is shown" guard for C2.1 and C2.4 in all pedagogies | `test_c2_phase41_corrections.py` | pass |
| Three dense moves: mathematics kept (V3 and V4 text), ordered, no longer sentences, same objectives, no added interaction/move; template rendering (real Jinja, strict) incl. stage behaviour | same file | pass |
| Prerequisite sequencing: demonstration earlier than M05 in every pedagogy; fact/visual/judge presence and P2 question-turn absence; C2.3 assumption sentence in M03 only; reframed questions single and answer-free | same file | pass |
| Assessment bank candidate: inert, reproducible, equal scoring/SUB1, MCQ1/2/3 mathematics for 3 sets, no teaching reuse, parallel profile, coverage | `test_c2_assessment_bank_v2_candidate.py` 14; `test_c2_phase4_assessment_alignment.py` 7 | pass |
| All 60 moves: build prompts and visuals for V2, V3, V4 at both stages | `test_c2_phase41_corrections.py` (3 parametrised) | pass |
| Real engine plays all 20 C2 moves under V4 for P1, P2, P3 (contract recorded, only P2 has a hint policy) | same file (3) | pass |
| V2/V3 compatibility: byte pins, versioning, second attempt, isolation (18 moves) | `test_c2_contract_versioning.py` 18; `test_c2_answer_isolation.py` 270; `test_c2_tutor_judge_context.py` 187; `test_c2_question_restoration.py` 34 | pass, unchanged |
| C1 / C3 / C4 regression; Phase 1 assessment rendering; Phase 2 grid | whole suite (incl. the 135-prompt digest with C2 under V2) | pass |

## Skipped and expected failures, separately
- **10 skipped:** superseded by C1's own V3 prompt-contract tests (pre-existing). **2 skipped:** intentional ("only guided moves have a question stage"). **0** PostgreSQL-gated skips in this run.
- **10 strict xfails** (`test_c2_phase3_pedagogy.py`): V3's hint findings; they stay expected failures because V3 is unchanged. The V4 ladder tests encode the same intent for V4.

## Not tested
Real Tutor/Judge behaviour (hint faithfulness, hint-turn leakage, delivery of the demonstrations, equivalent-answer grading); real learners and any learning claim; a **browser walk of a V4 session** (V4 is inactive; the V4 visual changes are covered at the view-model and Jinja-markup level, but I did not look at them in a browser); C2-029's possible extension to C2.2/C2.3 P3 facts (not audited); the assessment candidate through the real validator/loader/renderer (it is deliberately not loadable); load/concurrency.

## Protected-file verification [V]
Branch/HEAD `224e86a` unchanged. The four protected files' combined diff is byte-identical to the baseline taken at the start of this phase (306 lines); every Master Console file checksum identical. V2 `c174aee4…`, V3 `e16748d6…`, active bank `43c73759…` unchanged. Nothing staged; the two pre-existing stashes untouched. V4 (`61af0187…`) and the candidate bank (`cd6a5ec5…`) are new, untracked files.
