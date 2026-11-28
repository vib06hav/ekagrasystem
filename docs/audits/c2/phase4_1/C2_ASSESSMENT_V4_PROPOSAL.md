# C2 Assessment V4 Proposal (Option A, separately versioned) — **INACTIVE; AWAITING YOUR FINAL REVIEW**

The active bank (`11_FIXED_ASSESSMENTS/C2.json`, SHA-256 `43c73759…`) is **unchanged and still the only bank the runtime can load**. Everything below is a *candidate*: `src/solo_harness/studies/c2_assessment_bank_v2_candidate.json` (SHA-256 `cd6a5ec5…`), reproducible with `tools/research/build_c2_assessment_bank_v2.py --check`. This document supersedes the item text in `docs/audits/c2/phase4/C2_ASSESSMENT_CHANGE_PROPOSAL.md` (its option analysis stands; its sample items were revised for parallelism).
**Labels:** **[V]** recomputed by test/script · **[J]** judgement · **[U]** needs learners or a real Judge.

## 1. What is retained exactly
3 MCQs + 1 subjective per set; 1 point per MCQ; subjective 0/1/2/null; pass = ≥ 2 MCQ **and** subjective ≥ 1; frozen per attempt; options shuffled per learner; the scoring, randomisation and exposure sections are **byte-equal** to the active bank, and **SUB1 (prompt, rubric, anchors, calibration) is byte-equal in all three sets** (tested).

