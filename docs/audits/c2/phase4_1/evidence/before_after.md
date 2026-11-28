#### C2.3-P1-M03

*exact_delivery*

- **Before (V3):** Failed row 2 and column 3 intersect at R2C3. This identifies the changed cell only under the exactly-one-error assumption; the changed cell may also be a row, column or corner check-bit cell.
- **After (V4):** Failed row 2 and column 3 intersect at R2C3. This identifies the changed cell only under the exactly-one-error assumption; the changed cell may also be a row, column or corner check-bit cell. The receiver sees only which groups failed, not how many cells flipped.

#### C2.3-P2-M03

*exact_delivery*

- **Before (V3):** Ask: “Which cell lies at the intersection of failed row 2 and failed column 3?” Hint: “Use the row label and column label together to identify one grid position.” Fallback: Identify R2C3 as the intersection. Explain that it identifies the changed cell only under the stated exactly-one-transmitted-cell-flipped assumption. The possible position may be a data cell or any checking-bit cell, including the corner. Continue to the next move regardless of the response.
- **After (V4):** Ask: “Which cell lies at the intersection of failed row 2 and failed column 3?” Hint: “Use the row label and column label together to identify one grid position.” Fallback: Identify R2C3 as the intersection. Explain that it identifies the changed cell only under the stated exactly-one-transmitted-cell-flipped assumption. The receiver sees only which groups failed, not how many cells flipped. The possible position may be a data cell or any checking-bit cell, including the corner. Continue to the next move regardless of the response.

#### C2.3-P2-M05

*exact_delivery*

- **Before (V3):** Ask: “Do one failed row and one failed column, by themselves, prove that exactly one transmitted bit changed?” Hint: “Separate the assumption used in this worked example from what the receiver can conclude from the checks alone.” Fallback: Explain that the intersection locates the changed cell when exactly one transmitted cell has flipped, but the check pattern alone does not prove that assumption. Contrast this conditional capability with single parity's inability to locate a bit, and defer multiple-error ambiguity patterns to C3. Continue regardless of the response; do not use correctness to gate progression.
- **After (V4):** Ask: “The failed row and column pointed to R2C3, but what did we have to assume about how many cells flipped for that to be right?” Hint: “Separate the assumption used in this worked example from what the receiver can conclude from the checks alone.” Fallback: Explain that the intersection locates the changed cell when exactly one transmitted cell has flipped, but the check pattern alone does not prove that assumption. Contrast this conditional capability with single parity's inability to locate a bit, and defer multiple-error ambiguity patterns to C3. Continue regardless of the response; do not use correctness to gate progression.

#### C2.3-P3-M03

*exact_delivery*

- **Before (V3):** One overall failure does not name a position. Failed row 2 and column 3 intersect at R2C3, identifying the cell if exactly one transmitted bit flipped; check-bit cells are included.
- **After (V4):** One overall failure does not name a position. Failed row 2 and column 3 intersect at R2C3, identifying the cell if exactly one transmitted bit flipped; check-bit cells are included. The receiver sees only which groups failed, not how many cells flipped.

#### C2.4-P1-M04

*exact_delivery*

- **Before (V3):** Flip R1C1 and R2C2. Rows 1 and 2 and columns 1 and 2 fail; other groups pass. The corruption is detected.
- **After (V4):** Flip R1C1 and R2C2. Rows 1 and 2 and columns 1 and 2 fail; other groups pass. The corruption is detected. The same four failed groups would also appear if R1C2 and R2C1 had flipped instead, so the failed checks show that corruption happened but not which two cells changed.

*source_instructional_action*

- **Before (V3):** Demonstrate two flips in different rows and different columns.
- **After (V4):** Demonstrate two flips in different rows and different columns, including that the same failed groups also fit a different pair of cells.

*completion_evidence*

- **Before (V3):** Different-row/different-column outcomes correct.
- **After (V4):** Different-row/different-column outcomes correct; the other pair that fits the same four failed groups is stated.

#### C2.4-P1-M05

*exact_delivery*

- **Before (V3):** For any two distinct cells in the grid, exactly one of three positional relationships holds: both are in the same row, both are in the same column, or they are in different rows and different columns. These three arrangements exhaust all possible pairs of distinct cells. Full 2D parity detects every pair; single parity misses every two-flip pattern. Detection does not guarantee unique localization/correction of both. Contrast with conditional one-bit correction; defer deeper causal analysis to C3.
- **After (V4):** Three points, in order. One: any two distinct cells are in the same row, the same column, or different rows and columns, so these three arrangements cover every pair. Two: each arrangement fails at least one check, so full 2D parity detects every two-bit pattern, while single parity misses every two-flip pattern. Three: as the previous case showed, the same failed groups can fit another pair, so detection does not give unique localization or correction of both cells, unlike one-bit correction in C2.3. Deeper analysis is left to C3.

*source_instructional_action*

- **Before (V3):** Summarize the three arrangements and state the detection guarantee without a unified causal derivation; distinguish detection from correction.
- **After (V4):** Consolidate in three ordered steps: the three exhaustive arrangements, the detection guarantee with the single-parity contrast, and why detection does not give unique localization or correction; then contrast with conditional one-bit correction. Use the summary table; add no new example.

*completion_evidence*

- **Before (V3):** Guarantee and limits correct without C3-level explanation.
- **After (V4):** Three arrangements, detection guarantee, single-parity contrast, non-unique localization and the conditional one-bit contrast stated correctly and in order, without a C3-level causal proof.

