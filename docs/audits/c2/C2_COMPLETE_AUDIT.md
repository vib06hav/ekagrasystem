# C2 Complete Content, Pedagogical & Visual Audit

*Audit only. No source file, content contract, assessment bank, schema, migration, configuration or secret was modified, and no external AI provider was called. All outputs are new files under `docs/audits/c2/`.*

**Companion documents:** `C2_MOVE_LEVEL_AUDIT.md` (60 moves) · `C2_ISSUE_REGISTER.md` (21 issues) · `C2_IMPLEMENTATION_ROADMAP.md` · `evidence/` (scripts, per-move capture table, screenshots).

Labels used throughout: **[V]** verified directly (code, DOM, DB, machine recomputation) · **[R]** reproduced in the running app · **[I]** inference · **[U]** not testable here · **[A]** assumption.

---

## 1. Overall status

| Area | Status |
|---|---|
| Learning content (teaching + assessment) | **Correct.** 118 independent checks passed, 0 failed. |
| Runtime / progression / persistence | **Sound.** 60/60 moves run end-to-end; no backend, HTTP or JS errors. |
| Assessment scoring | **Correct.** 36/36 boundary cases; shuffled options map correctly. |
| Visual delivery | **Below the C1 standard.** No real grid; P3 contrasts not shown; assessment styles not loaded. |
| Pedagogical delivery | **Mixed.** Design is coherent; C2.3 gives away its own answer; some moves are overloaded. |
| Verification of delivered content | **Weaker than C1.** No fact check of Tutor numbers or learner replies. |

Issue totals: **P0 0 · P1 5 · P2 9 · P3 7.** The recommendation (not a finding) is that C2 should not enter a controlled research pilot until the P1 items are resolved.

## 2. Repository and implementation discovery

- **Branch / tree [V]:** audited in worktree `ekagra-c1-console`, branch `integration/c1-master-console` at `95003a0` (the C1 reliability checkpoint) plus the uncommitted Master Console port. Nothing was committed, reset or merged. The `ekagra-c1-phase4` worktree (Phase 4/5 work) was not touched.
- **Latest C1 reference [V]:** `95003a0` and its Phase 3/4/5 reports. C1's final visual and prompt implementation is used as the standard.
- **Active C2 teaching contract [V]:** `src/solo_harness/studies/controlled_c2_contracts.json`, id `EKAGRAAI_C2_V2`, 60 moves (4 subsections × P1/P2/P3 × 5). Loaded by `runtime/controlled_executor.contract("C2")`, which validates move counts, unique IDs, `-Pn-Mnn` identity and ref coverage.
- **Active assessment bank [V]:** `studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json` (sets A/B/C; 3 MCQ + 1 subjective each), built and frozen by `runtime/fixed_assessment.py`; graded by `runtime/assessment_grading.py`.
- **Prompts [V]:** `runtime/controlled_unified_prompts.py` (generic Tutor/Judge for C2–C4; `_selected_facts` picks facts per move).
- **Rendering [V]:** `templates/partials/session/controlled_c11_visual.html` (unified C2–C4 card), `templates/partials/session_main.html` (assessment), `templates/session.html` (inline styles), `static/css/session.css` (**not linked**, see C2-003).
- **Not active [V]:** `studies/controlled_c23.py` is an alternate loader used only by one test. Contract statuses `RUNTIME_NOT_IMPLEMENTED` / `NOT_YET_WIRED_TO_RUNTIME` are stale (both are live).
- **C1 ↔ C2 dependencies [V]:** C2 shares C1's executor state machine, the passive-visual template file, the Judge/Tutor schemas and the assessment pipeline. C2.1 is written to "reconnect with C1" (C1.4 parity). Master Console launches at C2 for testing.
- **Tests [V]:** 21 test files reference C2; the 19 non-browser ones ran: **461 passed, 6 skipped** (PostgreSQL-only).

## 3. Method

1. Read every move of the active contract and the locked source (`CURRICULUM_SOURCE_LOCKED.md`).
2. Recomputed every fact by machine (`evidence/scripts/verify_math.py`), including brute force over all 12 cells / 66 pairs / single flips.
3. Ran an isolated stack (disposable PostgreSQL, local stub provider, `APP_ENV=development`) and walked **all 60 moves in the real UI** (Playwright/Chrome), capturing the Tutor text, the visual at prompt and complete stage, and screenshots.
4. Tested the assessment as a learner for Sets A, B, C; inspected the DOM and computed styles.
5. Checked refresh, doubts, double-click, navigation, dark theme and a 390 px viewport.
6. Compared prompt construction and rendering with C1's.

