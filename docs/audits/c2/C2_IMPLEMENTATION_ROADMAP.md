# C2 Implementation Roadmap

*Planning only. Nothing here has been started. Every phase needs explicit approval. Findings referenced are in `C2_ISSUE_REGISTER.md`.*

## Ground rules for every phase
- Production changes stay separate from experimental/verification infrastructure.
- Do not change C1, migrations, schemas, consent/demographics or secrets. Preserve Jinja + plain CSS + vanilla JS; no new framework.
- Do not remove content or change the 3 × 5 move structure; keep C2's own learning objectives.
- **The contract hash is pinned per session.** Any edit to `controlled_c2_contracts.json` or the bank changes it, so: use a new contract/bank version, never edit in place, and update the per-section hash pins deliberately. Existing in-flight sessions keep their pinned contract.
- Each phase ends with the full regression run (scrubbed Python 3.12 env, disposable PostgreSQL, browser journey) and a before/after capture with `evidence/scripts/walk.py`.

## Phase 0 – Decisions and baseline (no code)
**Needs from the owner:** (1) whether `visual_component_cap = 1` per subsection stays (C2-009); (2) which assessment objectives count as U→M evidence (C2-012); (3) approval to extend the verified fixed cases (C2-002); (4) whether P1/P3 learner prompts are in scope (C2-018); (5) whether the C2 contract/bank will be versioned (C2-015).
**Acceptance:** written decisions; frozen baseline captures of all 60 moves and the three sets.

## Phase 1 – Assessment rendering (C2-003, part of C2-014)
- **Content corrections:** none.
- **Frontend:** make the existing assessment rules take effect (link `session.css` or move the rules inline); ensure `white-space: pre-wrap` on the subjective prompt and a readable, monospaced, labelled grid.
- **Tests:** a browser/computed-style test asserting the grid keeps its lines on all three sets and in dark mode; replace the class-name-only test.
- **Acceptance:** subjective prompt shows a 3 × 4 grid and three separate numbered cases; MCQ2 grid is readable at 390 px and in dark theme; also verified for C3/C4 pages (shared classes).
- **Dependencies:** none. **Risk:** low.

## Phase 2 – One grid component and correct per-move facts (C2-001, 002, 006, 007, 008, 009, 019)
- **Visual/frontend:** a data-driven grid (semantic table or CSS grid) with row/column headers, cell roles (data / row-check / column-check / corner), changed-cell and failed-group highlighting, pass/fail colour with text (not colour alone), `aria-label`s; a frame renderer for C2.1 that shows PASS/FAIL and the count of 1s, reusing C1's cell style. Mode-specific states.
- **Facts selection:** key `_selected_facts` by (subsection, pedagogy, move); render both sides of every P3 contrast; remove the M05 alternative from C2.1-M02; conceal answer-bearing data at P2 prompt stage.
- **Content (data, needs Phase 0 approval):** add the contrast facts as verified fixed cases (incorrect row/column/corner values, aligned vs unaligned pairs) and summary visuals for the 14 moves without one.
- **Tests:** per-move visual snapshots for all 60 moves; concealment tests for every P2 prompt stage (C4 already has the pattern); a test that every P3 contrast shows both sides.
- **Acceptance:** each C2.2–C2.4 move shows a labelled grid; no P2 prompt-stage card contains the answer; all 11 P3 contrast moves show both sides; dark and 390 px pass; 0 JS errors; the machine verifier confirms every displayed number against the contract.
- **Dependencies:** Phase 1; Phase 0 decisions (1) and (3). **Risk:** medium (contract change).

## Phase 3 – Pedagogical corrections (C2-004, 010, 021, 018)
- **Pedagogy:** show the received grid without the changed-cell label; highlight failed row and column; reveal the changed cell only after the learner (P2) or the explanation (P1/P3) locates it. Rebalance the seven dense moves between delivery and visual support **without dropping content**. Split the three multi-part P2 questions into a single prompt plus hint.
- **Tests:** concealment test for C2.3-P2-M02/M03; contract-level test that no authored delivery names the changed cell before localization.
- **Acceptance:** in P2 the answer to each guided question is not on screen at prompt stage; the dense moves each introduce at most the ideas listed in their `required_content_refs`; the objective C2.3.O03 is demonstrated by the learner (P2) or by explicit derivation (P1/P3).
- **Dependencies:** Phase 2 (grid with highlight); owner approval of wording changes. **Risk:** medium; changes learner-facing instruction.

## Phase 4 – Tutor/Judge verification (C2-005)
- Extend the Phase 5 deterministic verifier (counts, positions, failed groups) to 2D parity; add a fact check of the learner's reply (as C1 has) and per-move critical checks for the Judge.
- Evaluate **offline** first against a labelled pool of correct, incorrect, partial and omission responses (C1 Phase 5 method) before any live change; real-provider calls only within an agreed budget.
- **Acceptance:** error detection ≥ target and false positives = 0 on the correct pool; no change to six-CONTINUE limits; owner approval before live prompts change.
- **Dependencies:** Phase 5 results; Phase 0 approvals. **Risk:** high (touches prompts).

## Phase 5 – Assessment content and calibration (C2-011, 012, 013)
- **Assessment:** replace the reused items (Set A MCQ1/MCQ2/MCQ3, Set C SUB1 same-column) with parallel items; rebalance the four slots to cover construction, correction and the odd-flip half of C2.1 within the fixed 3 MCQ + 1 subjective format; keep one verified answer per MCQ.
- **Verification:** re-run the recomputation script (`verify_math.py`) on the new bank; independent human review; matched calibration set across A/B/C for the subjective Judge.
- **Acceptance:** zero overlap with teaching examples (script-checked); each objective assessed at least once or explicitly excluded by the owner; calibration agreement reported per set.
- **Dependencies:** Phase 0 decision (2); human reviewer. **Risk:** medium.

## Phase 6 – Regression, metadata and housekeeping (C2-014, 015, 016, 017, 020)
- Tests: a C2 browser journey (all 60 moves + assessment A/B/C) in the existing opt-in E2E suite; retire or redirect the test that validates the unused `controlled_c23.py` loader.
- Metadata: correct the stale `RUNTIME_NOT_IMPLEMENTED` / `NOT_YET_WIRED_TO_RUNTIME` statuses and contract-version references in a **new version** (hash-pin aware); document the real outcome names (`PASSED`, `FAILED`, `REVIEW_HOLD`, `UNRESOLVED`).
- Small UX: a message for a whitespace-only answer; a favicon.
- Optional (owner): the C2.4 wording precision and the odd-parity example.
- **Acceptance:** all prior acceptance tests in CI; the default run still makes no real-provider call.

## Order, effort and parallelism
Phase 1 → Phase 2 → Phase 3 are sequential. Phase 4 and Phase 5 can run in parallel after Phase 0. Phase 6 closes. The smallest, highest-value first step is Phase 1.

## Not in scope of this roadmap
Changing C1; the C3/C4 audits (only the shared assessment CSS in Phase 1 should be re-checked for them); migrations; changing the study's no-mastery-gate design.
