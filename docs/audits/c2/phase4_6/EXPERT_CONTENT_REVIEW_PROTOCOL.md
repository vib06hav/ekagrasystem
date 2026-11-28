# Expert Content Review Protocol — C2 (candidate V4)

Status: **instrument prepared; NO review has been performed.** Evidence class once completed: *human review*.

Reviewed artefact: `EKAGRAAI_CONTROLLED_C2_V4` (canonical SHA-256 `75765cdffb847479b2ed619092dfc802e77d2a324773b7acaa43afdc5d5a2a53`). Regenerate with `PYTHONPATH=src python tools/research/build_c2_review_package.py --out docs/audits/c2/phase4_6`.

## Important limits of what the reviewer sees

* The text below is the **authored teaching specification**. The learner does not read it verbatim: the AI Tutor produces its own wording under this specification (and, since Phase 4.5, its numbers are checked). Reviewing this text judges the *content design*, not the *delivered conversation*. A second review of recorded Tutor transcripts is required before any pilot (not available yet).
* P2 specifications contain `Ask / Hint / Fallback`: the Fallback is what the Tutor may say only after the learner has attempted.

## Reviewer instructions

1. Work independently; do not compare with the other reviewer until both sheets are submitted.
2. Check every arithmetic claim yourself (position convention: bits are numbered 1–6 left to right; grid cells are R<row>C<column>, 1-based; even parity unless stated).
3. Use the scale: 1 = unacceptable · 2 = needs revision · 3 = acceptable · 4 = good · N/A. A rating of 1 or 2 needs a comment and, if possible, a suggested correction.
4. Mark `[BLOCKER]` for anything that would teach something false.
5. Record your relevant expertise (course taught, years) and any conflicts of interest on the cover sheet.

## Cover sheet
Reviewer ID: ______  Date: ______  Expertise: ______  Conflicts: ______

## Criteria (rate each per subsection)
| Code | Criterion |
|---|---|
| MC | Mathematical correctness of every number, frame, grid and claim |
| CA | Conceptual accuracy (no overstated guarantees; the exactly-one-error assumption stated where needed) |
| AL | Assumptions and limitations are stated and not hidden |
| SQ | Logical sequencing of the five moves; nothing is used before it is introduced |
| EQ | Quality of examples (clear, minimal, not misleading, not reused in the assessment) |
| TM | Terminology (consistent, defined on first use) |
| SF | Sufficiency for the stated learning objectives |


## C2.1 — Limitations of single parity

| Criterion | Rating (1–4/NA) | Comment / required change |
|---|---|---|
| MC | | |
| CA | | |
| AL | | |
| SQ | | |
| EQ | | |
| TM | | |
| SF | | |


### C2.1 · P1 — Worked examples

| Move | Authored specification | MC | CA | SQ | Comment |
|---|---|---|---|---|---|
| C2.1-P1-M01 | 101101 is the valid complete even-parity frame: payload 10110 occupies positions 1–5, and the appended even-parity bit 1 is at position 6. The complete frame contains four 1s; positions are numbered 1–6 from left to right. | | | | |
| C2.1-P1-M02 | Flip position 3, 1→0: 101101 becomes 100101 (three 1s); the even-parity check fails. | | | | |
| C2.1-P1-M03 | Flip positions 2 and 5, both 0→1: 101101 becomes 111111 (six 1s); the check passes despite corruption. Two flips change the 1-count by −2, 0 or +2. | | | | |
| C2.1-P1-M04 | One flip: 100101 FAIL; two: 111111 PASS; three flips at positions 1,2,5: 011111 (five 1s) FAIL. From an initially valid frame, odd flip counts fail and even counts pass, for either parity convention. | | | | |
| C2.1-P1-M05 | Position 3 flip gives 100101 FAIL; position 1 flip gives 001101 FAIL. One overall result does not identify the changed position. Detection notices a violation; localization identifies the position; correction restores it. Single parity misses even-flip patterns and cannot locate a changed bit. | | | | |

### C2.1 · P2 — Guided questioning

