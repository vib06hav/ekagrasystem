# C2 Phase 3 — Test Report

*All results are from this branch with the final code (HEAD `3a3da19` plus the uncommitted Phase 3 work). Scrubbed environment (`env -i`), Python 3.12. No provider, migration or environment change. The browser runs used the local stub provider and a disposable PostgreSQL database, both shut down afterwards.*

## 1. Headline

| Suite | Result |
|---|---|
| Full non-browser suite (SQLite) | **1407 passed · 36 skipped · 20 xfailed · 0 failed** (Phase 2 ended at 1250 passed; **+157 passed, +20 strict expected-failures**) |
| Existing browser tests (C1 journey, smoke, safety; disposable PG) | **8 passed** |
| Real-app walk, changed visuals: P1, P2, P3 light + P1, P3 mobile 390 px | **100 move-views, 100 with a figure, 0 layout problems, 0 console or page errors** |
| Automated browser layout tests (desktop, 390 px, 360 px; light, dark) | **7 passed** (inside the 1407) |

**Skipped, exactly [V]:** 24 PostgreSQL-gated (`EKAGRA_STAGE3_DATABASE_URL` not set) · 10 superseded by V3 prompt tests (pre-existing and intentional) · 2 intentional (a P2-only "question stage" check run for P1 and P3).
**Correction to my Phase 2 report:** it described 34 of the skips as "PostgreSQL-only"; the true split is 24 + 10 as above.
**xfailed = 20, all strict:** they are *findings*, not defects in the tests. Each states a desired end state and will fail the build (XPASS) when the approved change lands, forcing the marker's removal.

Commands:
```
env -i … PYTHONPATH=src:tests python -m pytest -p no:cacheprovider tests --ignore=tests/e2e
env -i … EKAGRA_E2E_PG_ADMIN_URL=postgresql+psycopg://…@127.0.0.1:54329/postgres python -m pytest tests/e2e
python docs/audits/c2/phase2/evidence/scripts/walk_real_app_layout.py <P1|P2|P3> <light|mobile> <outdir>
```

## 2. Content verification

| Check | Result |
|---|---|
| Parity arithmetic (Phase 2 module, unchanged): 27 tests incl. all 66 pairs detected / 0 uniquely correctable, all 12 single flips located | pass |
| Every displayed value and check in all 60 moves × 2 stages follows from the arithmetic (120 cases) | pass |
| Refactored builder is behaviour-preserving: the five affected notes are byte-identical to their Phase 2 text; all 357 Phase 2 tests passed unchanged | pass |
| Notes and steps are **generated** from the computed checks, not typed (corner steps assert "row-parity bits are 0, 1 (1 one)", "column-parity bits are 1, 1, 1 (3 ones)", "1111, 4 ones", "011, 2 ones") | pass |
| Proposed C2-004 example on a **copy** of the contract: 1010/0111/1111, failed R2 and C3, unique intersection R2C3, correction restores the valid grid, no failed group shared with the C2.2 example, not among the C2.4 cases | pass |
| Offline fact checker on the proposed C2.3 text | no wrong claim |
| No premature answers at question stages: 20 P2 moves × persisted/stored models, markup, and live DOM | pass |
| No duplicated-example leakage **today** | **fails by design**: the C2.2/C2.3 example is identical (recorded as a strict expected-failure; passes only after approved change) |
| Missing prerequisites / contradictions | none found in the arithmetic; two *conceptual* order issues are findings (C2.3-P2-M05, C2.4-P2-M05) |

## 3. Pedagogical tests (`test_c2_phase3_pedagogy.py`: 12 passed + 20 xfailed)

**Passing (protect the research design):**
- Contract id and sha256 are pinned (`EKAGRAAI_CONTROLLED_C2_V2`, `11f96f6c…`): any content edit is now a deliberate versioned decision.
- 60 moves; IDs `M01–M05` in every cell; policies exactly P1 `model`, P2 `guided`, P3 `compare`.
- Every P2 move has exactly one `Ask`, a hint and a fallback/follow-through, and "continue regardless" (no correctness gate).
- Every curriculum objective is covered by every pedagogy.
- Readiness for the C2-004 change (two tests, against a contract copy): the proposed example is independent and mathematically valid; visuals follow each subsection's own case.
- The real contract still holds the original example (approval gate honoured).
- Inventories pinned to today's facts: question-stage exposure (13 of 20 P2 moves; 4 in C2.3), the hints that state their own answer (10 of 20), and the authored question text that never reaches the Tutor (4 moves).
- Each P2 move has exactly one hint level (no ladder).
- The real prompt builder's C2.3 question-stage context contains the answer today.

