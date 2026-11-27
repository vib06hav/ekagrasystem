# C2 Issue Register

*Audit only – no source files were modified.* Severity follows the brief: **P0** incorrect learning content / broken progression / serious data-or-state issue; **P1** major pedagogical or visual defect; **P2** quality/usability; **P3** minor polish.

**Totals: P0 = 0 · P1 = 5 · P2 = 9 · P3 = 7 · all = 21.**

"Evidence" is labelled **[V]** verified directly (code, DOM, DB, or machine recomputation), **[R]** reproduced in the running app, **[I]** inference, or **[U]** not testable here (no provider calls).

> **Why P0 = 0.** Every number and claim in the 60 authored moves and all three assessment sets was recomputed (118 checks) and is correct. All 60 moves load, render, persist across refresh, handle doubts and advance without a backend or JavaScript error. Scoring behaved correctly on 36 of 36 boundary cases. The defects are in the *delivery layer*, not in the science.

---

## P1 – High

### C2-001 · No real 2D grid is ever drawn
- **File / moves:** `src/solo_harness/templates/partials/session/controlled_c11_visual.html` (unified C2–C4 "science card", ~lines 96–312); every C2.2, C2.3 and C2.4 move that has a visual (and C2.1, which is also text-only).
- **Description:** `parity_grid` is rendered by a generic card. A grid becomes inline strings (`1010 0101 1111`) separated by spaces on one line; C2.4 shows no grid at all, only lists of cell names and outcomes. There are no rows, columns, row/column labels, cell roles (data / row-check / column-check / corner), changed-cell highlighting, or pass/fail colouring. The `visual.mode` is used only for the caption.
- **Evidence:** **[R]** `evidence/screenshots/02`, `03`, `04`; **[V]** the template reads `facts.*_grid` into `<code>` tags; none of `c11-bit-cell`-style cells are used for C2.
- **Impact:** C2's whole point is two-dimensional structure (row/column intersection, corner role, positional relationships). The learner must mentally re-shape 12 digits into 3×4 and track rows/columns from prose. This breaks the brief's own test ("understand each visualization without interpreting excessive explanatory text") and falls well below C1's labelled position cards (`01_C1_reference_visual.png`).
- **Recommended resolution:** a data-driven grid renderer (semantic table or CSS grid) with row/column headers, role styling, changed-cell and failed-group highlighting, and mode-specific states; reuse C1's cell look. Keep it passive and server-owned. No new framework.
- **Dependencies:** C2-002, C2-006, C2-007, C2-008, C2-009, C2-019 are solved in the same component. Fixing the assessment CSS (C2-003) first avoids two styling systems.

### C2-002 · The contrast moves in P3 do not show the contrast
- **File / moves:** `controlled_unified_prompts._selected_facts` (selection keyed by move *index*, not pedagogy or mode); template ignores `visual.mode`. Affected (11): C2.1-P3-M02, C2.2-P3-M01, M02, M03, M04, C2.3-P3-M01, M03, M04, C2.4-P3-M01, M02, M03.
- **Description:** P3's purpose is matched contrast, but the card shows one side. Examples: `single_vs_double` (C2.1-P3-M02) shows two *one*-flip frames and no two-flip frame; `same_row_vs_same_column` shows only "Same row"; `row_parity_contrast` and `corner_contrast` show only the correct bits, never the incorrect alternatives (1011, 0100, corner 0); `intact_vs_corrupted` shows only the intact grid.
- **Evidence:** **[R]** per-move captures in `evidence/visual_table.json`; **[V]** selection table in `_selected_facts`; screenshot `05`.
- **Impact:** P3 learners get the contrast only from Tutor prose, so P3 loses the visual advantage it is designed around. This is a threat to treatment validity across pedagogies, not just polish.
- **Recommended resolution:** select facts by (subsection, pedagogy, move), render both sides side by side, and add the contrast facts (incorrect row/column/corner values, same-row vs same-column pair) to the verified fixed cases. Content stays unchanged.
- **Dependencies:** C2-001; contract hash changes if fixed cases are extended (see C2-015 and the roadmap).