| Move | Authored specification | MC | CA | SQ | Comment |
|---|---|---|---|---|---|
| C2.1-P2-M01 | Ask: “Which sequence is the complete frame the receiver checks, and is the parity bit included?” Hint: “Look at the full six-bit sequence, not only the five payload bits.” Fallback: Explain that 101101 is the complete valid even-parity frame: payload 10110 is in positions 1–5 and the appended parity bit 1 is at position 6. The frame contains four 1s. Clarify that the receiver has the received frame and its parity rule, not the uncorrupted original. Continue to the next move regardless of the response. | | | | |
| C2.1-P2-M02 | Ask: “If position 3 changes from 1 to 0, will the complete received frame pass or fail the even-parity check? Why?” Hint: “Recount the 1s in the complete received frame, including the parity bit.” Fallback: Reveal 100101, which contains three 1s, so the even-parity check fails. Explain that the failed check detects a parity violation but does not identify the changed position. Continue to the next move regardless of the response. | | | | |
| C2.1-P2-M03 | Ask: “If positions 2 and 5 both change from 0 to 1, will the overall even-parity check pass or fail?” Hint: “Count the 1s after both changes; consider how changing two bits affects parity.” Fallback: Reveal 111111, which contains six 1s and therefore passes. Explain that two flips preserve the parity condition even though the frame is corrupted. Continue to the next move regardless of the response. | | | | |
| C2.1-P2-M04 | Ask: “Compare the one-flip, two-flip and three-flip cases. What pattern do you notice in the check results?” Hint: “Group the number of flips into odd and even counts rather than focusing only on the resulting number of 1s.” Fallback: Explain that, from an initially valid frame, an odd number of flips causes the parity check to fail and an even number leaves it satisfied. This applies to both even and odd parity conventions. Use 100101 (one flip, FAIL), 111111 (two flips, PASS) and 011111 (three flips, FAIL). Continue to the next move regardless of the response. | | | | |
| C2.1-P2-M05 | Ask: “Compare two possible received frames: 100101 and 001101. Both fail the overall parity check. Does that failed result by itself reveal which position changed?” Hint, if needed: “A failed overall check reports a violation, not a position.” Follow through: These are instructor-constructed alternatives from the same valid frame; a receiver normally sees only its own received frame. The identical FAIL result does not identify the flipped position. Detection notices a violated rule; localization identifies a position; correction restores the original value. Single parity misses even-flip patterns and cannot localize a changed bit. Continue regardless of learner accuracy. | | | | |

### C2.1 · P3 — Contrasting cases

| Move | Authored specification | MC | CA | SQ | Comment |
|---|---|---|---|---|---|
| C2.1-P3-M01 | Use complete frame 101101: payload 10110 occupies positions 1–5 and the appended even-parity bit 1 is at position 6, giving four 1s. Positions are numbered 1–6 from left to right. The instructor constructing an example knows which bit flipped; the receiver sees only the received frame and check result. | | | | |
| C2.1-P3-M02 | One flip at position 3 gives 100101 FAIL; two flips at positions 2 and 5 give 111111 PASS. Contrast odd- and even-flip outcomes. | | | | |
| C2.1-P3-M03 | 100101 fails, detecting a parity-rule violation; 111111 passes, meaning the rule is satisfied, not that transmission was error-free. | | | | |
| C2.1-P3-M04 | One flip 100101 FAIL; two flips 111111 PASS; three flips at positions 1,2,5 give 011111 FAIL. Odd counts fail and even counts pass from an initially valid frame, for even or odd parity. | | | | |
| C2.1-P3-M05 | 100101 (position 3 flipped) and 001101 (position 1 flipped) both fail. The receiver detects a violation but cannot locate the bit from one overall check. Distinguish detection, localization and correction; state both limitations. | | | | |

## C2.2 — Two-dimensional parity

| Criterion | Rating (1–4/NA) | Comment / required change |
|---|---|---|
| MC | | |
| CA | | |
| AL | | |
| SQ | | |
| EQ | | |
| TM | | |
| SF | | |


### C2.2 · P1 — Worked examples

