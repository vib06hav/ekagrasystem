> **Items superseded by `docs/audits/c2/phase4_1/C2_ASSESSMENT_V4_PROPOSAL.md` (revised for parallelism and for row-checking-bit coverage).**

# C2 Assessment Change Proposal — **AWAITING EXPLICIT APPROVAL. NOTHING HAS BEEN IMPLEMENTED.**

The bank, the number of MCQs, the subjective count, the scoring weights, the pass threshold, the progression logic and the assessment timing are **all unchanged**. The items below are **verified mathematically** (`evidence/propose_assessment_items.py`; tests in `tests/test_c2_phase4_assessment_alignment.py`) but are **not in the bank and not wired to the runtime**.

## 1. What the proposal addresses
From `C2_ASSESSMENT_ALIGNMENT_REPORT.md`: 16 of 23 objectives are unassessed, including skills the P2 learner *performs*: construction (C2.2.O03–O05) and correction (C2.3.O04), and localization only partly (C2.3.O03). MCQ3 duplicates SUB1's same-row case. Set A repeats teaching examples, and V3 made Set C's MCQ2 contain the new C2.3 pair as a distractor.

## 2. Options
| | Change | Format/scoring/pass rule | Closes |
|---|---|---|---|
| **A (recommended)** | Within the fixed 3 + 1 format: **replace MCQ2 with a localize-and-correct item (MCQ2′) and MCQ3 with a construct-the-bottom-row item (MCQ3′)**; keep MCQ1 (with a parallel Set A) and SUB1 unchanged | **unchanged** (1 point each; pass ≥ 2 MCQ and subjective ≥ 1) | C2.2.O03–O05, C2.3.O03–O04 and C2.3.O02 (via the diagnosis step); removes MCQ3/SUB1 duplication; removes the teaching-example reuse |
| B | Add a fourth MCQ (construct) and keep MCQ1–3 | **changes** the number of MCQs → pass threshold must be re-decided (≥ 2 of 4? ≥ 3?) | the same, without losing MCQ2/MCQ3 evidence |
| C | No change; accept and document the gap | none | nothing |
**Cost of A (you should weigh).** It removes MCQ2's "which pair fails" and MCQ3's "same-row detection". C2.4 is then assessed by SUB1 alone (it already covers all three patterns), and "interpret all complete checks" (C2.2.O06) is evidenced only through the diagnosis inside MCQ2′ **[J]**. The pass rule is unchanged but **its difficulty is not**: construction items are probably harder than "which pair fails", so the pass rate may fall **[J, unmeasured]**.

## 3. Proposed items (Option A) — expected answers and distractor rationale
Each distractor is a computed, named misconception; each keyed answer is unique. Grids differ from the teaching grids (the C2.2 data grid `101 / 010`, bottom row `1111`) and no flipped cell is a teaching cell (R1C2, R2C3).

#### Set A

**Proposed MCQ2′ (localize and correct)** — received grid `0011 / 1110 / 0101`.
Stem: *The receiver checks every complete row and every complete column of the received grid below. Exactly one transmitted cell has flipped. Which statement gives the correct cell and the correct next step?*

- “The flipped cell is R2C1; reverse that bit.” — ✔
- “The flipped cell is R3C1; reverse that bit.” — ✘ misconception: right failed column, wrong row
- “The flipped cell is R2C2; reverse that bit.” — ✘ misconception: right failed row, wrong column
- “The flipped cell is R2C1; leave it, because the parity bits will fix it.” — ✘ misconception: right cell, but thinks the parity bits repair it

Working: failed groups R2, C1; intersection R2C1; received value there is 1, so reversing it restores `0011 / 0110 / 0101`.

**Proposed MCQ3′ (construct the bottom row)** — data `001 / 011`, even parity.
Stem: *A sender writes the data bits in the two rows shown, adds a row-checking bit to the end of each row, adds a column-checking bit under each data column, and adds a bottom-right cell that completes both the bottom row and the rightmost column. What is the complete bottom row?*

- `0101` — ✔ (completes the grid 0011 / 0110 / 0101)
- `1011` — ✘ misconception: uses odd parity for the column bits
- `0100` — ✘ misconception: columns right, corner wrong
- `1010` — ✘ misconception: odd parity for the whole row

#### Set B

**Proposed MCQ2′ (localize and correct)** — received grid `0001 / 1010 / 1001`.
Stem: *The receiver checks every complete row and every complete column of the received grid below. Exactly one transmitted cell has flipped. Which statement gives the correct cell and the correct next step?*

- “The flipped cell is R1C3; reverse that bit.” — ✔
- “The flipped cell is R3C3; reverse that bit.” — ✘ misconception: right failed column, wrong row
- “The flipped cell is R1C4; reverse that bit.” — ✘ misconception: right failed row, wrong column
- “The flipped cell is R1C3; leave it, because the parity bits will fix it.” — ✘ misconception: right cell, but thinks the parity bits repair it

Working: failed groups R1, C3; intersection R1C3; received value there is 0, so reversing it restores `0011 / 1010 / 1001`.

**Proposed MCQ3′ (construct the bottom row)** — data `001 / 101`, even parity.
Stem: *A sender writes the data bits in the two rows shown, adds a row-checking bit to the end of each row, adds a column-checking bit under each data column, and adds a bottom-right cell that completes both the bottom row and the rightmost column. What is the complete bottom row?*

