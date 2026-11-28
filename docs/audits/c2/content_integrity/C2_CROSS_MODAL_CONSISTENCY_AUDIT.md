# C2 Cross-Modal Consistency Audit (text ⇄ visual ⇄ facts)

Labels: **[programmatic]** independent suite · **[browser]** rendered DOM read back in Chrome · **[source]** inspection · **[inferred]**.

## 1. Checks applied to every move (60 moves × V3 and V4, both stages)
1. Each visual frame/grid is recomputed from its own cells (ones, PASS/FAIL, failed groups). [programmatic + browser]
2. A panel titled "One/Two/Three flips" marks exactly that many changed positions, and its `changed` marks equal the difference from the valid frame/grid. [programmatic + browser]
3. If the text describes an N-flip corruption and any panel marks changes, some panel must show exactly N. [programmatic]
4. Six-bit frames named in the text are displayed (and vice versa); 3×4 grids named in the text are displayed; cells the visual marks changed are named in the text (or explicitly referred back to). [programmatic]
5. Tutor/Judge facts vs text: a case the text uses must be in the facts; a case in the facts must have been shown by this move or an earlier move of the same pedagogy. [programmatic]
6. Tutor facts vs Judge facts: identical after the reply; the Tutor's question-stage facts are a subset of the Judge's. [programmatic: prompts built for all 60 moves]
7. Withheld-answer boundary: a visual at the question stage must not reveal the answer (existing Phase 2 tests + browser test for C2.3 P2).

## 2. Results
| Version | Moves PASS | WARN | KNOWN-DEFECT | FAIL | Cross-modal critical/high |
|---|---|---|---|---|---|
| **V4** | 56 | 4 | 0 | **0** | **0** |
| V3 | 44 | 5 | 11 | 0 | 0 (the 11 are fact-selection defects) |
| V2 | 45 | 5 | 10 | 0 | 0 |
**Rendered DOM [browser]:** all 60 V4 moves (and the 20 P2 question-stage renders), desktop-light and 360px dark: every frame's displayed ones/parity/colour class, every row/column check chip, every changed mark and every panel title agree with the independent arithmetic; **0 problems**. Console/page errors: none.

## 3. The screenshot defect
- **Cross-modal part:** the screenshot's card `C2.1 · Checking groups · Single vs double` is the **legacy generic renderer**, which draws the Tutor/Judge **facts**. For C2.1-P3-M02 under V2/V3 those facts are two **one-flip** cases (`100101`, `001101`), so the card compared two alternative single flips while the move is about one flip versus two. [source: template line 112–116; facts verified programmatically]
- **Why it appeared:** the Docker dev container is a **pre-Phase-2 build**: no `controlled_c2_visuals.py`, no `c2_grid` in its template, no V3 contract file (listing of the container's files). It therefore renders every C2 visual with the legacy card. The current tree never reaches that branch for C2: a test asserts every C2 descriptor (V3 and V4, both stages) carries the structured `c2_grid`.
- **Current rendering [browser]:** "One flip — 100101 — ✗ FAIL · 3 ones (odd)" and "Two flips — 111111 — ✓ PASS · 6 ones (even)", changed marks at 3 and at 2 and 5, caption "One flip leaves an odd number of 1s and fails the check; two flips leave an even number and pass it." No "alternative" panel, no `001101` on that move.
- **Text part:** the Tutor message in the screenshot is generated, not authored (see SS-003). The authored text for the move reads "One flip at position 3 gives 100101 FAIL; two flips at positions 2 and 5 give 111111 PASS", consistent with the visual.

## 4. Residual cross-modal items (non-blocking)
- C2.4-P3-M03 (V3): the visual marks R1C2/R2C1 (cells of the earlier same-row and same-column panels) while the text names only the new case and says "previous arrangements": reported as medium (refers back), not a defect; V4's text also names the alternative pair.
- Moves whose visual carries the dynamic summary table (C2.4-M05) are verified by enumeration; their prose consolidation is a language item (CI-LANG-004).
- Not verified: how the real Tutor *paraphrases* a visual (needs the real-model dry run; O-1 corrections exist so the Tutor has the displayed values for C2.3-P3-M01 and C2.3-P1/P3-M04).
