# C2 Phase 2 — Shared Two-Dimensional Parity Grid: Implementation Report

*Nothing in this phase was committed, staged, pushed or merged. Branch `integration/c1-master-console`, HEAD `f0eabb2` (the Phase 1 commit; the audit baseline is `0a85c02`). No migration, environment change, Docker rebuild or provider call.*

**Labels:** **[V]** verified directly (code, tests, DOM) · **[R]** reproduced in the running app · **[I]** inference · **[U]** not testable here.

## 1. Result in one paragraph

C2 now renders a real two-dimensional grid. All 60 moves have a visual (the 14 that had none now have one); the 11 P3 contrast moves show both sides; the C2.3 question stage no longer shows the changed cell; C2.1 shows PASS/FAIL and the count of 1s and no longer previews a later move's frame; C2.4 shows real grids for each two-cell arrangement and an honest summary (all pairs detected, none uniquely correctable). Every number shown comes from one tested arithmetic module and is cross-checked against the audited contract. The Tutor/Judge prompt facts are unchanged (pinned by hash).

## 2. What I found before changing anything [V]

- **Active path.** The server builds a visual descriptor when it creates a Tutor message (`ai.py` → `controlled_executor.visual_descriptor`) and **stores it in the database** (`Message.instructional_trace["pilot_visual"]`). `web.project_move_visuals` picks one card per move and upgrades prompt→complete. The template `controlled_c11_visual.html` renders it.
- **Consequence for hidden answers.** Because the descriptor is persisted, a prompt-stage answer must be absent from the *data*, not just the markup. The new model enforces that.
- **Old C2 renderer.** One generic text card that printed grid rows as inline `<code>` strings. No grid, no roles, no highlighting.
- **Reusable pieces.** C1's cell look (`c11-bit-cell`, dashed parity cells) and the theme variables; no reusable grid existed.
- **Phase 1** supplied the pattern for delivering CSS through a partial, which I reused because `session.html` is protected.
- **A finding the audit did not have:** for the audited 2×3 data block, the *odd*-parity 2D construction is always ambiguous (the corner derived from the rows and from the columns disagree whenever rows and columns have different parity). C2 correctly uses even parity only. The math module refuses to build an ambiguous odd grid.

## 3. Architecture

```
parity_grid.py                (pure arithmetic: the single source of truth)
        │ used by
controlled_c2_visuals.py      (builds a view-model per move × stage; asserts it agrees with the contract)
        │ called by
controlled_executor.visual_descriptor  → descriptor {component, mode, stage, subsection_id, fixed_cases:{}, c2_grid:{…}}
        │ stored in Message.instructional_trace, projected by web.project_move_visuals (unchanged)
parity_grid.html (macros)  +  parity_grid_styles.html (CSS, once per page)  ← controlled_c11_visual.html / session_main.html
```

- **Separate from prompts.** The visual model is *not* `_selected_facts`. Changing a visual can never change what the Tutor or Judge is told. Pinned by `PROMPT_FACTS_SHA256`.
- **Data contract.** `{version, layout: single|side|stack, stage, panels[], notes[], legend[]}`. Panels: `grid` (a real table: headers, role-tagged cells, per-group check chips), `frame` (a single-parity bit row), `table` (comparison), `card` (statements). Cell flags: `changed`, `located`, `corrected`, `selected`, `pending`, `slot`.
- **Fallback.** A stored C2 descriptor without `c2_grid` (an older record) still renders with the previous card; C3/C4 and C1 are untouched.

## 4. Mathematical logic (`parity_grid.py`) [V]

