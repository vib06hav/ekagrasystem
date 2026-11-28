# C2 Mathematical Correctness Audit

**Method.** `tools/research/c2_content_integrity.py` re-derives every checkable number with its **own** arithmetic (it imports no parity helper from the runtime, the visual model or the builders): ones/zeros and even parity of every frame, flips and their results, row/column checks of every 3×4 grid, the valid-grid construction from the data rows, failed groups, the intersection, the corrected grid, and — by exhaustive enumeration over all cell pairs — the "N different pairs fit this pattern" counts. Labels: **[independent math]** re-derived by the suite · **[source]** read by me · **[browser]** read back from the rendered DOM · **[not validated]**.

## 1. Conventions verified [independent math + source]
Even parity throughout C2 (no move mixes conventions; odd parity appears only as the statement that the flip-count rule holds "for either convention"). C2.1: 1-based positions, left to right, 1–6; payload positions 1–5, parity bit position 6. Grids: `R<row>C<col>`, 1-based, 3 rows × 4 columns = 2×3 data block + row-check column + column-check row + corner. Text, visual labels, Tutor facts and Judge facts use the same convention (the visual model stores failed groups 0-based internally; screen labels are 1-based; verified in the DOM).

## 2. What was recomputed (all audited versions together; `verification_counts` in the report JSON)
| Quantity | Count |
|---|---|
| Authored sentences scanned | 980 |
| Six-bit frames, 3×4 grids, coordinates, position lists found in authored text | 87, 54, 132, 52 |
| 'N ones' claims / PASS-FAIL claims / flip transformations checked against the nearest preceding frame | 45 / 63 / 6 |
| Visual frames recomputed (ones, parity state, changed marks vs the valid frame) | 186 |
| Visual grid panels recomputed (row/column ones, states, failed groups, changed marks) | 267 |
| Visual tables recomputed (failed groups, detection, pair enumeration) | 24 |
| Fixed-case groups (C2.1 cases, C2.2 construction, C2.3 localization/correction, C2.4 two-bit cases + non-uniqueness) | 12 (4 per version) |
| Assessment items (both banks, 3 sets each): MCQ1–3 and SUB1 cases | recomputed, 0 findings |
| Rendered DOM (V4, 60 moves, two stages): frames / grid tables read back and re-derived [browser] | 30+ / 70+ per viewport, 0 problems |

## 3. Results
- **Authored V4 content: no mathematical inconsistency.** Every frame has the stated number of ones; `101101` has four 1s; one flip at 3 → `100101` (3 ones, FAIL); flips at 2 and 5 → `111111` (6 ones, PASS); flips at 1,2,5 → `011111` (5 ones, FAIL); the alternative single flip at 1 → `001101` (3 ones, FAIL). The user-stated example set (`000101` for flips at 1 and 3: two 1s, even, PASS) is also verified arithmetically but is not used by any move.
- **C2.2:** data `101/010` → row bits 0,1 → column bits 1,1,1 → corner 1 → `1010/0101/1111`; all seven groups even. Corner 0 makes both the bottom row (`1110`) and the last column (`010`) odd. The one-corrupted-cell grid `1110/0101/1111` fails exactly row 1 and column 2.
- **C2.3:** R2C3 0→1 gives `1010/0111/1111`; failed row 2 and column 3; their intersection is R2C3; reversing 1→0 restores the valid grid and all seven groups. The claim "one failed row and one failed column do not prove one error" is true (three flips R1C1, R1C2, R2C1 produce one failed row and one failed column pointing at an unflipped cell) [independent math].
- **C2.4:** same row (R1C1,R1C2): row 1 passes, columns 1,2 fail; same column (R1C1,R2C1): rows 1,2 fail, column 1 passes; different rows and columns (R1C1,R2C2): rows 1,2 and columns 1,2 fail; **every pair of distinct cells is detected** (exhaustive over 66 pairs); the same four failed groups are produced by exactly two pairs (R1C1,R2C2 and R1C2,R2C1); the table's "3 / 4 / 2 different two-cell pairs" are the enumerated counts. "Single parity misses every two-flip pattern" holds for any two flips.
- **Position and coordinate ranges:** all positions in 1–6 and all cells within R1–R3/C1–C4 [independent math].
- **Hints:** no hint contains a frame or grid, and none names a cell or position the move's question does not give [independent check, 44 levels].

## 4. Defects found
**V4: none.** **V2/V3:** no arithmetic error in the authored contract either; the V2/V3 defects are **fact-selection** defects (cases/coordinates delivered to the wrong moves), recorded as CI-IMM-001…012 in the master register (SS-002 is the screenshot's move).
**The screenshot's arithmetic error** (`100101` as an even-parity original) is **not** in any authored text. It is a property of generated Tutor text: `verify_claims()` rejects it (6 unit cases) and accepts the correct statements (5 cases).

## 5. What this does not establish
That the **Tutor's generated wording** is correct for any real session (no real-model output was produced); that examples are *pedagogically* well chosen; that regex-based claim extraction found every claim (it covers the patterns present in the 980 sentences, listed above; novel phrasings in a future edit may escape it — the mutation tests show what it does catch).
