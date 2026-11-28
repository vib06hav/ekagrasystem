# C2 Assessment Alignment Report

**Scope:** read-only review of the active C2 bank (`11_FIXED_ASSESSMENTS/C2.json`, SHA-256 `43c73759…`, three sets A/B/C, each 3 MCQ + 1 subjective). **Nothing in the bank, the scoring, the pass rule or the progression was changed.** Proposals are in `C2_ASSESSMENT_CHANGE_PROPOSAL.md` and wait for approval.
**Labels:** **[V]** computed from the contract and the bank (scripts in `evidence/`) · **[J]** my judgement (the mapping of items to objectives, cognitive demand, difficulty).

## 1. The bank [V]
| Item | Role (blueprint) | What it asks | Keyed answer rule |
|---|---|---|---|
| MCQ1 | single-parity even-flip limitation (C2.1) | "positions p and q each flip; what does the single overall check report?" | passes, though corrupted |
| MCQ2 | 2D interpretation (C2.2, C2.3) | received grid, exactly one flip: "which pair of checks fails?" | the failed row and column (**recomputed for all 3 sets: keyed answers correct**) |
| MCQ3 | 2D two-bit, same row (C2.4) | "R·C· and R·C· in the same row flip; which outcome?" | that row passes, the two columns fail, detected |
| SUB1 | two-bit patterns (C2.2, C2.4) | same-row, same-column, different-row/column cases: failed/passing groups; detected?; does detection guarantee unique localization/correction? | rubric 0/1/2 (see §5) |
Scoring (unchanged): 1 point per correct MCQ; subjective 0–2 (or null → review hold); pass = ≥ 2 MCQ **and** subjective ≥ 1. Frozen per attempt; option order is shuffled per learner.