### C2-003 · Assessment styles are not loaded: the subjective grid collapses into one sentence
- **File:** `src/solo_harness/templates/session.html` (no link to `static/css/session.css`; no `assessment-*` rules inline); `static/css/session.css` lines ~119–123; `templates/partials/session_main.html:141`.
- **Description:** the rules for `.assessment-subjective-prompt` (`white-space:pre-wrap`), `.assessment-bit-grid` (monospace, `pre`) and `.assessment-notation` exist only in `session.css`, which no template loads. In the live page the prompt computes `white-space: normal`, so the 3×4 grid prints as `…rightmost column: 1 0 1 0 0 1 1 0 1 1 0 0 Consider three independent cases… 1. Same row… 2. Same column…`. The MCQ2 grid is a tiny unstyled `<pre>`.
- **Evidence:** **[R]** screenshots `07`, `08`; **[V]** DOM probe (`white-space: normal`, raw text contains `\n`); **[V]** class counts: `assessment-subjective-prompt` appears 0× in `session.html`, 1× in `session.css`.
- **Impact:** the only subjective item (and the grid in MCQ2) is hard to read on every set. The grid values are not needed to answer the two-flip case analysis, so the item remains answerable, but presentation noise lands on the pass gate (2 MCQ + subjective ≥ 1). Almost certainly also affects C3/C4 assessments that use the same classes (not verified live).
- **Recommended resolution:** load the stylesheet (or move the rules inline), and add a test that asserts computed styling, not class names.
- **Dependencies:** none. Smallest, highest-value fix.

### C2-004 · C2.3 hands the learner the answer to the localization question
- **File / moves:** C2.3-P1-M02/M03 (the delivery names R1C2 as the flipped cell before the intersection is taught); C2.3-P2-M02 and M03 (prompt-stage visual shows `Example change: R1C2`); C2.3-P3-M01–M03.
- **Description:** the receiver is supposed not to know the position. The card prints "Example change: R1C2" in every stage, including the P2 *prompt* stage. P2-M03 asks "Which cell lies at the intersection of failed row 1 and failed column 2?" while the answer is on screen.
- **Evidence:** **[R]** screenshot `06`; prompt-stage text `Received grid | 1110 0101 1111 Example change: R1C2`.
- **Impact:** objective C2.3.O03 (locate by intersection) is never actually demonstrated or practised by the learner, in any pedagogy; the P2 guided question has no real reasoning content.
- **Recommended resolution:** show the received grid without the changed-cell label; highlight failed row/column; reveal the changed cell only after the learner (P2) or the explanation (P1/P3) locates it.
- **Dependencies:** C2-001.

### C2-005 · C2 has none of C1's Tutor/Judge hardening (risk, not an observed failure)
- **File:** `runtime/controlled_unified_prompts.py` (`tutor_prompt`, `judge_prompt`) vs `runtime/v051_conversation.py` (C1).
- **Description:** (a) `tutor_prompt` accepts `verified_learner_reply` but never puts it in the prompt; C1 supplies a deterministic `verified_learner_reply_fact_check`. (b) The C2 Judge sees only a generic `completion_evidence` string; C1's Judge has per-move critical checks. (c) Nothing deterministic checks the numbers the Tutor writes (the authored `exact_delivery` is deliberately hidden from the Tutor).
- **Evidence:** **[V]** code. **[U]** effect not measured – no provider was called. Phase 5 found C1's Tutor delivering a factual error that its Judge approved, *with* the C1 hardening in place.
- **Impact:** C2 relies on fact-heavy 2D parity claims (counts, positions, failed groups). The same failure mode is more likely here than in C1. Any such error enters research data unflagged.
- **Recommended resolution:** extend the Phase 5 deterministic verifier to 2D parity (counts, positions, failed groups), add fact-check of learner replies, and add per-move critical checks – evaluated offline first.
- **Dependencies:** Phase 5 results; owner approval before touching live prompts.

---

## P2 – Medium