| Move | Authored specification | MC | CA | SQ | Comment |
|---|---|---|---|---|---|
| C2.2-P1-M01 | Use even parity. Arrange data as rows 101 and 010 in a 2×3 grid. These six positions are the original data cells; the extra checking cells will be added outside this 2×3 data block. | | | | |
| C2.2-P1-M02 | 101 has two 1s, so append 0; 010 has one 1, so append 1. Extended rows: 1010 and 0101. | | | | |
| C2.2-P1-M03 | Columns 10, 01 and 10 each have one 1, so their parity bits are 1, 1 and 1. | | | | |
| C2.2-P1-M04 | Corner 1 makes bottom row 1111 and rightmost column 011 even. Complete grid: 1010 / 0101 / 1111. All three rows and four columns pass. The original data are R1–R2/C1–C3; R1C4 and R2C4 are row-check bits, R3C1–R3C3 are column-check bits, and R3C4 is the shared corner. | | | | |
| C2.2-P1-M05 | Flip R1C2 from 0→1: received grid 1110 / 0101 / 1111. Row 1 and column 2 fail; row 2, bottom row, columns 1,3,4 pass. Receiver checks all seven complete groups including check-bit cells; do not explain intersection. | | | | |

### C2.2 · P2 — Guided questioning

| Move | Authored specification | MC | CA | SQ | Comment |
|---|---|---|---|---|---|
| C2.2-P2-M01 | Ask: “How could we check smaller groups of the data instead of relying on one overall check?” Hint: “Try arranging the six data bits into more than one row, with corresponding columns.” Fallback: Arrange the fixed data as two rows, 101 and 010, in a 2×3 grid. Explain that this creates separate row and column checking groups; do not claim localization at this stage. Continue to the next move regardless of the response. The 2×3 block contains the six original data cells. Added checking cells will occupy the rightmost column, the bottom row, and their common corner. | | | | |
| C2.2-P2-M02 | Ask: “For row 101, how many 1s are present, and which parity bit makes the complete row even? Repeat for row 010.” Hint: “A row with an odd number of 1s needs a 1; a row with an even number needs a 0.” Fallback: Explain that 101 has two 1s, so its row parity bit is 0; 010 has one 1, so its row parity bit is 1. The extended rows are 1010 and 0101. Continue to the next move regardless of the response. | | | | |
| C2.2-P2-M03 | Ask: “What parity bit should be added below each of the three columns: 10, 01 and 10?” Hint: “Count the 1s in each column and make the complete column contain an even number.” Fallback: Explain that each column has one 1, so each requires a parity bit of 1. The three column parity bits are therefore 1, 1 and 1. Continue to the next move regardless of the response. | | | | |
| C2.2-P2-M04 | Ask: “After adding the row and column parity bits, what must the bottom-right corner bit accomplish?” Hint: “The corner belongs to two checking groups: the bottom row and the rightmost column.” Fallback: Explain that the corner bit is 1, making the bottom row 1111 and the rightmost column 011; both contain an even number of 1s. Assemble 1010 / 0101 / 1111 and verify all seven complete groups. Continue to the next move regardless of the response. Identify the complete grid positions: data in R1–R2/C1–C3, row-check bits at R1C4/R2C4, column-check bits at R3C1–R3C3, and corner at R3C4. | | | | |
| C2.2-P2-M05 | Ask: “If R1C2 changes from 0 to 1, which complete rows and columns will fail their parity checks?” Hint: “Trace the changed cell's row and column, then check the remaining groups rather than assuming they fail.” Fallback: Reveal the received grid 1110 / 0101 / 1111. Row 1 and column 2 fail; row 2, the bottom row, columns 1 and 3, and the rightmost column pass. Explain that the receiver checks all seven complete groups, including groups containing checking-bit cells. Do not explain the row-column intersection yet. Continue to the next move regardless of the response. | | | | |

### C2.2 · P3 — Contrasting cases