## 2. Objective-to-assessment matrix [V + J]
C2 has **23** objectives (C2.1: 5, C2.2: 6, C2.3: 6, C2.4: 6). Every objective is taught in all three pedagogies and asked in P2. **7 are assessed; 16 are not.**
| Objective | Statement | Cognitive demand | Taught | Practised | Assessed |
|---|---|---|---|---|---|
| C2.1.O01 | Briefly reconnect with the complete single-parity frame and receiver checking learned in C | recall | Yes (1 P1 move) | P2 asks it (1) | **Not assessed** |
| C2.1.O02 | Understand one/several transmitted-bit flips and the odd-flip detected versus even-flip mi | application | Yes (3 P1 moves) | P2 asks it (3) | **Assessed**: MCQ1 |
| C2.1.O03 | A single overall parity check cannot identify which transmitted bit changed, even given a  | conceptual | Yes (1 P1 move) | P2 asks it (1) | **Not assessed** |
| C2.1.O04 | Distinguish detection, localization and correction. | conceptual | Yes (1 P1 move) | P2 asks it (1) | **Not assessed** |
| C2.1.O05 | Identify both single-parity limitations: inability to localize and inability to detect eve | conceptual (list) | Yes (1 P1 move) | P2 asks it (1) | **Not assessed** |
| C2.2.O01 | Motivate multiple checking constraints rather than one overall check. | recall/motivation | Yes (1 P1 move) | P2 asks it (1) | **Not assessed** |
| C2.2.O02 | Arrange original data bits in rows and columns. | application | Yes (1 P1 move) | P2 asks it (1) | **Not assessed** |
| C2.2.O03 | Calculate and add row and column parity bits. | application (calculation) | Yes (2 P1 moves) | P2 asks it (2) | **Not assessed** |
| C2.2.O04 | Determine the shared corner parity bit and construct the complete rectangular transmitted  | application (relate two groups) | Yes (1 P1 move) | P2 asks it (1) | **Not assessed** |
| C2.2.O05 | Make each complete row and column obey the agreed parity convention, including checking-bi | application | Yes (3 P1 moves) | P2 asks it (3) | **Not assessed** |
| C2.2.O06 | Receiver verifies every complete row and column of the full transmitted grid. | application (verify) | Yes (1 P1 move) | P2 asks it (1) | **Assessed**: MCQ2 |
| C2.3.O01 | Establish a transmission in which exactly one transmitted cell flips. | recall | Yes (2 P1 moves) | P2 asks it (2) | **Not assessed** |
| C2.3.O02 | Identify the row and column checks that fail. | application (diagnosis) | Yes (2 P1 moves) | P2 asks it (2) | **Assessed**: MCQ2 |
| C2.3.O03 | Locate the candidate cell at the failed row-column intersection, including possible checki | diagnosis (combine two clues) | Yes (1 P1 move) | P2 asks it (1) | **Not assessed** |
| C2.3.O04 | Correct the one received flipped bit by reversing it and checking again. | application | Yes (1 P1 move) | P2 asks it (1) | **Not assessed** |
| C2.3.O05 | State the exactly-one-error assumption, which cannot be proved from a one-row/one-column f | conceptual (evaluate an inference) | Yes (2 P1 moves) | P2 asks it (2) | **Not assessed** |
| C2.3.O06 | Contrast conditional 2D localization/correction with the localization limitation of single | conceptual (contrast) | Yes (1 P1 move) | P2 asks it (1) | **Not assessed** |
| C2.4.O01 | Consider two distinct transmitted-cell flips anywhere in the complete grid. | application | Yes (4 P1 moves) | P2 asks it (4) | **Assessed**: MCQ3, SUB1 |
| C2.4.O02 | Full 2D parity detects every two-bit flip pattern. | application (apply a rule to a case) | Yes (4 P1 moves) | P2 asks it (4) | **Assessed**: MCQ3, SUB1 |
| C2.4.O03 | Single parity misses every two-bit flip pattern. | conceptual | Yes (2 P1 moves) | P2 asks it (2) | **Not assessed** |
| C2.4.O04 | Distinguish detecting corruption from uniquely locating and correcting both changed cells. | conceptual (distinguish) | Yes (1 P1 move) | P2 asks it (1) | **Assessed**: SUB1 |
| C2.4.O05 | Full 2D parity does not generally guarantee unique correction of arbitrary two-bit corrupt | conceptual (limitation) | Yes (1 P1 move) | P2 asks it (1) | **Assessed**: SUB1 |
| C2.4.O06 | Contrast conditional one-bit correction with guaranteed two-bit detection. | conceptual (contrast) | Yes (2 P1 moves) | P2 asks it (2) | **Not assessed** |

**Mapping basis [J].** MCQ2 asks for the failed row *and* column pair under the one-flip assumption, so it evidences identifying failures (C2.3.O02) and verification of all complete groups (C2.2.O06); it does **not** ask for the cell, the correction, or the assumption. SUB1 evidences C2.4.O01/O02/O04/O05. MCQ1's evidence is the **even-flip** half of C2.1.O02 only.