#### C2.4-P2-M04

*exact_delivery*

- **Before (V3):** Ask: “If R1C1 and R2C2 flip, which rows and columns contain one changed cell each?” Hint: “The two changed cells are in different rows and different columns; trace each cell's row and column.” Fallback: Explain that rows 1 and 2 and columns 1 and 2 fail, while the other groups pass. The two-bit corruption is detected. Continue to the next move regardless of the response.
- **After (V4):** Ask: “If R1C1 and R2C2 flip, which rows and columns contain one changed cell each?” Hint: “The two changed cells are in different rows and different columns; trace each cell's row and column.” Fallback: Explain that rows 1 and 2 and columns 1 and 2 fail, while the other groups pass. The two-bit corruption is detected. Then show that the same four failed groups would also appear if R1C2 and R2C1 had flipped instead, so the failed checks show that corruption happened but not which two cells changed. Continue to the next move regardless of the response.

*completion_evidence*

- **Before (V3):** One learner response opportunity plus correct Tutor explanation of four failed groups for distributed two-flip positions; hint only if needed.
- **After (V4):** One learner response opportunity plus correct Tutor explanation of four failed groups for distributed two-flip positions, and that the same groups also fit another pair of cells; hint only if needed.

#### C2.4-P2-M05

*exact_delivery*

- **Before (V3):** Ask: “Across the same-row, same-column and different-row/different-column cases, what can full 2D parity guarantee, and what can it not guarantee?” Hint: “Separate noticing that an error exists from identifying and correcting both changed positions.” Fallback: Explain that for any two distinct cells, exactly one of these three positional relationships holds: same row, same column, or different rows and different columns. These cases exhaust all possible pairs. Full 2D parity detects every two-bit pattern, whereas single parity misses every two-flip pattern. Detection does not guarantee unique localization or correction of both changed cells. Contrast with conditional single-bit correction and leave the deeper causal derivation to C3. Continue regardless of the response; do not use correctness to gate progression.
- **After (V4):** Ask: “Looking back at the same-row, same-column and different-row/different-column cases: what does full 2D parity guarantee when two cells flip, and what can the failed checks alone not tell you?” Hint: “Separate noticing that an error exists from identifying and correcting both changed positions.” Fallback: Take the points in order. First, any two distinct cells are in the same row, the same column, or different rows and columns, so these cases cover every pair. Second, each case fails at least one group, so full 2D parity detects every two-bit pattern, whereas single parity misses every two-flip pattern. Third, as the previous case showed, the same failed groups can fit another pair, so detection does not guarantee unique localization or correction of both changed cells. Contrast with conditional single-bit correction; the deeper causal derivation is left to C3. Continue regardless of the response; do not use correctness to gate progression.

*source_instructional_action*

- **Before (V3):** Guide comparison of all three cases and distinguish detection from unique localization/correction.
- **After (V4):** Guide a look back over the three demonstrated cases and distinguish what 2D parity guarantees (detection) from what the failed checks alone cannot tell (which two cells changed).

*completion_evidence*

- **Before (V3):** One learner response opportunity plus correct Tutor explanation of the exhaustive positional cases, two-bit detection guarantee, and non-guaranteed unique correction; hint only if needed.
- **After (V4):** One learner response opportunity plus correct Tutor explanation, in order, of the exhaustive positional cases, the two-bit detection guarantee, and the non-unique localization already demonstrated in the previous case; hint only if needed.

#### C2.4-P3-M03

*exact_delivery*

- **Before (V3):** Flips at R1C1 and R2C2 make rows 1,2 and columns 1,2 fail. Compare this with the previous two arrangements; this case is also detected.
- **After (V4):** Flips at R1C1 and R2C2 make rows 1,2 and columns 1,2 fail. Compare this with the previous two arrangements; this case is also detected. The same four failed groups would also appear if R1C2 and R2C1 had flipped instead, so the failed checks show that corruption happened but not which two cells changed.

*completion_evidence*

- **Before (V3):** Four failed checks correctly identified.
- **After (V4):** Four failed checks correctly identified, and the other pair that fits them stated.

#### C2.4-P3-M04

*exact_delivery*

- **Before (V3):** The same-row, same-column and different-row/different-column cases exhaust the possible positional relationships for any two distinct cells in the grid: two cells must either share a row, share a column, or share neither. Each arrangement produces at least one failed row or column check. Full 2D parity detects every two-bit pattern; single parity misses every two-flip pattern. State the guarantee at C2's level without giving the unified causal proof reserved for C3.
- **After (V4):** Same row: that row passes and two columns fail. Same column: that column passes and two rows fail. Different rows and columns: two rows and two columns fail. Every pair of distinct cells fits exactly one arrangement, and each fails at least one check, so full 2D parity detects every two-bit pattern; single parity misses every two-flip pattern. State this at C2's level, without the causal proof reserved for C3.

*source_instructional_action*

- **Before (V3):** Compare the three demonstrated arrangements to state the two-bit detection guarantee, without a unified causal proof.
- **After (V4):** Compare the three demonstrated arrangements side by side, in order, to state the two-bit detection guarantee, without a unified causal proof.

*completion_evidence*

- **Before (V3):** Case comparison supports guarantee at C2's level.
- **After (V4):** The outcome of each arrangement stated correctly, and the guarantee supported at C2's level.

