# C2-004 Contract Change Proposal — an independent C2.3 error-localization example

**Status: PROPOSAL ONLY. The active C2 contract, the assessment bank and every live prompt are unchanged. Nothing here may be implemented without explicit approval.**

*Branch `integration/c1-master-console`, HEAD `3a3da19`. Verification below was run against an in-memory COPY of the contract; the contract file on disk was not modified (its hash is still `11f96f6c…`, id `EKAGRAAI_CONTROLLED_C2_V2`).*

Labels: **[V]** verified directly (code, computation) · **[I]** inference · **[U]** not testable without a real model.

---

## 1. The problem [V]

### 1.1 The learner meets the same example twice
| | C2.2 (teaching, move M05) | C2.3 (the localization question) |
|---|---|---|
| Changed cell | R1C2 (0→1) | **R1C2 (0→1)** |
| Received grid | 1110 / 0101 / 1111 | **1110 / 0101 / 1111** |
| Failed groups | R1, C2 | **R1, C2** |

C2.2-M05 *tells* the learner "Row 1 and column 2 fail" and names the changed cell. C2.3-P2-M02 then asks "In the received grid 1110 / 0101 / 1111, which complete row fails first? Which complete column fails?" — a question the learner can answer from memory of the previous subsection, not by counting. C2.3-M03 (intersect) and M04 (correct) depend on M02, so one remembered fact answers the whole sequence. The learning objective (O02/O03: find the failed groups, locate by intersection) is therefore not demonstrated by the learner in any pedagogy.

### 1.2 Where the answer is exposed (measured on the real builders, not inferred)
1. **Learner memory (cross-subsection repeat).** Identical example, above.
2. **Authored text.** The cell R1C2 appears in **14** `exact_delivery` fields (8 in C2.3, 3 in C2.2, 3 in C2.4 as part of other cases) and in **2** `completion_evidence` fields: C2.3-P2-M03 and C2.3-P2-M04.
3. **Tutor prompt at the question stage.** The first guided turn (empty dialogue, `first_guided_question_turn: true`) already contains the answer:
   - C2.3-P2-M02: `receiver_corruption.changed_position = R1C2` and `received_grid`;
   - C2.3-P2-M03: `changed_position`, `localized_position = R1C2`, **and** `delivery_requirement` (the authored `completion_evidence`) which literally says "the R1C2 intersection";
   - C2.3-P2-M04: `correction = reverse_received_value_1_to_0`, `corrected_grid`, and `delivery_requirement` naming R1C2;
   - C2.3-P2-M05: `localized_position`.
   The only protection today is one sentence in the system prompt ("ask the single authored question without revealing its answer").
4. **Visuals and stored descriptors.** Closed in Phase 2: at the question stage the stored model has no `changed`/`located`/`corrected` flag, no note, empty `fixed_cases`.

### 1.3 It is wider than C2.3 [V]
13 of the 20 P2 moves send answer-bearing facts to the Tutor at the question stage (C2.1-M02–M05: result/count; C2.2-M02/M03/M04: the parity bits being asked; C2.2-M05, C2.3-M02–M05, C2.4-M05). That is a separate, recommended extension (§7, Tier 3); this proposal's required scope is C2.3.

---

## 2. Proposed replacement example

| | Current | **Proposed** |
|---|---|---|
| Changed cell | R1C2 (0→1) | **R2C3 (0→1)** |
| Original (valid) grid | 1010 / 0101 / 1111 | 1010 / 0101 / 1111 *(unchanged)* |
| Received grid | 1110 / 0101 / 1111 | **1010 / 0111 / 1111** |
| Failed groups | R1, C2 | **R2, C3** |
| Passing groups | R2, R3, C1, C3, C4 | **R1, R3, C1, C2, C4** |
| Intersection / correction | R1C2: reverse 1→0 | **R2C3: reverse 1→0** |

