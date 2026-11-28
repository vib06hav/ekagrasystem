# C2 Browser Content Validation Report

**What was done [browser verified].** Real Chrome 158 (Playwright) rendered every V4 move's visual with the application's **real Jinja templates and real inline CSS**; the **DOM was read back** (frame bits, `is-changed` marks, result text and class, row/column check chips, grid cell values, panel titles) and re-derived with the suite's independent arithmetic. **Scope/limit:** V4 is inactive, so no live V4 session exists without activating it; this is a component-level browser validation, as in Phase 4.2. A live V3 or V4 session with real Tutor text was **not** run (no provider). The Docker dev site was not touched.

## 1. Results (`tests/test_c2_content_browser.py`, 9 tests)
| Check | Result |
|---|---|
| All **60 V4 moves** at the complete stage + the **20 P2 question-stage** renders, at desktop-light and **360 px dark**: frames' ones/parity/colour class, check chips (Row r / Column c: N ones, odd/even, PASS/FAIL), changed marks vs the valid original, panel titles vs number of changed marks | **0 problems**; 70+ grid tables and 30+ frames read per viewport |
| Console and page errors | none |
| Corrected C2.1-P3-M02: One flip `100101` (change at 3, ✗ FAIL, 3 ones) and Two flips `111111` (changes at 2 and 5, ✓ PASS, 6 ones); no "alternative" panel, no `001101` | pass |
| Ten key visuals × **6 variants** (desktop, 390, 360 × light, dark): C2.1-P3-M02, C2.1-P1-M03, C2.2-P1-M04, C2.2-P3-M04, C2.3-P1-M02, C2.3-P1-M04, C2.3-P3-M01, C2.4-P1-M04, C2.4-P3-M03, C2.4-P1-M05 — no horizontal overflow, nothing outside the viewport, no clipped table, no overlapping cells | pass (60 screenshots in `evidence/screenshots/`) |
| Binary strings readable, grid alignment, row/column labels, highlighted cells, before/after distinguishable | pass by the layout metrics (alignment, overlap, clipping, minimum font) of the Phase 2 measurement and by visual inspection of the screenshots I opened (C2.1-P3-M02 at 390 px dark) |
**Also (Phase 4.2/4.3, unchanged):** all 60 V4 visuals × 6 variants lay out cleanly; P3 visuals contain no control; MCQ3 grid options render aligned.

## 2. Observations
- The text at the top of the screenshots (a CSS-comment fragment) is an artefact of the test harness extracting the page `<style>` with a regular expression; it is not in the product page.
- Screenshots were opened for C2.1-P3-M02 only; the others were checked by DOM/layout metrics, not by eye.
- Not covered: Safari/Firefox, touch, screen readers, real Tutor text beside the visual, live sessions.
