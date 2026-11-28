# C2 Assessment Alignment Audit (audit only; no bank was changed)

Banks untouched: original `43c737592c17…`, C2_BANK_V2 `cd6a5ec5be3f…`. Labels: **[independent math]** · **[programmatic]** · **[source]** · **[not yet validated]**.

## 1. Independent recomputation of both banks [independent math]
For all three sets of each bank: MCQ1 frame/flip arithmetic (2 distinct flips, even→even, check passes); MCQ2 key vs the failed pair/cell recomputed from the displayed grid (original: "R? and C?"; V2: cell + "reverse that bit"); V2 MCQ3: the key equals the independent completion of the data rows, it is the **only** fully even option; all SUB1 cases recomputed from the valid grid (received grids, failed rows/columns). **0 findings** (`check_banks`, plus Phase 4.2's separate `verify_c2_bank_v2.py`).

## 2. Objective alignment [programmatic: `evidence/c2_objective_coverage.md`]
| Assessed objective | Taught in P1 / P2 / P3 | Original | V2 |
|---|---|---|---|
| C2.1.O02 (one flip → check fails; two flips pass) | all three | MCQ1 | MCQ1 |
| C2.2.O03, O04, O05 (row bits, column bits, corner) | all three | — | MCQ3 |
| C2.3.O02, O03 (failed row/column; intersection) | all three | MCQ2 | MCQ2 |
| C2.3.O04 (reverse the located bit) | all three | — | MCQ2 |
| C2.4.O01, O02, O04, O05 (two-bit patterns, detection, limitation) | all three | MCQ3 (same-row), SUB1 | SUB1 |
**Every assessed objective is taught by at least one move in every pedagogy** (23 objectives in the legend; 12 are assessed by neither bank: C2.1.O01, O03–O05; C2.2.O01, O02, O06; C2.3.O01, O05, O06; C2.4.O03, O06). The audit reports **11/23 for V2, 7/23 for the original** — not 23/23. C2.3.O05 (the assumption) remains excluded from scoring; C2.2.O06 (verify every group) has no direct item in V2.

## 3. Taught before assessed; unstated assumptions [source]
- Instruction precedes assessment (assessment follows the C2 teaching sections). V2: no teaching frame/grid/cell appears in any item (Phase 4.1 test; V2 deliberately changed Set A's MCQ1 flips from positions 2 and 5 to 3 and 5). **Original bank: Set A's MCQ1 reuses the C2.1 teaching example (flips at positions 2 and 5)** and the V3 contract's C2.3 example collides with a Set C distractor — a documented property of the original bank (Phase 4.1/4.2), not changed here.
- MCQ2 (both banks) states "Exactly one transmitted cell has flipped" in the stem, so the one-error assumption is **stated**, not assumed silently ✓. V2's "reverse that bit" matches the correction taught at C2.3-M04 ✓. V2's wrong action "leave it, because the parity bits will fix it" targets a plausible misconception.
- MCQ3 (V2) tests construction as **recognition** of a complete grid; the learner has built exactly this at C2.2-M02…M04 ✓.
- Original MCQ3 (same-row detection) restates one of SUB1's three patterns: partly redundant evidence for C2.4.O02.
- Distractors represent meaningful misconceptions (corner inverted, odd row/column bits, adjacent row/column, right cell wrong action, "parity bits fix it") [source]; their **empirical** attractiveness is unknown.
- SUB1's rubric matches what C2.4-M02…M05 teach (patterns, passing affected group, detection, localization limit). In **V3** the limitation was asserted (M05) before being demonstrated; V4 demonstrates it (M04) — so V4 is better aligned with SUB1's "full credit" blocker than V3.
- No assessment item contradicts the Tutor content: every value in the banks is consistent with the independent arithmetic and with the taught rules.

## 4. Gaps and unverified items
Difficulty, discrimination and distractor behaviour [not yet validated; need learners]; Judge scoring consistency (calibration not run); the MCQ2 length cue in V2 (the longest option is always a distractor; unverified). **Unchanged:** number of questions, scoring, pass threshold, progression, SUB1.
