# C2 Phase 2 — Test Report

*Everything below was run on this branch with the final code. No provider, migration or environment change. Browser runs used the local stub provider and a disposable PostgreSQL database, both shut down afterwards.*

## 1. Headline

| Suite | Result |
|---|---|
| Full non-browser suite (SQLite) | **1250 passed, 36 skipped, 0 failed** (was 859 before Phase 2: +391) |
| Existing browser tests (C1 journey, smoke, safety; disposable PG) | **8 passed** |
| Real-app walk of all 60 moves × light / dark / 390 px (+ 360 px for P1) | **200 move-views, 200 with a figure, 0 layout problems, 0 console or page errors** |
| Skipped | 34 PostgreSQL-only (`EKAGRA_STAGE3_DATABASE_URL` not set) + 2 intentional (the P2-only "prompt stage" journey test run for P1 and P3) |

Commands (from the worktree, scrubbed environment, Python 3.12):
```
env -i HOME=… PATH=… PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests python -m pytest -p no:cacheprovider tests --ignore=tests/e2e
env -i … PYTHONPATH=src:tests EKAGRA_E2E_PG_ADMIN_URL=postgresql+psycopg://…@127.0.0.1:54329/postgres python -m pytest tests/e2e
python evidence/scripts/walk_real_app_layout.py <P1|P2|P3> <light|dark|mobile|mobile360> <outdir>
```

## 2. Mathematical tests — 27 (`test_parity_grid_math.py`) [V]

| Property | Result |
|---|---|
| Even and odd `parity_bit`/`group_valid` equal the ones-count definition for every bit string up to length 6; XOR = parity of the count | pass |
| Contract construction reproduced: row bits `0,1`, column bits `1,1,1`, corner `1`, grid `1010/0101/1111`, corner identical via rows and via columns | pass |
| Even corner consistent for **every** 2×2, 2×3 and 3×3 data grid | pass |
| Odd 2D: consistent iff rows and columns have the same parity; the audited 2×3 block is always ambiguous and `encode` refuses it | pass |
| Checks include checking cells (`row_ones [3,2,4]`, `col_ones [2,3,2,2]` for the received grid) | pass |
| **All 12 single flips** (data, row-check, column-check, corner) located and corrected | pass ×12 |
| The 12 single-flip failure patterns are distinct | pass |
| One failed row + one failed column does **not** prove one error (72 three-flip witnesses) | pass |
| **66 pairs: 66 detected, 0 undetected, 0 uniquely correctable; 27 patterns, each shared by ≥ 2 pairs** | pass |
| Relations are exhaustive: 18 same-row / 12 same-column / 36 different; each behaves as stated | pass |
| Data-cell-only subset: 15 pairs, all detected | pass |
| Contract two-bit cases match; pairs fitting each pattern are 3 / 4 / 2 | pass |
| Single parity misses every two-flip pattern (66/66) | pass |
| C2.1 frames: odd flips fail, even flips pass; counts match the contract | pass |

## 3. View-model tests — 200 (`test_c2_visual_model.py`) [V]

- **All 60 moves × both stages** build, are JSON-serialisable, and carry a version; the 14 previously missing visuals exist.
- **Every displayed value follows from the arithmetic** (120 parametrised cases): chip counts and pass/fail recomputed from the displayed cells; failed-row/column lists match; grids are true rectangles; corner/parity/data roles sit where the construction puts them.
- **Hidden answers** (20 P2 moves): prompt stage has no notes and none of `located`, `corrected`, `localized`, `changed_position`, `corrected_grid`, `answer`, `unique`; C2.3 flags at the question stage are empty (M04 only `selected`, which the question itself names); M02 checks pending; M03 intersection not marked; M04 has no "after" grid; M05 has no card; requested values show `?`; the complete stage always adds something.
- **P3 contrasts:** 11/11 show ≥ 2 distinct panels side by side, and actually contrast the right things (e.g. FAIL vs PASS; correct vs incorrect bits; corner 1 vs 0).
- **No later-move previews:** for every C2.1 move × pedagogy the frames shown are a subset of those allowed for that move (audit C2-007).
- **C2.4:** real grids with the right failed groups and exactly two `changed` cells; summary numbers equal the exhaustive analysis; the verdict is withheld at the question stage.
- **Notes** are grammatical ("1 one") and never overclaim.
- **Descriptors:** persisted shape, stable component/mode (including for moves with no contract visual), empty `fixed_cases`.
- **Live prompts unchanged:** SHA-256 of `_selected_facts` for all 60 moves equals its pre-Phase-2 value.
- **Other sections:** C3/C4 not routed through the new component; the `ai.py` gate is identical to the old `move["visual"]` for all 127 C1/C3/C4 moves.

## 4. Rendering tests — 144 (`test_c2_visual_rendering.py`, real Jinja, strict undefined) [V]