### C2-006 · C2.1 visuals never show PASS/FAIL or the count of 1s
- **File:** `controlled_c11_visual.html` reads `c.check_result` / `c.failed_groups`; the C2.1 cases carry `result` and `ones_count`.
- **Evidence:** **[V]** field-name mismatch; **[R]** complete-stage C2.1 card shows frames and "Changed positions" only. The prompt-stage line promises "Checking results will follow the guided response", and they never do.
- **Impact:** the central fact of C2.1 (FAIL vs PASS) is carried by prose only.
- **Resolution:** render `result` and `ones_count`; C1's `frame_row` cell style would fit.

### C2-007 · A later move's example is previewed
- **File / moves:** `_selected_facts` for C2.1 index 2 matches both `one_flip_position_3` and `alternative_one_flip_position_1`. C2.1-M02 in all three pedagogies shows the position-1 frame `001101`, which belongs to M05.
- **Evidence:** **[R]** prompt text `Alternative one flip position 1 | 001101` at C2.1-P2-M02. **[V]** the runtime rule `no_later_move_content` is violated by the visual.
- **Resolution:** exact-name selection per move.

### C2-008 · Prompt-stage visuals in P2 reveal answer-bearing data
- **Moves:** C2.1-P2-M02 (frame `100101`), C2.1-P2-M03 (frame `111111`), C2.2-P2-M04 (complete grid, corner visible as the last digit). Results are hidden but the received/complete data is shown.
- **Impact:** predictions reduce to counting what is on screen. Arguable scaffolding, but the authored action says "predict before revealing".
- **Resolution:** at prompt stage show the question's inputs only (positions to flip, data bits), not the resulting frame/grid.

### C2-009 · 14 of 60 moves have no visual of their own
- **Moves:** C2.1-P1/P2-M04, M05; C2.1-P3-M03, M04, M05; C2.3-P1/P2/P3-M05; C2.4-P1/P2-M05; C2.4-P3-M04, M05.
- **Impact:** these are the consolidation moves, where a summary visual helps most; the transcript shows an older, unrelated card.
- **Resolution:** add summary visuals (e.g. a three-case table for C2.4-M05). The contract's `visual_component_cap` is 1 per subsection, which is a policy decision (see roadmap).

### C2-010 · Seven consolidation moves carry too many new ideas
- **Moves:** C2.1-P1/P2-M05, C2.2-P1/P2-M04, C2.4-P1/P2-M05, C2.4-P3-M04. Example C2.2-P1-M04: corner derivation, full assembly, verification of seven groups, and four cell roles in one move.
- **Evidence:** **[V]** length and content of `exact_delivery`. **[I]** load estimate; no learner data.
- **Resolution:** rebalance delivery across the move and its visual. Do **not** drop content or change the 5-move structure (brief rule 6).

### C2-011 · Assessment items reuse teaching examples
- **File:** `11_FIXED_ASSESSMENTS/C2.json`.
- **Evidence:** **[V]** machine comparison. Set A MCQ1: payload 10110, flips at positions 2 and 5 → 111111 – identical to the C2.1 teaching case. Set A MCQ3: flips R1C1, R1C2 – identical to the C2.4 same-row case. Set A MCQ2 flips R1C2 (the taught cell). Set C SUB1 same-column pair R1C1, R2C1 – identical to the C2.4 case. The bank itself states "assessment grids and payloads are deliberately different from the fixed examples" and `no_instructional_frozen_bit_strings: true`.
- **Impact:** Set A rewards recall; Sets B and C do not. That biases set assignment, and the bank already says set equivalence is not established.
- **Resolution:** replace the overlapping items with parallel items; re-verify with the recomputation script.

### C2-012 · Blueprint does not assess all objectives it claims
- **Evidence:** **[V]** slots MCQ1 (C2.1 even flips), MCQ2 (C2.2/C2.3 interpretation), MCQ3 (C2.4 same row), SUB1 (two-bit patterns). Not assessed: constructing row/column/corner bits (C2.2.O03–O05), the correction step (C2.3.O04), the odd-flip half of C2.1.O02, and the localization limit except as a distractor. SUB1 is mapped to C2.1/C2.2/C2.4 but only exercises C2.4-type patterns.
- **Resolution:** rebalance within the fixed 3 MCQ + 1 subjective format; owner decision on which objectives matter for U→M evidence.