**Strict expected-failures (20), grouped:**
| Target | Count | Blocked on |
|---|---|---|
| C2.3 example independent of C2.2 | 1 | contract change (C2-004) |
| C2.3 question-stage Tutor prompt has no answer | 3 | prompt-context change (Tier 2) |
| C2.3-P2-M03/M04 authored requirements name no cell | 2 | contract change |
| A hint does not state its own answer | 10 | contract change (C2-022) |
| The Tutor receives the whole authored question | 4 | prompt-content change (C2-025) |

## 4. Tutor / Judge stub tests (`test_c2_tutor_judge_context.py`: 127 passed) — no model, no provider

- For all **60** moves: the prompt's facts equal the pinned move-scoped facts; the source hash matches; `no_mastery_gate` and `no_later_move_content` are set; the authored script never appears in the Tutor or Judge prompt; the Judge prompt carries "no mastery or assessment gate".
- For all **20** P2 moves: the question is the single authored question; the first turn is flagged as a question turn; it is **not** after the learner replies. **40** P1/P3 moves have no question turn.
- The Tutor rules forbid revealing the answer, forbid gating, and require explanation after a wrong or unsure reply.
- **Finding verified:** the C2.3 question-stage context contains the answer (M02/M03: the cell; M04: the correction, corrected grid, and the cell via the authored requirement).
- Judge and Tutor schemas unchanged; the Judge cannot express mastery.
- **Feedback / partial-credit handling.** With the scripted LLM and the real engine, a full P2 study through all four sections advances at every guided move for four different replies (wrong "I do not know", off-topic "Row 9 and column 9 fail", the right cell, and "?"). This shows correctness does not gate progression; it does **not** show that the feedback a real model gives is good **[U]**.
- **Not tested [U]:** real-model feedback quality, partial-credit judgement of free text, handling of equivalent wording, false rejection. These need a provider and were not authorised.

## 5. Offline fact checker (`test_c2_fact_check.py`: 7 passed; `evidence/scripts/measure_fact_checker.py`)

| Measure | Result |
|---|---|
| False positives on **150** authored scripts and visual notes | **0** (after fixing a real bug found by this measurement: "row 101" was read as a row number) |
| Corrupted claims it could attribute that were detected | counts **8/8** · cells **6/6** · failed-group claims **14/14** (scripts); 30/30 including visual notes |
| Corrupted claims it could not attribute (skipped, reported) | 4 in the scripts |
| Moves with at least one checkable claim | **27 of 60** (24 scripts; 29 notes) |
| Dormant | a test proves no live module imports it |

## 6. Rendering and layout regression

- Phase 2 suites: model **210** passed (was 200), rendering **145** (was 144), journey 13 + 2 intentional skips, layout browser 7. Only the assertions about the intentionally changed behaviour were updated (version string v2; the corner derivation is now a structured steps panel).
- New markup tests: the steps panel (3 numbered steps, "Why the corner is 1"), the ≠ badge with screen-reader text and legend, and no steps before a P2 reply.
- **Real app** (stub provider): the steps appear in C2.2-P1-M04 and after the reply in C2.2-P2-M04 (not at the prompt stage); C2.1-P1-M05's "Putting it together" names positions 3 and 1; C2.2-P3-M04 shows ≠ and the flag; the C2.3 P2 question stages carry **no** answer flags; every P2 move upgrades from prompt to complete.

## 7. Regression

| Area | Evidence |
|---|---|
| All 60 moves, all four subsections | model/rendering/journey suites; real-app walks |
| Phase 1 assessment styling | `test_assessment_structured_rendering.py` (9) and `test_c2_c3_fixed_assessment.py` pass inside the 1407 |
| Phase 2 shared grid | the suites above |
| C1 unchanged | e2e 8/8; no C1 file touched; the visual gate is identical for all 127 non-C2 moves (Phase 2 test) |
| C3 / C4 unchanged | visual and assessment tests pass; no C3/C4 file touched |
| Navigation, refresh, persistence | real-app walks advance 100 move-views; journey tests persist and reproject |
| Existing scoring | grading and boundary tests pass |
| Telemetry logging | trace shape changes are additive only; `pilot_visual` records v2; v1 records still render |
| Master Console | `test_master_console.py` passes inside the 1407 |

## 8. Known limitations of this testing
- No real model, learners, screen reader, or PostgreSQL-gated test was run.
- The ≠/steps benefits for learners are untested **[U]**.
- The hint rubric is a documented heuristic regex per move; the 10-of-20 count depends on it.
- Density metrics are text proxies, not measured cognitive load.
- The three Phase 3 `xfail` families are findings awaiting approval; a green suite does **not** mean those issues are fixed.

## 9. Protected files
Recorded before and rechecked after: HEAD `3a3da19`, the combined diff of `config.py`, `engine.py`, `session.html`, `web.py` (checksum `2cb79585…`, 306 lines) and every Master Console file checksum: **byte-identical**. Nothing staged; two older stashes untouched.