All 120 move×stage renders succeed. Row/column counts, header scopes and captions; **6 data / 2 row-parity / 3 column-parity / 1 corner** in the full grid; cells in row-major order with the contract values (`1010/0101/1111`); the corner slot, one-column demo and data-only grid shapes; `changed` ×1 (C2.2-M05) and ×2 (each C2.4 move); `located` ×1 (C2.3-M03); `corrected` + `located` with two tables (C2.3-M04); comparison panel counts; frame parity cell and result. **Hidden answer in markup:** no `is-located/is-changed/is-corrected`, no `◎`/`Δ`, and no "located/changed/corrected" in the screen-reader text at C2.3 question stages. **Accessibility:** captions, `th scope`, named keyboard-scrollable regions, a symbol *and* hidden sentence on every check ("row 1 check: 3 ones, odd, fail"). Older C2 descriptors fall back to the previous card; C3/C4/C1 markup unchanged; the style block is emitted once per page and only when a grid is present. **WCAG contrast:** every semantic colour pair ≥ 4.5 : 1 in light and dark, and the system-dark palette equals the explicit-dark palette.

## 5. Integration tests — 13 passed, 2 intentional skips (`test_c2_visual_journey.py`) [V]

A real engine run (SQLite, scripted LLM) through all four sections for P1, P2 and P3, then inspection of what was **persisted**: every one of the 20 C2 moves per pedagogy stored exactly one grid visual at its first Tutor message with an empty `fixed_cases`; guided moves stored a `prompt` visual and later a `complete` upgrade (including the four P2 moves that had no contract visual, thanks to the `ai.py` gate); P1/P3 stored `complete` only; the projection shows 20 complete visuals; no persisted prompt visual contains an answer; every projected visual renders through the real template.

## 6. Responsive / theme tests

**Automated browser layout (`test_c2_visual_layout_browser.py`, 7 tests)** renders every move (60 complete + 20 prompt) with the application's own page CSS in Chrome, for **desktop and 390 px and 360 px, light and dark**. Measured per figure: inside the viewport; no page overflow; table cells uniform in size; **no overlapping cells**; rows and columns aligned with their headers; no clipped grid or table; no text below 9.5 px; and, at C2.3 question stages, no answer marker or answer wording. All pass.

**Real-app walk (`walk_real_app_layout.py`)** — all 60 moves through the actual UI:

| Run | Moves | With figure | Layout problems | Console / page errors |
|---|---|---|---|---|
| P1 / P2 / P3 light, desktop | 60 | 60 | 0 | 0 |
| P1 / P2 / P3 dark, desktop | 60 | 60 | 0 | 0 |
| P1 / P2 / P3 mobile 390 px | 60 | 60 | 0 | 0 |
| P1 mobile 360 px | 20 | 20 | 0 | 0 |

Measured on the real page: usable width for a grid is 280 px (390 viewport) and 250 px (360); the widest grid is 232 px. On phones the wide C2.4 comparison table restacks into labelled rows instead of scrolling. At the question stage of C2.3 in the live DOM: `prompt` flags are empty (M04: only `selected`); after the reply M03 gains `is-located` and M04 gains `is-corrected`.

**Two real defects were found and fixed *by these tests*, not by inspection:** (1) full grids clipped inside their card on a 390 px phone — cells now scale with the viewport and chips are slimmer on small screens; (2) the "parity" column header widened its column and made cells non-uniform — resolved with a 2 rem minimum cell and a smaller mobile header. Earlier, a strict-undefined Jinja run exposed two optional-key accesses (`caption`, `chip`) that would have been silent in a lenient environment.

## 7. Regression

| Area | Evidence |
|---|---|
| C1 unchanged | C1 browser journey and smoke tests pass (8/8); C1 assessment markup test (Phase 1) passes; the `ai.py` gate is identical for all 52 C1 moves |
| C2 assessment (Phase 1) | `test_assessment_structured_rendering.py` 9/9 and `test_c2_c3_fixed_assessment.py` pass inside the 1250 |
| C3 / C4 | visual tests pass; descriptors do not carry a grid model; old card renders; assessment grids still styled |
| Navigation, Tutor messages, doubts | real-app walks: 60 moves × 3 pedagogies advance with *Next*, guided moves wait for a reply, the stage upgrades |
| Assessment scoring | grading and boundary tests unchanged and passing |
| Master Console | `test_master_console.py` (13) passes inside the 1250 |

## 8. Not tested

- Real Tutor/Judge output and any real-provider behaviour (**no provider was called**).
- The 34 PostgreSQL-only tests.
- Screen readers (VoiceOver/NVDA); only markup-level accessibility was verified.
- Viewports below 340 px (the grid scrolls inside its own focusable region; the page does not overflow).
- The rebuilt Docker dev stack (not rebuilt, as instructed).

## 9. Protected files [V]

Recorded before and rechecked after: HEAD `f0eabb2`, branch `integration/c1-master-console`, the combined diff of `config.py`, `engine.py`, `session.html`, `web.py` (checksum `2cb79585…`, 306 lines) and the checksums of every Master Console file are **byte-identical** to the baseline. Nothing staged; the two pre-existing stashes untouched.