- `parity_bit` / `group_valid` use XOR (even: XOR = 0; odd: XOR = 1). A *group* is a complete row or column **including its checking cell**.
- `encode(data)` appends row-parity bits, column-parity bits and the corner. The corner is the parity of the row-parity bits **and** of the column-parity bits; for even parity these always agree (tested on every 2×2, 2×3 and 3×3 data grid).
- `check` verifies all rows/columns; `syndrome` is the failed-row/failed-column pattern (what the receiver can see).
- `locate_single` returns the intersection **only** when exactly one row and one column fail, and documents that this names the changed cell only under the exactly-one-flip assumption.
- `two_flip_analysis` flips every pair and reports detection and ambiguity.
- **Verified facts on the audited 3×4 grid:** all 66 two-cell pairs are detected; **0 of 66** are uniquely correctable (27 distinct failure patterns, each shared by at least two pairs); relations split 18 same-row / 12 same-column / 36 different; all 12 single flips (including check cells and the corner) are located and corrected; 72 three-flip patterns can mimic "one failed row + one failed column".
- **On "66".** The 66 pairs are over **all 12 transmitted cells**, matching the audit. Restricted to the 6 data cells there are 15 pairs, all detected as well. The visuals say "all 66 pairs on this grid" and never claim 2D parity corrects two-bit errors.

## 5. Visual states supported

| Brief state | Where it appears |
|---|---|
| 1 Normal grid | C2.2-M01, C2.3-M01, C2.4-M01 |
| 2 Parity construction | C2.2-M02/M03/M04 (cells and checks fill in; `?` while the learner is asked) |
| 3 Error introduced | `changed` (Δ, solid outline) in C2.2-M05 and every C2.4 move |
| 4 Parity checking | ✓/✗ chip with the count of 1s per row/column; failed lines hatched |
| 5 Error localization | `located` (◎) at the failed-row/column intersection, C2.3-M03 |
| 6 Error correction | before/after panels, `corrected` (✓), C2.3-M04 |
| 7 Two-bit error | two `changed` cells and the resulting pattern, C2.4-M02–M04; summary table C2.4-M05 |

Meaning is never colour alone: each state has a symbol, a border style, and visually-hidden text. No animation is used, so reduced-motion needs no special case.

## 6. Integration — 60 of 60 moves

| Subsection | What was built |
|---|---|
| **C2.1** (20) | Bit-position frames with a parity cell, ones count and PASS/FAIL. M02 no longer shows the position-1 alternative (belongs to M05). M04 = three-case table; M05 = the two same-FAIL frames. |
| **C2.2** (20) | Data grid → row parity → column parity (corner slot not yet added) → complete grid with corner → received grid with seven checks. P3: correct vs incorrect row bits, a one-column demo, corner 1 vs 0. |
| **C2.3** (20) | Valid grid → received grid → checks → intersection → before/after correction → assumption card. |
| **C2.4** (20) | Original vs received grid for same row / same column / different rows & columns; P3 two- and three-panel comparisons; summary table with the number of pairs that fit each pattern. |

**C2.3 hidden-answer mode (the key requirement) [V][R].** At the question stage the model contains no `changed`/`located`/`corrected` flag, no explanation, no answer key (`changed_position`, `corrected_grid`…), and `fixed_cases` is empty. M02: the checks are pending; M03: the failed groups are shown (the question states them) but the intersection is not marked; M04: only the cell the question names is marked `selected` and the "after" grid is absent; M05: no assumption card. In the live DOM, `is-located` appeared only after the learner's reply, on every guided move (checked in the real app for all 20 P2 moves).

## 7. P3 contrasts — 11 improved

C2.1-M02 (one flip vs two), C2.2-M01 (one overall check vs separate groups), C2.2-M02 (correct vs incorrect row bits), C2.2-M03 (correct vs incorrect column bit), C2.2-M04 (corner 1 vs 0), C2.3-M01 (instructor vs receiver view), C2.3-M03 (one overall check vs paired clues), C2.3-M04 (corrupted vs corrected), C2.4-M01 (single vs 2D checking), C2.4-M02 (same row vs same column), C2.4-M03 (all three arrangements). Side by side on desktop, stacked under ~15 rem. No comparison was added where there is no comparison objective.

## 8. The 14 moves that had no visual — all addressed

C2.1-P1/P2-M04 (case table), C2.1-P1/P2-M05 (two same-FAIL frames), C2.1-P3-M03/M04/M05, C2.3-P1/P2/P3-M05 (grid + assumption card), C2.4-P1/P2-M05 (summary table), C2.4-P3-M04/M05. Each uses the simplest representation (a frame, a small table or a card), not a full grid, where that is enough.

