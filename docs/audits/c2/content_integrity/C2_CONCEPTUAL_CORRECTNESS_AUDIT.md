# C2 Conceptual Correctness Audit

**Method and labels.** I read the authored `exact_delivery`, action and evidence text of all 60 V4 moves (V3 differs only where listed in the register) against the independently verified mathematics. **[source]** = my reading; it is *not* human expert review. **[independent math]** = re-derived. Conceptual correctness of **wording** needs an expert reviewer **[not yet validated]**.

## 1. Concept-by-concept
| Concept | What the learner should understand | What the moves teach | Needed assumption | Limitation stated | Likely wrong conclusion | Next move builds correctly? |
|---|---|---|---|---|---|---|
| Single even parity | The sender appends a bit so the count of 1s is even; the receiver checks the count | C2.1-M01 (frame `101101`, parity bit at position 6) | even convention | — | "the parity bit protects only itself" (profile D) | yes → M02 flips one bit |
| Detection of a one-bit flip | An odd change makes the count odd, so the check **fails** | M02 (`100101`, 3 ones, FAIL) | the original was valid | "detects a violation, does not identify the position" | "a failed check tells where" | yes → M03 |
| Two flips escape single parity | Two flips restore an even count: check **passes although the frame is corrupted** | M03 (`111111`, 6 ones, PASS): "−2, 0 or +2" | initially valid frame | P3-M03: "rule satisfied, not that transmission was error-free" ✓ | "PASS = error-free" | yes → M04 |
| Odd/even flip rule | Odd flip counts fail, even counts pass, from a valid frame | M04 (1, 2, 3 flips) | initially valid frame | asserted to hold for odd parity (no odd example: CI-LANG-002) | "more flips = more likely to fail" | yes → M05 |
| Detection vs localization vs correction | Three distinct tasks; one check does only the first | M05 (`100101` vs `001101` both FAIL) | alternatives are instructor-built; receiver sees only its frame | both limitations stated | "FAIL identifies the position" | yes → C2.2 motivates more checks |
| 2D parity construction | Row bits, column bits, then a corner that completes both | C2.2-M01…M04 (`1010/0101/1111`) | even parity everywhere | "do not claim localization at this stage" ✓ | "the corner is just a flag" | yes (forward references to the corner at M01–M03: CI-V4-001…003) |
| Receiver verification | The receiver checks all 7 groups, including check-bit cells | C2.2-M05 (R1C2 flip: row 1, column 2 fail) | — | "do not explain intersection yet" ✓ | "only data cells matter" | yes → C2.3 |
| One-error assumption | Localization is valid **only if exactly one cell flipped** | assumption stated at C2.3-M01 (V4: assumption only), restated at M03 ("receiver sees only which groups failed, not how many flipped"), M05 | exactly one transmitted cell flips; any of the 12 cells (incl. check bits) | M05: "one failed row and one failed column do not prove only one error; complex patterns are reserved for C3" ✓ (verified true) | "failed row+column ⇒ exactly one error" | yes |
| Intersection localizes | The failed row and column meet at the changed cell | M03 (R2C3) after M02 shows failures | one-error assumption | "may also be a row, column or corner check-bit cell" ✓ | "the intersection is always the error" | yes → M04 correction |
| Correction | Reverse the located bit and re-verify all 7 groups | M04 (1→0, all pass) | one-error assumption | conditional on the assumption | "2D parity corrects any error" | yes → M05 consolidates |
| 2-bit detection | Any two distinct flips fail ≥ 1 group (same row/col/different) | C2.4-M02…M04; exhaustively true over 66 pairs [independent math] | — | detection ≠ unique localization | "2D parity corrects 2-bit errors" | yes → M05 |
| Non-uniqueness | The same failed groups fit several pairs | V4: demonstrated at M04 / P3-M03 (R1C1,R2C2 vs R1C2,R2C1; enumerated) | — | stated: "show corruption happened but not which two cells changed" | "failed groups tell which two cells changed" | yes (V3: asserted at M05 without prior demonstration) |

## 2. Specific conceptual risks examined
- **Detection vs correction**, **transmitted vs received**, **sender's vs receiver's knowledge:** each is stated explicitly (C2.1-M01 fallback "the receiver has the received frame and its parity rule, not the uncorrupted original"; M05; P3-M01 "the instructor … knows which bit flipped; the receiver sees only…"). No move conflates them. [source]
- **Parity success as proof of no corruption:** refuted explicitly at C2.1-M03/P3-M03. [source]
- **Universal rules:** the only universal claim is "any two distinct flipped cells are detected by full 2D parity" — **true** [independent math, 66/66]. "Single parity misses every two-flip pattern" — true. No false universal was found.
- **Presenting an assumption as a rule:** the one-error assumption is explicit at C2.3-M01 (V4), M03 and M05 in all three pedagogies; C2.3-P1-M04's "reverse the received value" is introduced as conditional (action text) but the *learner text* of P1-M04 does not repeat the assumption — acceptable because M03 immediately precedes it, noted as low risk [source].
- **Correction before identification:** M04 follows M03 in every pedagogy; no move corrects before locating.
- **Terminology:** 'error', 'corruption', 'flip', 'changed bit', 'violation', 'invalid frame', 'parity failure' drift (CI-LANG-001). The learner could take "violation" and "error" as the same thing; the distinction that matters (a *violation of the rule* is observed; an *error* is the cause) is made in C2.1-M05 and P3-M03 only.

## 3. Findings
No conceptually incorrect statement was found in V4. Medium items: CI-LANG-001, 002, 003, 005. The C2.3 and C2.4 limitation statements (the part of the brief marked "essential") are correct and present in all three pedagogies. **Remaining requirement:** an expert in error-detecting codes and a learning scientist should review the wording [not yet validated].
