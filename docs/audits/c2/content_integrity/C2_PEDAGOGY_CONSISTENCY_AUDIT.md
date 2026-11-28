# C2 P1 / P2 / P3 Consistency Audit

## 1. Facts across pedagogies [programmatic]
`evidence/c2_cross_pedagogy_tokens.md`: the frames and grids used in authored text per subsection are the **same set** in P1, P2 and P3 (C2.1: `101101, 100101, 111111, 011111, 001101` in all three; C2.2/C2.3: the same valid and one-cell-corrupted grids), so no pedagogy teaches a different example or contradictory value. Every number in every pedagogy was recomputed (see the mathematical audit); no pedagogy contradicts another. The shared fixed cases (one source) are the single ground truth for all three.

## 2. P1 — worked examples [source + programmatic]
Each worked step is arithmetically verified: C2.1 flips (`101101→100101`, `→111111`, `→011111`), C2.2 row/column/corner bits, C2.3 flip/failed groups/intersection/reversal, C2.4 the three arrangements. No unexplained calculation was found. Possible skipped steps: C2.1-P1-M03 states "Two flips change the 1-count by −2, 0 or +2" without showing why (the visual shows the result); C2.2-P1-M03 states "columns 10, 01 and 10 each have one 1" (correct) without writing the column counts. Both are minor [judgement].

## 3. P2 — guided questioning [source + programmatic]
- Questions are answerable from what was taught: M-by-M check found each question uses only earlier-moves' content (C2.2-P2-M05's prediction relies on C2.2-M04 construction; C2.3-P2-M03 on M02's failed groups; C2.3-P2-M05 and C2.4-P2-M05 ask only what V4 demonstrated). ✓
- Questions do not reveal their own answers; the 10 answer-giving authored hints are withheld in V4; the other levels name no cell/position the question does not give (44/44 checked).
- The Tutor does not receive answer-bearing facts at the question stage (isolation profile, 270 tests; V4 trims for C2.3-P2-M02 and C2.4-P2-M05).
- **Audit of all 44 hint levels:** arithmetic/reference checks pass for all 44; ladder progression orientation→reasoning→(structured) pass; the Moderate-risk levels remain a **human** judgement (Phase 4.4 blind-review kit) [not yet validated].
- **Not verified:** that a real Tutor delivers one level only and does not blurt the answer.

## 4. P3 — contrasting cases [programmatic + source]
All 20 P3 moves: policy `compare`, no `Ask`, no `Hint`, no hint ladder, no `?` in authored text, no control inside any P3 visual (browser, Phase 4.2/4.3). The contrasts are genuine and mathematically meaningful: one flip vs two flips (C2.1-M02), correct vs incorrect parity bit with ones counts (C2.2-M02/M03), corner 1 vs corner 0 (both pairs of groups odd for 0), intact vs received grid (C2.3-M01), same row vs same column vs different (C2.4-M02/M03). The Tutor can explain what is displayed **except** values it cannot derive — corrected in V4 for C2.3-P3-M01/M04 (O-1); the contrast values at C2.2-P3-M02/M04 are derivable and await the real-model test.
**Not verified:** how a real Tutor narrates these without adding a question.

## 5. Cross-pedagogy rule consistency
The rules stated — even/odd flips, detection ≠ localization ≠ correction, the one-error assumption, the 2-bit detection guarantee and its non-uniqueness limit — are identical in substance across P1, P2 and P3. No pedagogy states a stronger rule than another. P3-M05 (C2.3) states the valid/unsupported claim pair explicitly; P1-M05 states it as a warning; P2-M05 asks for it. ✓