### 2.1 Mathematical verification [V]
Computed by `parity_grid` (even parity) and re-checked by the loader invariants on the modified copy:
- Original grid valid: all 7 groups even.
- Flipping R2C3 gives **1010 / 0111 / 1111**; row ones **[2, 3, 4]**, column ones **[2, 2, 3, 2]**: only **row 2 (3 ones)** and **column 3 (3 ones)** fail; the other five groups pass.
- Exactly one failed row and one failed column → intersection **R2C3**, unique; reversing it (1→0) restores the original grid; all seven groups pass again.
- Under the exactly-one-flip assumption every one of the 12 cells has a distinct failure pattern, so the example is not special.
- All **120** visual models (60 moves × 2 stages) build against the modified contract; the offline fact checker finds **no** wrong claim in the proposed C2.3 text; the loader's 60-move / id / reference invariants hold.
- Contract hash of the modified copy: `59dec635b310ffd6…` (old `11f96f6c7f717898…`).

### 2.2 Why this cell (alternatives were computed)
| Cell | Value | Failed groups | Shares a failed group with the C2.2 example? | Used in C2.4 cases? | Verdict |
|---|---|---|---|---|---|
| R1C1 | 1→0 | R1, C1 | yes (R1) | yes | rejected |
| R1C3 | 1→0 | R1, C3 | yes (R1) | no | rejected: row memory still helps |
| R2C1 | 0→1 | R2, C1 | no | **yes** | rejected: reused in C2.4 |
| R2C2 | 1→0 | R2, C2 | yes (C2) | yes | rejected |
| **R2C3** | 0→1 | **R2, C3** | **no** | **no** | **recommended** |
| R2C4 (row-parity cell) | 1→0 | R2, C4 | no | no | alternative B |
| R3C3 (column-parity cell) | 1→0 | R3, C3 | no | no | alternative B |

**Pedagogical justification.**
1. *Disjoint failures.* R2C3 shares **neither** a failed row nor a failed column with the C2.2 example, so no remembered fact answers M02; the learner has to count. (A cell that shares even one group, e.g. R1C3, lets memory pre-answer half of M02.)
2. *Distinct from C2.4.* The two-flip cases use R1C1, R1C2, R2C1, R2C2 (the top-left block). R2C3 appears in none, so C2.4 does not reuse the C2.3 example either.
3. *Same difficulty.* A data cell with the same flip direction (0→1) keeps C2.3 at the same level as before; the change removes a shortcut, not adds a concept.
4. *Why not a checking cell as the main example (alternative B).* Objective C2.3.O03 requires the learner to know the changed cell **may** be a check cell. That is currently stated in text only. A check-cell example (R2C4/R3C3) would show it concretely, but as the *first* localization example it adds a conceptual leap on top of the intersection idea. Recommendation: use R2C3 as the main example and keep the check-cell scope as authored text (already present in M03); a second, check-cell example is a possible later enhancement, not part of this change.
5. *Sequence.* The new example is introduced as **a new transmission** of the same valid grid (see M01 wording), so the learner is not misled into thinking it is the earlier received grid.

---

## 3. Affected move IDs and contract fields

**Fields in `controlled_c2_contracts.json`:**
- `fixed_cases.C2.3.receiver_corruption`: `changed_position`, `change` (unchanged value `0_to_1`), `received_grid`, `failed_groups`.
- `fixed_cases.C2.3.localized_position`.
- `subsections.C2.3.moves_by_pedagogy.*.exact_delivery` and `completion_evidence` of the moves below.

**Moves changed (11 moves, 14 fields):** C2.3-P1-M01, P1-M02, P1-M03, P1-M04; C2.3-P2-M02, P2-M03, P2-M04; C2.3-P3-M01, P3-M02, P3-M03, P3-M04.
**Moves unchanged:** C2.3-P2-M01, all three M05 (they contain no cell-specific text). **No change** to C2.1, C2.2, C2.4, to move IDs, counts, `required_content_refs`, `learner_response_policy`, hints or fallbacks (other than the example values inside them), or to the content legend. `completion_evidence` of C2.3-P2-M03/M04 is reworded **without any coordinate**.

Full before/after text for every changed field is in Appendix A.

---

## 4. Expected learner experience

| | Before | After |
|---|---|---|
| P1 (worked) | Sees R1C2 corrupted in C2.2, then the identical example in C2.3 ("didn't we do this?") | Sees a new transmission with a different failure; the worked localization is genuinely new |
| **P2 (guided)** | M02: "which row/column fails?" — answerable from memory of C2.2; M03/M04 follow trivially | The learner must count 1s per row/column for a grid they have not seen; the intersection and correction follow from their own result |
| P3 (contrast) | Intact vs corrupted grid is the C2.2 grid again | A new corrupted grid; the contrast is with the valid grid they know |
Overall: P2 becomes a real independent attempt; P1/P3 gain a fresh example. All three pedagogies receive the same new example.