| Move | Authored specification | MC | CA | SQ | Comment |
|---|---|---|---|---|---|
| C2.2-P3-M01 | Introduce 101 / 010 as a 2×3 grid. Contrast a single overall check with separate row/column groups without claiming localization. The six original data cells occupy R1–R2 and C1–C3; checking positions will be added outside that block. | | | | |
| C2.2-P3-M02 | Compare row 101 with appended 0 (1010: two 1s, PASS) against appended 1 (1011: three 1s, FAIL). Compare row 010 with appended 1 (0101: two 1s, PASS) against appended 0 (0100: one 1, FAIL). The correct row-check choices make each complete row even. Do not introduce the rightmost-column check before its corner is constructed. | | | | |
| C2.2-P3-M03 | The original data columns 10, 01 and 10 each contain one 1, so each needs a column-check bit 1 to make its complete column even. For one such column, compare appended 1 (two 1s, PASS) with appended 0 (one 1, FAIL). All three correct column-check bits are 1. The full bottom-row check is completed when the shared corner bit is added next. | | | | |
| C2.2-P3-M04 | With row bits 0,1 and column bits 1,1,1, corner 1 makes bottom row 1111 and rightmost column 011 even; corner 0 makes both odd. Present 1010 / 0101 / 1111. Distinguish six original data cells, two row-check cells, three column-check cells and the shared corner R3C4. | | | | |
| C2.2-P3-M05 | Valid 1010 / 0101 / 1111: all seven pass. After R1C2 0→1, 1110 / 0101 / 1111: row 1 and column 2 fail; other five pass. Receiver checks all complete rows/columns; defer intersection. | | | | |

## C2.3 — Single-bit error localization and correction

| Criterion | Rating (1–4/NA) | Comment / required change |
|---|---|---|
| MC | | |
| CA | | |
| AL | | |
| SQ | | |
| EQ | | |
| TM | | |
| SF | | |


### C2.3 · P1 — Worked examples

| Move | Authored specification | MC | CA | SQ | Comment |
|---|---|---|---|---|---|
| C2.3-P1-M01 | Valid grid 1010 / 0101 / 1111. Consider a NEW transmission of this grid in which exactly one transmitted cell flips; receiver initially does not know its position. The two data rows and three data columns occupy the top-left 2×3 block; the right and bottom edges contain transmitted checking bits including corner R3C4. | | | | |
| C2.3-P1-M02 | Flip R2C3 0→1: received grid 1010 / 0111 / 1111. Row 2 and column 3 fail; all other complete groups pass. | | | | |
| C2.3-P1-M03 | Failed row 2 and column 3 intersect at R2C3. This identifies the changed cell only under the exactly-one-error assumption; the changed cell may also be a row, column or corner check-bit cell. The receiver sees only which groups failed, not how many cells flipped. | | | | |
| C2.3-P1-M04 | At R2C3 reverse 1→0. Grid returns to 1010 / 0101 / 1111; all seven complete groups pass. | | | | |
| C2.3-P1-M05 | Full 2D parity locates/corrects one flipped cell if exactly one transmitted bit changed. Single parity cannot locate it. One failed row and one failed column do not prove only one error; complex patterns are reserved for C3. | | | | |

### C2.3 · P2 — Guided questioning

| Move | Authored specification | MC | CA | SQ | Comment |
|---|---|---|---|---|---|
| C2.3-P2-M01 | Ask: “If exactly one transmitted cell has flipped but the receiver does not know where, which checking groups could reveal that something changed?” Hint: “Think about the row and column that contain the changed cell.” Fallback: Explain that a single flipped cell changes the parity of its complete row and complete column; the receiver checks all complete rows and columns. State that the exactly-one-error condition is an assumption for this example, not something the receiver has established yet. Continue to the next move regardless of the response. All 12 positions, including row-check, column-check and corner cells, are transmitted and count toward the one-cell-flip assumption. | | | | |
| C2.3-P2-M02 | Ask: “In the received grid 1010 / 0111 / 1111, which complete row fails first? Which complete column fails?” Hint: “Count the 1s in each complete row, then in each complete column, including the checking-bit row and column.” Fallback: Explain that row 2 and column 3 fail, while row 1, the bottom row, and columns 1, 2 and 4 pass. Continue to the next move regardless of the response. | | | | |
| C2.3-P2-M03 | Ask: “Which cell lies at the intersection of failed row 2 and failed column 3?” Hint: “Use the row label and column label together to identify one grid position.” Fallback: Identify R2C3 as the intersection. Explain that it identifies the changed cell only under the stated exactly-one-transmitted-cell-flipped assumption. The receiver sees only which groups failed, not how many cells flipped. The possible position may be a data cell or any checking-bit cell, including the corner. Continue to the next move regardless of the response. | | | | |
| C2.3-P2-M04 | Ask: “The received value at the identified position R2C3 is 1. Under the exactly-one-error assumption, what should the receiver do?” Hint: “A bit flip changes 0 to 1 or 1 to 0; reverse the received value.” Fallback: Explain that reversing 1 to 0 restores the valid example grid 1010 / 0101 / 1111. Recheck all seven complete groups and show that they pass. Continue to the next move regardless of the response. | | | | |
| C2.3-P2-M05 | Ask: “The failed row and column pointed to R2C3, but what did we have to assume about how many cells flipped for that to be right?” Hint: “Separate the assumption used in this worked example from what the receiver can conclude from the checks alone.” Fallback: Explain that the intersection locates the changed cell when exactly one transmitted cell has flipped, but the check pattern alone does not prove that assumption. Contrast this conditional capability with single parity's inability to locate a bit, and defer multiple-error ambiguity patterns to C3. Continue regardless of the response; do not use correctness to gate progression. | | | | |