## 9. Files

**New (9):** `runtime/parity_grid.py`, `runtime/controlled_c2_visuals.py`, `templates/partials/session/parity_grid.html`, `…/parity_grid_styles.html`, `tests/test_parity_grid_math.py`, `tests/test_c2_visual_model.py`, `tests/test_c2_visual_rendering.py`, `tests/test_c2_visual_journey.py`, `tests/test_c2_visual_layout_browser.py`.
**Modified (5):** `runtime/controlled_executor.py` (+21: `has_visual`, C2 descriptor), `runtime/ai.py` (1 line: gate `move["visual"]` → `has_visual(move)`, behaviourally identical outside C2, proven for all 127 non-C2 moves), `templates/partials/session/controlled_c11_visual.html` (+new branch, old card kept as fallback), `templates/partials/session_main.html` (emit styles once), `tests/test_unified_c1_c4_visuals.py` (retired the old C2.3-card assertion; C3 assertions intact).
**Not touched:** the four protected Master Console files (byte-identical), the C2 contract, the assessment bank, prompts, C1, migrations.

## 10. Remaining limitations (honest list)

1. **C2-004 is only partly closed.** The visual no longer reveals the cell at the question stage. But (a) C2.3 reuses the *same* corrupted cell (R1C2) that C2.2-M05 already showed as changed, so a learner who remembers it knows the answer; (b) the authored `exact_delivery` for C2.3-P1-M02 names R1C2 and the Tutor may say it in words. Both are content/prompt matters that need a contract change (use a different cell in C2.3) and approval. **[I]**
2. **Tutor wording is model-generated and not controlled by the visual layer; no real Tutor/Judge output was tested [U].**
3. **C2-005 (no fact check of delivered numbers/learner replies; C1-style Judge checks) is untouched** — out of Phase 2 scope.
4. **Dense moves (C2-010) are not rebalanced;** the visuals help but the Tutor text load is unchanged (Phase 3).
5. **Old sessions** keep the previous card; only newly created messages carry the grid model.
6. **Below ~340 px** the full grid scrolls inside its own keyboard-focusable region (the page itself never overflows). The grid needs ≈232 px; the real page offers 280 px at 390 px and 250 px at 360 px.
7. **Odd 2-D parity is not shown** (undefined for this 2×3 block, see §2).
8. **Screen readers were not run;** accessibility is verified at markup level (semantic tables, scope headers, captions, per-cell and per-check hidden text).
9. **The dev Docker site on 18090 still runs the previous image;** these changes are visible only in a rebuilt or locally-run app.
10. **"Parity syndrome"** is shown as the failed-row/column pattern; no separate bit-vector view was added.

## 11. Issue register after Phase 2

| ID | Status |
|---|---|
| C2-001 no real grid | **Resolved** [V][R] |
| C2-002 P3 contrasts one-sided | **Resolved** (11/11) |
| C2-003 assessment CSS | Resolved in Phase 1 |
| C2-004 changed cell revealed | **Partly resolved** (see §10.1) |
| C2-005 no fact check / Judge hardening | Open (P1) |
| C2-006 C2.1 no PASS/FAIL | **Resolved** |
| C2-007 later-move preview | **Resolved** |
| C2-008 P2 prompt leaks data | **Resolved** |
| C2-009 14 moves without visual | **Resolved** |
| C2-010 dense moves | Open (P2) |
| C2-011/012/013 assessment items, coverage, calibration | Open (P2) |
| C2-014 test gaps | **Substantially resolved** for C2 visuals (391 new tests incl. concealment and layout) |
| C2-015 stale metadata · C2-016 whitespace send · C2-017 precision notes · C2-018 no P1/P3 action · C2-020 favicon · C2-021 multi-part questions | Open (P3) |
| C2-019 visual consistency | **Resolved** for C2 visuals |

**Open after Phase 2: P1 = 2 (C2-005, C2-004 remainder) · P2 = 4 (C2-010, 011, 012, 013) · P3 = 6 (C2-015, 016, 017, 018, 020, 021).**