- `1001` — ✔ (completes the grid 0011 / 1010 / 1001)
- `0111` — ✘ misconception: uses odd parity for the column bits
- `1000` — ✘ misconception: columns right, corner wrong
- `0110` — ✘ misconception: odd parity for the whole row

#### Set C

**Proposed MCQ2′ (localize and correct)** — received grid `0010 / 1111 / 1100`.
Stem: *The receiver checks every complete row and every complete column of the received grid below. Exactly one transmitted cell has flipped. Which statement gives the correct cell and the correct next step?*

- “The flipped cell is R1C4; reverse that bit.” — ✔
- “The flipped cell is R2C4; reverse that bit.” — ✘ misconception: right failed column, wrong row
- “The flipped cell is R1C1; reverse that bit.” — ✘ misconception: right failed row, wrong column
- “The flipped cell is R1C4; leave it, because the parity bits will fix it.” — ✘ misconception: right cell, but thinks the parity bits repair it

Working: failed groups R1, C4; intersection R1C4; received value there is 0, so reversing it restores `0011 / 1111 / 1100`.

**Proposed MCQ3′ (construct the bottom row)** — data `001 / 111`, even parity.
Stem: *A sender writes the data bits in the two rows shown, adds a row-checking bit to the end of each row, adds a column-checking bit under each data column, and adds a bottom-right cell that completes both the bottom row and the rightmost column. What is the complete bottom row?*

- `1100` — ✔ (completes the grid 0011 / 1111 / 1100)
- `0010` — ✘ misconception: uses odd parity for the column bits
- `1101` — ✘ misconception: columns right, corner wrong
- `0011` — ✘ misconception: odd parity for the whole row

**MCQ1 (kept).** Set A currently flips positions 2 and 5 (the C2.1 teaching case). Proposed Set A parallel: positions **3 and 5** (any two flips preserve the overall check on a 6-bit frame, so the key "passes, though corrupted" is unchanged). Sets B (1, 4) and C (2, 3) are unchanged.
**SUB1 (kept).** Prompt, rubric, anchors and calibration unchanged. Its cases are already different from the teaching cases.

## 4. Rubric and scoring for the new items
MCQs: one keyed option each, graded against the private `correct_option_id`, 1 point, option order shuffled per learner (existing mechanism). No partial credit. Subjective: **no change** to the 0 / 1 / 2 / null anchors.

## 5. Difficulty and SOLO alignment [J]
| Item | Evidence | Demand | Intended SOLO | Difficulty |
|---|---|---|---|---|
| MCQ1 | C2.1.O02 | apply a rule to a new case | U→M | easy |
| MCQ2′ | C2.3.O02–O04 (+O06 implicitly) | diagnose failed groups, intersect, choose the correction | M (combines two clues; the intersection is R-lean but is the taught, practised C2.3.O03) | moderate |
| MCQ3′ | C2.2.O03–O05 | compute several parity bits in sequence (multistructural) | M | moderate (more steps than the current MCQ3) |
| SUB1 | C2.4.O01/02/04/05 | analyse three patterns and distinguish detection from localization | M, with relational content | hardest; unchanged |
Nothing is asked before it is taught; no item needs C3 content. The exactly-one assumption (C2.3.O05) remains **excluded**, as the bank's scope list says; propose to include it only if you decide it belongs in the U→M evidence.

## 6. Research implications
- **New bank version needed.** Items are frozen per attempt from the bank; changing it alters what every future attempt is assessed on. Use new set ids (e.g. `C2-SET-A2/B2/C2`) and a new `schema_version`, so attempts are distinguishable, rather than editing in place.
- **Comparability.** C2 assessment results before and after are not comparable item-for-item; pass rates may shift; the comparison across pedagogies remains valid *within* a bank version.
- **Unvalidated equivalence.** The bank says set equivalence is empirically not established; new sets inherit that. A pilot calibration is recommended before the research cohort.
- **Not entangled with the contract version.** Assessment is independent of V2/V3/V4 (verified: `fixed_assessment.py` and `assessment_persistence.py` reference no contract or contract hash); a V2 session and a V3 session would be assessed on the **same** bank. If the owner wants the assessment bank tied to a teaching-contract version, that needs a new, explicit link (not present today).
- **Effect on the Phase 3 finding.** Option A also removes the Set C distractor/coincidence created by V3, and Set A's reuse.
- **Judge calibration (C2-013)** is independent: it still needs human review, whichever option is chosen.

## 7. Required regression tests if approved
1. Bank schema/validation (`validate_fixed_bank`) passes for the new bank for A/B/C.
2. Every keyed answer recomputed with `parity_grid` (construction, localization, MCQ1); unique key; four distinct options.
3. No new item equals a teaching example (cells R1C2/R2C3, grids, bottom row 1111, positions).
4. Option shuffle and private-key mapping unchanged (`test_scoring_uses_displayed_private_ids_and_existing_gate`).
5. Scoring boundary table (MCQ 0–3 × subjective 0–2 × three sets: 36 cases) unchanged and passing.
6. Frozen snapshots, assessment rendering (Phase 1) and the grid/notation rendering for the new items.
7. Sets A/B/C are parallel: same objectives, same option counts, same distractor categories.
8. C1, C3, C4 banks byte-identical.
9. A session already mid-attempt keeps its frozen items (the snapshot is per attempt).

## 8. Decisions requested
1. Option A, B or C?  2. If A: approve the Set A MCQ1 positions and the stem wording.  3. Include or keep excluding C2.3.O05?  4. New set ids and version string?  5. A pilot calibration before use?