### C2.3 · P3 — Contrasting cases

| Move | Authored specification | MC | CA | SQ | Comment |
|---|---|---|---|---|---|
| C2.3-P3-M01 | Compare the valid grid 1010 / 0101 / 1111 with 1010 / 0111 / 1111 after R2C3 changes 0→1. Receiver initially does not know the position. The receiver sees its received complete grid; the instructor presents both grids to demonstrate the change. All 12 positions, including checking bits, are eligible to flip. | | | | |
| C2.3-P3-M02 | For 1010 / 0111 / 1111, row 2 and column 3 fail; row 1, bottom row and columns 1,2,4 pass. | | | | |
| C2.3-P3-M03 | One overall failure does not name a position. Failed row 2 and column 3 intersect at R2C3, identifying the cell if exactly one transmitted bit flipped; check-bit cells are included. The receiver sees only which groups failed, not how many cells flipped. | | | | |
| C2.3-P3-M04 | Compare 1010 / 0111 / 1111 with 1010 / 0101 / 1111 after R2C3 changes 1→0; all seven checks pass after correction. | | | | |
| C2.3-P3-M05 | Valid: under exactly-one-bit assumption, intersection identifies the cell. Unsupported: one failed row and one failed column prove exactly one error. Multiple-error ambiguity belongs to C3. | | | | |

## C2.4 — Two-bit error detection and limitations

| Criterion | Rating (1–4/NA) | Comment / required change |
|---|---|---|
| MC | | |
| CA | | |
| AL | | |
| SQ | | |
| EQ | | |
| TM | | |
| SF | | |


### C2.4 · P1 — Worked examples

| Move | Authored specification | MC | CA | SQ | Comment |
|---|---|---|---|---|---|
| C2.4-P1-M01 | Use valid grid 1010 / 0101 / 1111. The two-bit guarantee covers any two distinct transmitted cells, including checking-bit cells. This includes pairs of original data cells, checking-bit cells, or one of each. All 12 positions are transmitted. | | | | |
| C2.4-P1-M02 | Single parity remains satisfied after two flips. Flip R1C1 and R1C2: row 1 passes, columns 1 and 2 fail. Full 2D parity detects this case. | | | | |
| C2.4-P1-M03 | Flip R1C1 and R2C1. Rows 1 and 2 fail; column 1 passes because it contains both flips; remaining groups pass. The corruption is detected. | | | | |
| C2.4-P1-M04 | Flip R1C1 and R2C2. Rows 1 and 2 and columns 1 and 2 fail; other groups pass. The corruption is detected. The same four failed groups would also appear if R1C2 and R2C1 had flipped instead, so the failed checks show that corruption happened but not which two cells changed. | | | | |
| C2.4-P1-M05 | Three points, in order. One: any two distinct cells are in the same row, the same column, or different rows and columns, so these three arrangements cover every pair. Two: each arrangement fails at least one check, so full 2D parity detects every two-bit pattern, while single parity misses every two-flip pattern. Three: as the previous case showed, the same failed groups can fit another pair, so detection does not give unique localization or correction of both cells, unlike one-bit correction in C2.3. Deeper analysis is left to C3. | | | | |

### C2.4 · P2 — Guided questioning