### C2-013 · Subjective Judge calibration is unvalidated
- **Evidence:** **[V]** `calibration_status: illustrative_synthetic_examples_not_human_validated`; `scientific_review.status: authored_and_programmatically_checked_requires_independent_human_approval`. Set C's same-row case includes a check-bit cell (R1C4) while A and B use data cells only. Phase 4 found cross-set calibration inconsistencies (D5). **[U]** not re-tested – no provider.
- **Resolution:** human review; a matched calibration set per Phase 5 D5 recommendations.

### C2-014 · Test coverage gaps
- **Evidence:** **[V]** `tests/test_unified_c1_c4_visuals.py` tests concealment only for C4; no C2 prompt-stage concealment, per-move visual content, or P3 contrast test. `test_c2_c3_frontend_shows_grid_notation_and_preserves_subjective_newlines` only checks that class names appear in the HTML, so it passed while the live page collapses the grid (C2-003).
- **Resolution:** add behavioural/computed-style tests; rename or strengthen the overclaiming test.

---

## P3 – Low

### C2-015 · Stale status metadata and references
- Contract status says `…RUNTIME_NOT_IMPLEMENTED` and subsections say `implementation: design_only`; the assessment bank says `CONTENT_CANDIDATE__NOT_YET_WIRED_TO_RUNTIME`. Both are live. The bank cites contract `V2_1` while the loaded contract is `V2` (status text "V2.2"). The brief's outcome names ACHIEVED / NOT_ACHIEVED / UNCERTAIN do not exist in the code; the active outcomes are `PASSED`, `FAILED`, `REVIEW_HOLD` (null subjective score) and `UNRESOLVED`.
- `studies/controlled_c23.py` (a second C2/C3 contract loader) is imported only by `tests/test_controlled_c23_contract_routing.py`; the app loads C2 through `runtime/controlled_executor.contract()`. That test therefore validates a path the runtime does not use. **[V]**
- **Dependency:** the contract hash is persisted per session; any edit to the contract needs a version decision (roadmap Phase 0).

### C2-016 · A whitespace-only answer is silently ignored
- **[R]** `Send` is not disabled; clicking with whitespace makes no request and shows no message. Shared with C1.

### C2-017 · Content-precision notes (no error)
- C2.4's "does not generally" understates what was verified: none of the 66 two-cell pairs can be uniquely corrected on this grid. C2.1-P1-M04 states the odd-parity case without an example. The source text is locked, so this is an owner decision.

### C2-018 · P1 and P3 require no learner action (design observation)
- By design (no mastery gate). Consequence: before the assessment there is no behavioural evidence for P1/P3 learners. Not a defect; flagged for the owner.

### C2-019 · Visual consistency
- Generic caption "Checking groups" on C2.1, which has no groups; small `<code>` text mixed with large body text inside one card; no `aria-label` on grid rows.

### C2-020 · Favicon 404 shows as a console error
- **[R]** `/favicon.ico` → 404. Shared with C1.

### C2-021 · Multi-part guided questions
- C2.2-P2-M02 (two rows), C2.2-P2-M03 (three columns), C2.4-P2-M05 (guarantee and non-guarantee). Consider one-step prompts with follow-up hints.

---

## Things that were checked and found correct

- All 60 move contracts load (`controlled_c23.contract`, move count 60, unique IDs); order is M01–M05 in every cell; no missing or duplicated moves.
- Every authored fact and example (118 machine checks, 66-pair brute force).
- Learner-facing section and subsection titles match the locked curriculum source.
- Refresh at the question, after the answer and after approval; a post-approval doubt gets a reply; double-clicking *Next* adds exactly one Tutor message; completed/locked sections behave.
- Scoring: 36/36 boundary cases (MCQ 0–3 × subjective 0–2 × three sets), `null` subjective score raises a review hold and is never recorded as zero.
- Option letters are shuffled per learner and mapped privately; answering by option *text* scored 3/3 and passed on all three sets.
- Dark theme readable; no horizontal overflow at 390 px; no JavaScript page errors.