**Limits [U]:** the Tutor in the walk-through was a stub, so the *wording the real model would produce* was not audited. The real Judge's grading of subjective answers, and any Tutor factual errors, could not be measured without provider calls.

## 4. Content audit

**Verdict: no incorrect content found.** Highlights (all **[V]**):
- C2.1: `101101` (payload `10110` + even bit `1`, four 1s). One flip at position 3 → `100101` FAIL; two flips (2, 5) → `111111` PASS; three flips (1, 2, 5) → `011111` FAIL; alternative single flip (1) → `001101` FAIL. The "Δ in 1s is −2, 0 or +2" claim is right.
- C2.2: data `101/010`; row bits `0,1`; column bits `1,1,1`; corner `1` derived **both** from the row bits and from the column bits (so the "dual role" claim is true); grid `1010/0101/1111`, all seven groups pass; corruption at R1C2 fails R1 and C2 only.
- C2.3: failed groups R1 and C2 intersect uniquely at R1C2; reversing 1→0 restores the grid. The caveat is true: **72** three-flip patterns also give exactly one failed row and one failed column.
- C2.4: all **66** distinct cell pairs are detected; single parity misses **66/66**; the pairs split 18 same-row / 12 same-column / 36 different (the "exhaustive three cases" claim is right). None of the 66 can be uniquely corrected: every failure pattern is shared by several pairs.
- Locked-source coverage: every `required_content` item maps to a ref in the legend; the C3 boundary wording matches the source.

Per-question answers (the 14 questions in the brief) are covered move by move in `C2_MOVE_LEVEL_AUDIT.md`. Notes that are not errors: C2.4 "does not generally" is weaker than the verified fact (C2-017); the odd-parity statement in C2.1-P1-M04 has no example (C2-017); six moves are dense (C2-010).

## 5. Pedagogical audit