## 5. Effects on Tutor and Judge

**Contract-only change (this proposal):**
- The Tutor/Judge *facts* change value (R1C2 → R2C3, new grid and failed groups), so the pinned `PROMPT_FACTS_SHA256` (a Phase 2 guard test) changes and must be updated knowingly.
- `completion_evidence` of M03/M04 no longer names the cell, removing that leak from the Tutor/Judge card.
- The Tutor and Judge prompt **templates, schemas and rules are unchanged**; no code change.

**NOT solved by the contract change alone (needs separate approval, Tier 2):** at the question stage the Tutor context still contains `changed_position`, `localized_position`, `correction`, `corrected_grid` (see 1.2.3) for C2.3-P2-M02–M05. Proposed: stage-aware context in `tutor_prompt` — on the first guided turn withhold the answer-bearing keys; restore them after the learner replies (the Tutor needs them to explain). This changes live prompt context, so it is research-relevant and kept separate. The Judge is unaffected (it reviews delivered text with full facts, after the fact).

**Unverified [U]:** how a real model behaves with the reduced context cannot be tested without a provider.

## 6. Assessment implications [V]
- **Bank unchanged.** Flipped single cells: Set A MCQ2 = R1C2, Set B = R2C1, Set C = R1C3 — none is R2C3. (Set A's R1C2 equals the C2.2 example, which is audit item C2-011 and unaffected.)
- R2C3 appears only inside two-flip cases of Sets A and B's subjective item, on different grids; coordinates repeat inevitably across eight cells and are not the same example.
- No grading, scoring or rubric change.

## 7. Research-design implications
**What stays identical:** the 60-move structure, move IDs, `required_content_refs`, response policies (P1 `model` / P2 `guided` / P3 `compare`), one learner interaction per P2 move, hint/fallback structure, no mastery gate, Judge decision rules, telemetry events and schemas.
**What changes:** the C2.3 *example content*, identically in all three pedagogies, so the between-pedagogy comparison stays balanced.
**Material effects to flag:**
1. P2's C2.3-M02 becomes harder (the memory shortcut is removed). P2 learners' C2.3 responses and the dependent M03/M04 behaviour will not be comparable with sessions run on contract V2.
2. Data comparability: every Tutor/Judge message records `pilot_contract_sha256` and each progress state records `contract_id`/`contract_sha256`, so V2 and V3 sessions are separable. **[I]** The research export serialises message rows; I did not re-verify that it includes the trace field in this phase.
3. **In-flight sessions [V].** A persisted session whose stored hash differs from the loaded contract raises `persisted controlled contract differs from current section contract` (`controlled_executor.active_move`). An in-place edit would therefore strand any participant who is *currently inside C2*. Sessions that have not yet reached C2 should be unaffected, because their C2 state is created on arrival **[I: inferred from `initial_state`, not tested]**.
4. Tier 2 (context withholding) alters what the Tutor is told and may change its first-turn wording; it deserves its own approval and, ideally, a small budgeted real-model check.

## 8. Versioning and hash — options
| Option | What it means | Cost / risk |
|---|---|---|
| **A. New file, side-by-side (recommended)** | Keep V2 as `controlled_c2_contracts_v2.json`; add V3 (`EKAGRAAI_CONTROLLED_C2_V3`); `contract("C2")` returns V3 for new sessions and V2 for sessions whose persisted `contract_id` is V2 | A small loader change (select by persisted id); no stranded sessions; clean provenance. Needs its own tests |
| B. In-place edit + bump id | One file, new id/hash | Simple, but strands in-flight C2 sessions → needs a maintenance window with no participants inside C2 |
| C. In-place edit, no bump | — | **Not recommended**: same id, different content; breaks provenance |

Whichever is chosen: bump the contract id, update the pins in `tests/test_c2_phase3_pedagogy.py` (id, sha256), and update `PROMPT_FACTS_SHA256` in `tests/test_c2_visual_model.py`.

## 9. Required regression tests
**Already prepared in Phase 3 (they will change state deliberately):**
- `test_proposed_example_is_mathematically_valid_and_independent_of_the_c2_2_example` and `test_visual_layer_follows_each_subsections_own_corruption_case` — pass today against the copy; they pin the intended end state.
- Strict expected-failures that will **XPASS (and so must be un-marked)** once approved work lands: `test_TARGET_c2_3_example_is_independent_of_the_c2_2_example`, `test_TARGET_c2_3_authored_requirements_do_not_name_the_cell` (contract change); `test_TARGET_c2_3_question_stage_prompt_does_not_contain_the_answer` (Tier 2).
- `test_the_real_contract_is_still_the_original_example` flips and is replaced by its V3 counterpart.
**To add with the change:** loader test that V2 and V3 sessions each load their own contract; an engine test that a V2 session mid-C2 continues; fact-check of every V3 C2.3 text (already clean on the copy); the full 60-move journey for P1/P2/P3; the Phase 2 visual and layout suites; the Phase 1 assessment suite; C1/C3/C4 suites.

## 10. Decision requested
1. Approve the example (**R2C3**) or choose alternative B (check cell) — and the "new transmission" framing in P1-M01/P3-M01.
2. Choose the versioning option (**A recommended**).
3. Separately approve (or decline) **Tier 2** question-stage context withholding for C2.3-P2-M02–M05.
4. Separately approve (or decline) the **Tier 3** extension to the other nine P2 moves.

---

## Appendix A — before/after of every changed field (generated from the verified in-memory change)

### C2.3-P1-M02 — `exact_delivery`

- **Before:** Flip R1C2 0→1: received grid 1110 / 0101 / 1111. Row 1 and column 2 fail; all other complete groups pass.
- **After:** Flip R2C3 0→1: received grid 1010 / 0111 / 1111. Row 2 and column 3 fail; all other complete groups pass.

### C2.3-P1-M03 — `exact_delivery`

- **Before:** Failed row 1 and column 2 intersect at R1C2. This identifies the changed cell only under the exactly-one-error assumption; the changed cell may also be a row, column or corner check-bit cell.
- **After:** Failed row 2 and column 3 intersect at R2C3. This identifies the changed cell only under the exactly-one-error assumption; the changed cell may also be a row, column or corner check-bit cell.

### C2.3-P1-M04 — `exact_delivery`

- **Before:** At R1C2 reverse 1→0. Grid returns to 1010 / 0101 / 1111; all seven complete groups pass.
- **After:** At R2C3 reverse 1→0. Grid returns to 1010 / 0101 / 1111; all seven complete groups pass.

### C2.3-P2-M02 — `exact_delivery`

- **Before:** Ask: “In the received grid 1110 / 0101 / 1111, which complete row fails first? Which complete column fails?” Hint: “Count the 1s in each complete row, then in each complete column, including the checking-bit row and column.” Fallback: Explain that row 1 and column 2 fail, while row 2, the bottom row, and columns 1, 3 and 4 pass. Continue to the next move regardless of the response.
- **After:** Ask: “In the received grid 1010 / 0111 / 1111, which complete row fails first? Which complete column fails?” Hint: “Count the 1s in each complete row, then in each complete column, including the checking-bit row and column.” Fallback: Explain that row 2 and column 3 fail, while row 1, the bottom row, and columns 1, 2 and 4 pass. Continue to the next move regardless of the response.

### C2.3-P2-M03 — `exact_delivery`

- **Before:** Ask: “Which cell lies at the intersection of failed row 1 and failed column 2?” Hint: “Use the row label and column label together to identify one grid position.” Fallback: Identify R1C2 as the intersection. Explain that it identifies the changed cell only under the stated exactly-one-transmitted-cell-flipped assumption. The possible position may be a data cell or any checking-bit cell, including the corner. Continue to the next move regardless of the response.
- **After:** Ask: “Which cell lies at the intersection of failed row 2 and failed column 3?” Hint: “Use the row label and column label together to identify one grid position.” Fallback: Identify R2C3 as the intersection. Explain that it identifies the changed cell only under the stated exactly-one-transmitted-cell-flipped assumption. The possible position may be a data cell or any checking-bit cell, including the corner. Continue to the next move regardless of the response.

### C2.3-P2-M03 — `completion_evidence`

- **Before:** One learner response opportunity and correct Tutor explanation of the R1C2 intersection, conditional assumption and checking-cell scope; hint only if needed.
- **After:** One learner response opportunity and correct Tutor explanation of the intersection cell, conditional assumption and checking-cell scope; hint only if needed.

### C2.3-P2-M04 — `exact_delivery`

- **Before:** Ask: “The received value at the identified position R1C2 is 1. Under the exactly-one-error assumption, what should the receiver do?” Hint: “A bit flip changes 0 to 1 or 1 to 0; reverse the received value.” Fallback: Explain that reversing 1 to 0 restores the valid example grid 1010 / 0101 / 1111. Recheck all seven complete groups and show that they pass. Continue to the next move regardless of the response.
- **After:** Ask: “The received value at the identified position R2C3 is 1. Under the exactly-one-error assumption, what should the receiver do?” Hint: “A bit flip changes 0 to 1 or 1 to 0; reverse the received value.” Fallback: Explain that reversing 1 to 0 restores the valid example grid 1010 / 0101 / 1111. Recheck all seven complete groups and show that they pass. Continue to the next move regardless of the response.

### C2.3-P2-M04 — `completion_evidence`

- **Before:** One learner response opportunity and correct Tutor explanation of reversing R1C2 and rechecking all seven complete groups; hint only if needed.
- **After:** One learner response opportunity and correct Tutor explanation of reversing the located cell and rechecking all seven complete groups; hint only if needed.

### C2.3-P3-M01 — `exact_delivery`

- **Before:** Compare 1010 / 0101 / 1111 with 1110 / 0101 / 1111 after R1C2 changes 0→1. Receiver initially does not know the position. The receiver sees its received complete grid; the instructor presents both grids to demonstrate the change. All 12 positions, including checking bits, are eligible to flip.
- **After:** Compare 1010 / 0101 / 1111 with 1010 / 0111 / 1111 after R2C3 changes 0→1. Receiver initially does not know the position. The receiver sees its received complete grid; the instructor presents both grids to demonstrate the change. All 12 positions, including checking bits, are eligible to flip.

### C2.3-P3-M02 — `exact_delivery`

- **Before:** For 1110 / 0101 / 1111, row 1 and column 2 fail; row 2, bottom row and columns 1,3,4 pass.
- **After:** For 1010 / 0111 / 1111, row 2 and column 3 fail; row 1, bottom row and columns 1,2,4 pass.

### C2.3-P3-M03 — `exact_delivery`

- **Before:** One overall failure does not name a position. Failed row 1 and column 2 intersect at R1C2, identifying the cell if exactly one transmitted bit flipped; check-bit cells are included.
- **After:** One overall failure does not name a position. Failed row 2 and column 3 intersect at R2C3, identifying the cell if exactly one transmitted bit flipped; check-bit cells are included.

### C2.3-P3-M04 — `exact_delivery`

- **Before:** Compare 1110 / 0101 / 1111 with 1010 / 0101 / 1111 after R1C2 changes 1→0; all seven checks pass after correction.
- **After:** Compare 1010 / 0111 / 1111 with 1010 / 0101 / 1111 after R2C3 changes 1→0; all seven checks pass after correction.

### C2.3-P1-M01 — `exact_delivery`

- **Before:** Valid grid 1010 / 0101 / 1111. Assume exactly one transmitted cell has flipped; receiver initially does not know its position. The two data rows and three data columns occupy the top-left 2×3 block; the right and bottom edges contain transmitted checking bits including corner R3C4.
- **After:** Valid grid 1010 / 0101 / 1111. Consider a NEW transmission of this grid in which exactly one transmitted cell flips; receiver initially does not know its position. The two data rows and three data columns occupy the top-left 2×3 block; the right and bottom edges contain transmitted checking bits including corner R3C4.

### C2.3-P3-M01 — `exact_delivery`

- **Before:** Compare 1010 / 0101 / 1111 with 1010 / 0111 / 1111 after R2C3 changes 0→1. Receiver initially does not know the position. The receiver sees its received complete grid; the instructor presents both grids to demonstrate the change. All 12 positions, including checking bits, are eligible to flip.
- **After:** Compare the valid grid 1010 / 0101 / 1111 with 1010 / 0111 / 1111 after R2C3 changes 0→1. Receiver initially does not know the position. The receiver sees its received complete grid; the instructor presents both grids to demonstrate the change. All 12 positions, including checking bits, are eligible to flip.