## 3. The six skills you asked about
| Skill | Taught | Practised (P2) | Assessed | Coverage |
|---|---|---|---|---|
| Construct row parity | C2.2-M02 (all pedagogies) | C2.2-P2-M02 | **No** | **Gap** |
| Construct column parity | C2.2-M03 | C2.2-P2-M03 | **No** | **Gap** |
| Calculate corner parity | C2.2-M04 | C2.2-P2-M04 | **No** | **Gap** |
| Localize a single-bit error | C2.3-M02–M03 | C2.3-P2-M02, M03 | **Partly** — MCQ2 asks which row and column fail; not the intersection cell | **Partial** |
| Correct an identified error | C2.3-M04 | C2.3-P2-M04 | **No** | **Gap** |
| Understand two-bit limitations | C2.4-M01–M05 | C2.4-P2-M01–M05 | **Yes** — MCQ3 (detection) and SUB1 (detection vs localization) | Covered |
Also not assessed: C2.1.O03–O05 (the single-parity localization limit; MCQ1 covers only the two-flip half), C2.3.O05 (the exactly-one assumption — **deliberately excluded** by the bank's scope list), C2.3.O06.

## 4. Quality of the existing items [J + V]
| Demand | Present? |
|---|---|
| Recall | MCQ1 (rule application on a fresh case) |
| Conceptual understanding | SUB1 (detection ≠ localization), MCQ3 |
| Application | MCQ2 (check a grid), MCQ3 |
| Error diagnosis | MCQ2 (partly: failed pair, not location) |
| Independent reasoning | SUB1 only |
**Redundancy.** MCQ3 (same-row detection) is also SUB1's first case; two of the four slots test the same fact for C2.4, while C2.2's construction and C2.3's correction have no slot.
**Reuse of teaching examples [V]** (`evidence/assessment_alignment.json`):
- Set A MCQ1 flips positions **2 and 5**, the C2.1 two-flip teaching case.
- Set A MCQ3 flips **R1C1, R1C2**, the C2.4 same-row teaching case.
- Set A MCQ2's keyed pair is **R1 and C2**, the failed pair of the C2.2 teaching example (the grid differs, the answer coincides). Under V2 it also equalled the C2.3 example.
- **New under V3:** the V3 C2.3 example's failed pair, **R2 and C3**, is a *distractor* in Set C MCQ2. A learner who remembers the example is drawn to a wrong option: a V3-induced asymmetry between sets (before V3 the same coincidence rewarded Set A).
- Sets B and C reuse none of these. So **Set A rewards recall; Sets B and C do not**, and the bank's own note says set equivalence is not empirically established.
**Not tested before taught:** none. **Unnecessarily advanced:** none; SUB1 reaches relational demand ("detection does not guarantee localization"), which is inside the locked C2.4 objectives and the scoring anchors; C2.3.O05 is excluded.

## 4a. Teaching/assessment match to the locked target
The locked SOLO target is Unistructural → Multistructural. The assessment stresses interpretation of 2D checks and two-bit analysis (M); it does not test constructing the code or the correction step, which are the **U–M procedural skills** the P2 learner is asked to *perform*. That is the main misalignment: **the P2 learner practises production; the assessment measures recognition.**

## 5. Subjective Judge/rubric [V + J]
Each set carries a rubric with anchors for 0/1/2, **legitimate alternative explanations** (equivalent wording "passes/fails", "parity remains even/becomes odd", fewer reproduced grids, equivalent labels), **material invalidators** (e.g. "two-bit errors always missed", "detection guarantees correction"), and **full-credit blockers** (fewer than three patterns right; confusing the passing group with the failing orthogonal ones; claiming guaranteed correction). Partial credit is defined: 1 point needs ≥ 2 patterns right and detection recognised. Conceptual errors (invalidators) and check-outcome slips (blockers) are different categories, so a wrong label cannot zero an otherwise correct explanation. All of it is **authored and programmatically recomputed**, but its own status is *"requires independent human approval"* and calibration is *illustrative, not human-validated* (C2-013). This remains open. Deterministic tests can confirm the rubric's structure and that the case arithmetic is right (added: `tests/test_c2_phase4_assessment_alignment.py`); they cannot confirm that a model grades equivalent answers equally. **[U]**

## 6. Missing objectives to propose (summary)
Construction (C2.2.O03–O05), localization by intersection and correction (C2.3.O03–O04). Candidate replacements within the **fixed 3 MCQ + 1 subjective format** are in the proposal. Open owner decisions: whether C2.1.O03–O05 and C2.3.O05–O06 matter for the U→M evidence.

## 7. Tests added (pinned, no bank change)
`tests/test_c2_phase4_assessment_alignment.py` (7): bank hash and scoring pins; 23 objectives, 7 assessed, 16 not; every keyed MCQ2 answer recomputed; the reuse facts (so a bank change is noticed); rubric structure; the proposed items are mathematically correct and reuse no teaching cell.