| Move | Authored specification | MC | CA | SQ | Comment |
|---|---|---|---|---|---|
| C2.4-P2-M01 | Ask: “If two transmitted bits flip, what happens to a single overall parity check?” Hint: “Think about whether two flips change an even number of bits relative to the original valid frame.” Fallback: Explain that two flips preserve the overall parity condition, so single parity misses every two-bit flip pattern. Introduce the comparison that 2D parity checks separate rows and columns as well. Continue to the next move regardless of the response. The guarantee concerns any two distinct transmitted cells, including checking-bit cells, not only the six original data cells. | | | | |
| C2.4-P2-M02 | Ask: “If R1C1 and R1C2 both flip, does row 1 fail? Which columns are affected?” Hint: “Check the number of flips within row 1, then inspect each of the two columns separately.” Fallback: Explain that row 1 passes because it contains two flips, while columns 1 and 2 each contain one flip and fail. Therefore, the two-bit corruption is detected by full 2D parity. Continue to the next move regardless of the response. | | | | |
| C2.4-P2-M03 | Ask: “If R1C1 and R2C1 both flip, what happens to rows 1 and 2, and what happens to column 1?” Hint: “Each affected row contains one flip, while column 1 contains both flips.” Fallback: Explain that rows 1 and 2 fail, while column 1 passes because it contains two flips; the remaining groups pass. The corruption is still detected by the failed row checks. Continue to the next move regardless of the response. | | | | |
| C2.4-P2-M04 | Ask: “If R1C1 and R2C2 flip, which rows and columns contain one changed cell each?” Hint: “The two changed cells are in different rows and different columns; trace each cell's row and column.” Fallback: Explain that rows 1 and 2 and columns 1 and 2 fail, while the other groups pass. The two-bit corruption is detected. Then show that the same four failed groups would also appear if R1C2 and R2C1 had flipped instead, so the failed checks show that corruption happened but not which two cells changed. Continue to the next move regardless of the response. | | | | |
| C2.4-P2-M05 | Ask: “Looking back at the same-row, same-column and different-row/different-column cases: what does full 2D parity guarantee when two cells flip, and what can the failed checks alone not tell you?” Hint: “Separate noticing that an error exists from identifying and correcting both changed positions.” Fallback: Take the points in order. First, any two distinct cells are in the same row, the same column, or different rows and columns, so these cases cover every pair. Second, each case fails at least one group, so full 2D parity detects every two-bit pattern, whereas single parity misses every two-flip pattern. Third, as the previous case showed, the same failed groups can fit another pair, so detection does not guarantee unique localization or correction of both changed cells. Contrast with conditional single-bit correction; the deeper causal derivation is left to C3. Continue regardless of the response; do not use correctness to gate progression. | | | | |

### C2.4 · P3 — Contrasting cases

| Move | Authored specification | MC | CA | SQ | Comment |
|---|---|---|---|---|---|
| C2.4-P3-M01 | Two flips leave a single overall parity condition satisfied; 2D parity also checks separate rows and columns. Both single and 2D checking operate on complete transmitted bits, including the checking cells in the 3×4 grid. | | | | |
| C2.4-P3-M02 | Same row R1C1,R1C2: row 1 passes; columns 1,2 fail. Same column R1C1,R2C1: rows 1,2 fail; column 1 passes. Both detected. | | | | |
| C2.4-P3-M03 | Flips at R1C1 and R2C2 make rows 1,2 and columns 1,2 fail. Compare this with the previous two arrangements; this case is also detected. The same four failed groups would also appear if R1C2 and R2C1 had flipped instead, so the failed checks show that corruption happened but not which two cells changed. | | | | |
| C2.4-P3-M04 | Same row: that row passes and two columns fail. Same column: that column passes and two rows fail. Different rows and columns: two rows and two columns fail. Every pair of distinct cells fits exactly one arrangement, and each fails at least one check, so full 2D parity detects every two-bit pattern; single parity misses every two-flip pattern. State this at C2's level, without the causal proof reserved for C3. | | | | |
| C2.4-P3-M05 | Full 2D parity detects every two-bit pattern but does not generally locate and correct both uniquely. Contrast with conditional correction under the exactly-one-error assumption in C2.3; defer complex interpretation to C3. | | | | |

## Overall judgement
- Is C2 (this version) acceptable as a teaching module for a research study?  ☐ yes ☐ yes with listed revisions ☐ no
- Blocking issues: ______
- Issues that would bias the comparison between P1, P2 and P3 (e.g. P3 containing less content than P1): ______
- Any claim you could not verify: ______