## 2. Versioning and set ids [V]
| | Active bank | Candidate |
|---|---|---|
| File | `v0.5/11_FIXED_ASSESSMENTS/C2.json` | `src/solo_harness/studies/c2_assessment_bank_v2_candidate.json` |
| `schema_version` | `ekagra.c2.fixed_assessment_bank.v1` | `ekagra.c2.fixed_assessment_bank.v2` |
| `bank_version` | (none) | `C2_BANK_V2` |
| Set ids | `C2-SET-A / B / C` | `C2B2-SET-A / B / C` |
| Status | content candidate, in use | `CANDIDATE__INACTIVE__NOT_LOADABLE_BY_THE_CURRENT_VALIDATOR__AWAITING_OWNER_APPROVAL` |
| Provenance | — | `supersedes` records the active file's SHA-256 |
**Inertness (tested):** the candidate sits outside the v0.5 study tree (so it does not change the study version identity); nothing in `runtime/` references it; `validate_fixed_bank` **rejects** it (schema and set ids), so it cannot be loaded by accident. **Activation would need**, at least: validator support for schema `.v2` and the new roles (`single_cell_localization_and_correction`, `parity_grid_construction`) and per-item verification of the new item types; bank loading by version; attempt metadata that records `bank_version` and set id (the fixed set id is already recorded in each package's metadata, so attempts are distinguishable by set id); the new rendering for MCQ3 options (multi-row text). These are implementation steps for a later, separately approved phase; **none was done.**
**Historical assessments:** frozen attempts keep their frozen snapshots (the active bank is untouched), so past data stays interpretable by set id (`C2-SET-*` vs `C2B2-SET-*`). The assessment bank is independent of the teaching contract version (verified: the assessment modules reference no contract or contract hash).

## 3. Items [V: every grid, key and distractor below was recomputed with the parity module]
#### Set A (`C2B2-SET-A`)

**MCQ1** (role `single_parity_even_flip_limitation`): A valid complete even-parity frame is transmitted. During transmission, the bits at positions 3 and 5 each flip. What does the receiver's single overall even-parity check report?  
Key: It passes, even though the received frame is corrupted.  *(changed: positions 3 and 5, was 2 and 5)*

**MCQ2** (role `single_cell_localization_and_correction`) — received grid `1100 / 1110 / 1010`  
The receiver checks every complete row and every complete column of the received grid below. Exactly one transmitted cell has flipped. Which statement gives the correct cell and the correct next step?

- A. The flipped cell is R3C1; reverse that bit.
- B. The flipped cell is R2C2; reverse that bit.
- C. The flipped cell is R2C1; reverse that bit.  ✔
- D. The flipped cell is R2C1; leave it, because the parity bits will fix it.

Working: failed R2, C1; intersection R2C1; received value 1; reversing gives `1100 / 0110 / 1010`.

**MCQ3** (role `parity_grid_construction`) — A sender writes the data bits in two rows (110 / 011), adds a row-checking bit to the end of each row, adds a column-checking bit under each data column, and adds a bottom-right cell that completes both the bottom row and the rightmost column. Every complete row and column must have an even number of 1s. Which complete grid is transmitted?

- A. `1100 / 0110 / 1011`
- B. `1100 / 0110 / 1010`  ✔
- C. `1101 / 0111 / 1010`
- D. `1100 / 0110 / 0100`

**SUB1:** unchanged (prompt, anchors and calibration identical to the active bank).

#### Set B (`C2B2-SET-B`)

**MCQ1** (role `single_parity_even_flip_limitation`): A valid complete even-parity frame is transmitted. During transmission, the bits at positions 1 and 4 each flip. What does the receiver's single overall even-parity check report?  
Key: It passes, even though the received frame is corrupted.  *(unchanged)*

**MCQ2** (role `single_cell_localization_and_correction`) — received grid `1011 / 1111 / 0110`  
The receiver checks every complete row and every complete column of the received grid below. Exactly one transmitted cell has flipped. Which statement gives the correct cell and the correct next step?

- A. The flipped cell is R1C3; reverse that bit.  ✔
- B. The flipped cell is R3C3; reverse that bit.
- C. The flipped cell is R1C4; reverse that bit.
- D. The flipped cell is R1C3; leave it, because the parity bits will fix it.

Working: failed R1, C3; intersection R1C3; received value 1; reversing gives `1001 / 1111 / 0110`.

**MCQ3** (role `parity_grid_construction`) — A sender writes the data bits in two rows (100 / 111), adds a row-checking bit to the end of each row, adds a column-checking bit under each data column, and adds a bottom-right cell that completes both the bottom row and the rightmost column. Every complete row and column must have an even number of 1s. Which complete grid is transmitted?

- A. `1001 / 1111 / 0111`
- B. `1000 / 1110 / 0110`
- C. `1001 / 1111 / 1000`
- D. `1001 / 1111 / 0110`  ✔

**SUB1:** unchanged (prompt, anchors and calibration identical to the active bank).

#### Set C (`C2B2-SET-C`)

**MCQ1** (role `single_parity_even_flip_limitation`): A valid complete even-parity frame is transmitted. During transmission, the bits at positions 2 and 3 each flip. What does the receiver's single overall even-parity check report?  
Key: It passes, even though the received frame is corrupted.  *(unchanged)*

**MCQ2** (role `single_cell_localization_and_correction`) — received grid `1111 / 0111 / 1100`  
The receiver checks every complete row and every complete column of the received grid below. Exactly one transmitted cell has flipped. Which statement gives the correct cell and the correct next step?

- A. The flipped cell is R3C2; reverse that bit.
- B. The flipped cell is R2C1; reverse that bit.
- C. The flipped cell is R2C2; leave it, because the parity bits will fix it.
- D. The flipped cell is R2C2; reverse that bit.  ✔

Working: failed R2, C2; intersection R2C2; received value 1; reversing gives `1111 / 0011 / 1100`.

**MCQ3** (role `parity_grid_construction`) — A sender writes the data bits in two rows (111 / 001), adds a row-checking bit to the end of each row, adds a column-checking bit under each data column, and adds a bottom-right cell that completes both the bottom row and the rightmost column. Every complete row and column must have an even number of 1s. Which complete grid is transmitted?

- A. `1111 / 0011 / 1100`  ✔
- B. `1111 / 0011 / 1101`
- C. `1110 / 0010 / 1100`
- D. `1111 / 0011 / 0010`

**SUB1:** unchanged (prompt, anchors and calibration identical to the active bank).

Distractor design (each is a computed, named misconception, proven wrong): **MCQ2** — right failed column but wrong row (`adjacent_row`); right failed row but wrong column (`adjacent_column`); right cell but "the parity bits will fix it" (`right_cell_wrong_action`). **MCQ3** — wrong corner (`corner_inverted`); odd parity for the row-checking bits (`odd_row_bits`); odd parity for the column-checking bits (`odd_column_bits`). The key is the only grid whose every complete row and column is even.

## 4. Evaluation against your criteria
| Criterion | Finding |
|---|---|
| **MCQ2: localization and correction** | Covers: identify failed row and column (C2.3.O02), locate the intersection (C2.3.O03), choose the correction (C2.3.O04), with the assumption as a stated premise. The correction is always **1 → 0**, like the C2.3 teaching case. |
| **MCQ3: construction** | One item exercises **row** parity bits, **column** parity bits and the **corner** together (C2.2.O03, O04, O05): the learner picks the one complete grid whose every group is even. It is a recognition (select) item, not free construction **[J]**. |
| **Row, column and corner coverage** | All three covered by MCQ3 (the Phase 4 draft asked only for the bottom row and missed the row-checking bits; fixed). |
| **Two-bit limitations** | SUB1, unchanged. **MCQ3-old (same-row detection) is dropped**, so C2.4 detection is assessed by SUB1 alone, which already covers all three arrangements. |
| **C2.3.O05 (assumption)** | **Not included as a scored item.** Reasons: the bank's own scope list excludes claims about what one failed row and column prove; the objective is relational (R-lean) and above the U→M target; and the Phase 4.1 change to P2-M05 now *teaches* it as a recall of the stated assumption, so assessing it would largely test M05. It is stated as a **premise** in MCQ2. **Recommendation: exclude, and revisit after a pilot.** This is your decision. |
| **Reuse of teaching examples** | None: no flipped cell is R1C2 or R2C3; no failed pair equals the C2.2 or C2.3 example pair; no data row is 101 or 010; no complete grid equals 1010/0101/1111 or ends in 1111; no distractor is a teaching cell (tested). Set A's MCQ1 (the only reused item) now flips positions 3 and 5 instead of 2 and 5. **This also removes the V3 collision** (R2 and C3 as a Set C distractor) and Set A's keyed pair equal to the C2.2 example. |
| **Difficulty consistency** | Parallel by construction (tested): same ones in the data grid (4), same corner (0), same flipped-cell type (a data cell), same correction (1→0), same four distractor categories, three different bottom rows, three different failed pairs. Equivalence is **not empirically established** (as in the active bank) **[U]**. |
| **Coverage vs the objectives** | Assessed objectives rise from **7 of 23** to **11 of 23** (C2.1.O02; C2.2.O03, O04, O05; C2.3.O02, O03, O04; C2.4.O01, O02, O04, O05): the five skills in your list are now all assessed. C2.2.O06 drops out of *direct* assessment (see 'What is lost'). Unassessed: C2.1.O01, O03–O05; C2.2.O01, O02, O06; C2.3.O01, O05, O06; C2.4.O03, O06. |
| **What is lost** | MCQ2-old's "which pair fails?" and MCQ3-old's same-row detection. C2.2.O06 (verify all complete groups) is now evidenced only implicitly (the learner must check every group to rule out the distractors in MCQ3, and diagnose in MCQ2) **[J]**. |
| **Pass-rate effect** | The pass rule is unchanged but the items are probably harder (construction is multi-step), so pass rates may fall **[J, unmeasured]**. |

## 5. SOLO alignment [J]
MCQ1 U→M (apply a rule to a new case) · MCQ2 M (combine two clues, then act) · MCQ3 M (several parity bits in sequence) · SUB1 M with relational content. Nothing relational is added; nothing is asked before it is taught.

## 6. Research implications
- A new bank version splits the C2 assessment record: attempts on `C2-SET-*` and `C2B2-SET-*` are **not comparable item-for-item**; analyses must key on the set id / bank version.
- The V4 teaching contract (hint ladder, reframed questions, demonstrations) and the new bank are **independent switches**. Using the new bank with V3 teaching is possible; the construction/localization items do match what V3 P2 learners practised.
- A pilot calibration (with the Judge calibration of C2-013) is recommended before research use.
- No change to scoring weights, pass threshold, progression logic or assessment timing.

## 7. Tests (`tests/test_c2_assessment_bank_v2_candidate.py`, 14) [V]
Active bank byte-identical; candidate reproducible; candidate rejected by the current validator and referenced by no runtime module; distinct set ids/version; format, scoring, randomisation, exposure and SUB1 equal to the active bank; MCQ1 changes only in Set A and still recomputes; MCQ2 (×3 sets): failed groups, intersection, correction restores a valid grid, correction 1→0, exactly one keyed option, two wrong-cell distractors, one wrong-action distractor, no teaching cell; MCQ3 (×3): exactly one valid grid among the options, data bits identical in every option; no teaching reuse; parallel profile; coverage of the taught skills. Plus the Phase 4 alignment tests (7).

## 8. Decisions requested
1. Approve Option A as built (the MCQ2/MCQ3 designs and the Set A MCQ1 change)?  2. Keep C2.3.O05 excluded?  3. Approve the names `C2B2-SET-*` / `C2_BANK_V2`?  4. A separate approved phase to add validator/loader/rendering support and a pilot calibration before any use?