**Structure.** P1 = worked example (`model`), P2 = one guided question per move with fallback and no correctness gate (`guided`), P3 = matched contrast (`compare`). Difficulty rises along the dependency chain *limits → construction → localization → two-error detection*, and no concept appears before it is taught [V from the contract's references].

| Question | Finding |
|---|---|
| Does P1 explain enough? | Yes for single-concept moves; C2.1-M05, C2.2-M04 and C2.4-M05 are dense (C2-010). |
| Does P2 require participation? | The *interface* does (no *Next* until a reply, **[R]**). But in C2.3 the answer is on screen, so participation is hollow (C2-004); in C2.1/C2.2-M04 answer-bearing data is shown (C2-008). |
| Does P3 go beyond P1? | In prose, yes. In the visual, no: 11 contrast moves show one side only (C2-002). |
| Scaffolding fade | No fading is implemented; each pedagogy is constant across the section. Not a defect under the study design. |
| Reaching the next move without understanding | Always possible by design (no mastery gate; Judge reviews *delivery*, not learning). P1/P3 learners are never asked to do anything (C2-018). Understanding is measured only by the assessment. |
| Unnecessary blocking | **[U]** The generic C2 Judge has no per-move checks, so it is less likely to over-block than C1 but more likely to pass a thin delivery. Not measurable offline. |

## 6. Visual and UX audit

All C2 visuals come from one passive card (`unified-check-visual`). **[R]** Findings:
- **Grids** are inline strings, not 3×4 grids; no row/column labels, cell roles, highlight or colour semantics (C2-001). C2.4 shows no grid.
- **Contrast** moves show one side only (C2-002).
- **C2.1** shows frames but never PASS/FAIL or counts (C2-006) and previews M05's alternative (C2-007).
- **Prompt-stage** visuals in P2 leak the changed cell or the result data (C2-004, C2-008).
- **14 moves** have no visual of their own (C2-009).
- **Typography** mixes small monospace and large body text in one card; the caption is generic (C2-019).
- **Dark theme** is readable; **mobile (390 px)** has no horizontal overflow; no JS errors.
- **Interaction** passed: reload at every stage keeps state; a doubt gets a reply; double-click *Next* adds one message; locked/skipped sections are inert. Not applicable here: interactive matrices (C2 visuals are passive by design).

## 7. Assessment audit

- **Structure [V]:** 3 MCQ + 1 subjective per set; sets A/B/C; options shuffled per learner and re-mapped privately; the key is kept out of the page (asserted by `test_c2_c3_fixed_assessment`; the radio values on the page are the shuffled display IDs **[R]**).
- **Answer keys and oracles [V]:** all 9 MCQs and all 9 subjective case outcomes recomputed and correct; each MCQ2 has a unique flipped cell; exactly one option matches the computed answer.
- **Pass rule [V]:** the *active* rule is `MCQ ≥ 2 and subjective ≥ 1` (`assessment_grading.evaluate_f1_response`), the same as the previously intended rule. A `null` subjective score raises `REVIEW_REQUIRED` and is never stored as zero or as a failure.
- **Outcome names:** ACHIEVED / NOT_ACHIEVED / UNCERTAIN **do not exist** in the code; the active outcomes are `PASSED`, `FAILED`, `REVIEW_HOLD`, `UNRESOLVED` (C2-015).
- **Boundary cases [V]:** 36/36 (4 MCQ counts × 3 subjective scores × 3 sets).
- **End to end [R]:** submitting a correct set passes on all three sets; the stub Judge was used for the subjective score.
- **Defects:** rendering (C2-003), reused teaching examples (C2-011), objective coverage gaps (C2-012), unvalidated calibration (C2-013).
- **Difficulty / fairness:** the sets are parallel in form; Set A contains recall-able items; Set C's same-row case includes a check-bit cell. Equivalence is unestablished (the bank says so too).

## 8. Runtime and technical audit

| Check | Result |
|---|---|
| Contract loading / move order / duplicates | OK (60 unique IDs; M01–M05 in every cell) |
| Rendering failures, JS errors, backend errors | None. One console 404 = `/favicon.ico` (shared with C1) |
| State persistence / refresh | OK at question, after answer, after approval |
| Navigation | OK; skipped/locked sections are inert |
| Assessment submission → progression | OK for all three sets |
| Existing tests | 461 passed, 6 skipped (need PostgreSQL URL) |
| Migrations | Not run; the audit stack applied the existing 0001–0010 to a throwaway database only |
| Provider / credits | None used (local stub only) |
| **Not testable** | Real Tutor wording, real Judge behaviour, PostgreSQL-only tests |

## 9. Comparison with C1

| Dimension | C1 (final) | C2 (current) |
|---|---|---|
| Content correctness | Verified | **Verified** (118 checks) |
| Instructional progression | Coherent | Coherent; C2.3 reveals its own answer |
| Visuals | Labelled position cards, per-mode components | One text card; no grid |
| Contrast visuals (P3) | Show both cases | One side only in 11 moves |
| Tutor hardening | Deterministic fact check of learner replies; critical checks in Judge | **None** |
| Judge | Move-specific critical checks | Generic `completion_evidence` only |
| Conversation context / tutoring continuity | Present (flag) | Not applied to C2 [V: C1-only code] |
| Tests | C1 browser journey + safety + Judge repair limit | Contract + assessment tests; no visual/concealment tests |
| Assessment | Sets verified | Sets verified; rendering defect; reused examples |
| Reliability | Repair-limit pause (C1 MOVE_REVIEW) | C1-only [V] |
| Accessibility | Cells with labels | No row/column semantics |

C2 should not copy C1's *instructional* design; the shortfall is in the delivery layer (visuals, verification, tests), where C2 should reach C1's level with its own grid-specific representation.

## 10. Recommended order

1. **C2-003** assessment CSS (small, shared with C3/C4).
2. **C2-001/002/006/007/008/009** one grid component with per-move, per-pedagogy facts.
3. **C2-004** stop revealing the changed cell.
4. **C2-005** verification and Judge hardening (offline evaluation first).
5. **C2-011/012/013** assessment items and calibration (needs human review).
6. **C2-014/015** tests and metadata (version-controlled contract change).

Details, dependencies and acceptance criteria are in `C2_IMPLEMENTATION_ROADMAP.md`. **No implementation has been started; waiting for explicit approval.**
