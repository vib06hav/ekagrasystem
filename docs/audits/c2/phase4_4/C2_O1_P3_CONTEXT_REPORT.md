# C2 O-1 P3 Context Completeness Report (Phase 4.4)

**Labels:** **[T]** automated test · **[S]** static audit script · **[J]** judgement · **[N]** not verified — needs the real-model dry run.

## 1. Method
`tools/research/audit_c2_display_vs_facts.py` renders each of the 60 V4 moves' visual at the complete stage and compares what the learner **sees** (grid rows, flagged cells, notes) with (a) the facts selected for the Tutor/Judge and (b) the move's action text. Finding that the authored move text itself is **not** part of the Tutor prompt (only the action description, the objectives, the visual descriptor and the facts are), a displayed value that is in neither the facts nor the action text is invisible to the Tutor. The raw output is noisy (placeholder cells, single bits), so every flagged move was classified by hand. Evidence: `evidence/o1_display_vs_facts_V4.{md,json}`.

## 2. Classification
| Move(s) | Learner sees | Tutor is given | Class | Action |
|---|---|---|---|---|
| **C2.3-P3-M01** | intact grid `1010/0101/1111` and received grid `1010/0111/1111`; the move text names R2C3 (0→1) | `initial_grid`, assumption-only `condition` | **Risk of incorrect Tutor explanation / prompt-fact problem.** The Tutor cannot know what changed; asked to contrast the grids it could invent a cell. Not derivable | **Fixed (V4):** `receiver_corruption` trimmed to `received_grid`, `changed_position`, `change` (no `failed_groups`: M02's content is not previewed) |
| **C2.3-P1-M04, C2.3-P3-M04** | reversal at R2C3, before/after grids and note | `correction` (1→0), `corrected_grid`, `condition` | **Context completeness problem:** which cell is reversed is not given (only derivable by diffing against a received grid the Tutor lacks) | **Fixed (V4):** `localized_position` added (already shown to that pedagogy at M03 and in M04) |
| C2.3-P2-M04 | same visual | question text already carries "R2C3" | Harmless (the cell reaches the Tutor through the guided question) | none |
| C2.3-P3-M05, C2.3-P1-M05, C2.3-P2-M05 | the example grids | `scope`, `condition`, `localized_position` | Harmless: the consolidation claims are conditional statements; the position is supplied | none |
| C2.2-P3-M02 | contrast rows `1011` / `0100` (wrong parity bits) with ones counts | `data_grid`, `row_parity_bits` | **Context completeness (derivable, low–moderate risk):** the incorrect rows follow by flipping the check bit and counting; a model could slip | **Not changed** [J]; test in the dry run (DR scenarios include C2.2-P3-M02) |
| C2.2-P3-M04 | contrast "corner = 0": `1110`, column `010` | complete grid, `complete_rows/columns`, `corner_parity_bit` | derivable, low risk | not changed; observed in the dry run |
| C2.4-P3-M02, M03 (and P1/P2 M02–M04) | flipped received grids | flipped positions + failed rows/columns | harmless: the Tutor's claims are about failed groups, which it is given | none |
| C2.1-M01 (frame `10110`), C2.2-P1/P2-M02–M04 | payload / complete rows / corner coordinate | frame, data grid + check bits | harmless omission (derivable by concatenation) | none |
| C2.2-P3-M01/M03 | `?` placeholder cells | — | harmless | none |
Similar cases elsewhere: the tool lists 26 moves (V3; 25 in V4 after the correction) with a displayed token absent from facts and action; all except the three fixed moves fall under the derivable/harmless rows above. After the fix the only residual at C2.3-P1/P3-M04 is the received grid `0111`, which the Tutor can reconstruct from the corrected grid, the position and the stated 1→0 reversal. **No** authored-content correction is justified; **two** prompt-fact corrections are.

## 3. The correction (V4 only, reproducible)
`prompt_policy.display_facts = true` plus `DISPLAY_FACTS` in `controlled_unified_prompts.py` (three entries). Builder rebuilt: V4 file `dfb9dc347cc99489fba81a2ef4fc10714c180d54f3f5126761cdd850697b8153`, canonical `75765cdffb847479b2ed619092dfc802e77d2a324773b7acaa43afdc5d5a2a53` (previously `e3ee2cb8…` / `73bcfa39…`); the registry pins were updated, and a different V4 file is still refused. V2/V3 byte-identical.
**Tests [T]** (`tests/test_c2_phase44_o1_display_facts.py`, 8 collected): the exact facts of the three moves; P1-M01/P2-M01 are not given the changed cell; P2-M04 unchanged; V3 untouched; **no premature evidence** (the C2-029 foreign-evidence audit is still 0/60); P3 stays non-interactive (`compare`, no hint ladder, no `?`). Earlier tests that pinned these facts were updated for exactly this declared difference.

## 4. P3 remains non-interactive
Unchanged: all 20 P3 moves `learner_response_policy = compare`, no `hint_ladder`, no `Ask`, no `?` in authored text; the correction adds Tutor **context**, not any learner-facing question or control.

## 5. Still to be tested with a real model [N]
Whether the Tutor (a) identifies the displayed values correctly, (b) explains the relation between visual and authored text, (c) avoids inventing missing information (especially C2.2-P3-M02/M04 contrast values), (d) does not contradict the grid, (e) stays compare-only (no questions). Scenarios DR-08/09/10 are designed for this; DR-10 (V3) is the control for the corrected facts.
