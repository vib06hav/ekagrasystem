# C2_BANK_V2 Validation Report (Phase 4.2)

**Status of C2_BANK_V2: loadable by explicit opt-in, INACTIVE, never the default.** The original bank (`C2_BANK_V1` label; `studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json`, SHA-256 `43c73759…`) is byte-identical and remains the only bank used unless a blueprint names another.
**Labels:** **[V]** verified by script/test · **[J]** judgement · **[U]** needs learners.

## 1. What was implemented (all in `runtime/fixed_assessment.py` + two template/CSS edits)
| Piece | Behaviour |
|---|---|
| `validate_c2_bank_v2` | Strict: schema `ekagra.c2.fixed_assessment_bank.v2`, `bank_version == C2_BANK_V2`, status must start with `CANDIDATE`, study/transition, scoring (1 point/MCQ, SUB1 0/1/2/null) unchanged, exactly sets A/B/C with ids `C2B2-SET-*`, roles per slot, 4 options A–D, key text equals option text, **no answer-bearing field in the public question**. Recomputes every fact from parity rules; trusts no authored verdict. MCQ1 reuses the original two-flip check; MCQ2 and MCQ3 have new checks (§3). SUB1 passes through the original `_verify_subjective_case`. |
| Old validator | `validate_fixed_bank(bank,"C2")` still **rejects** v2 (schema/ids): unchanged and tested. Malformed v2 banks are rejected by 22 parametrised mutations, each for the intended reason [V]. |
| Version registry | `resolve_bank_version(section, requested)`: `None` → section default (`C2_BANK_V1`; other sections have a single unversioned bank); unknown → `FixedAssessmentError`; a C2 version for another section → error. **No fallback** in either direction. |
| Candidate loading | `load_candidate_bank` reads the file shipped in the package and refuses it unless its bytes match the **pinned SHA-256**; editing the candidate therefore needs a deliberate code change. |
| Explicit selection | `blueprint["assessment_bank_version"]`. Nothing in the study compiler, the compiled study or the Master Console sets it, so every ordinary session resolves to the original bank. The choice is independent of the teaching contract (no contract parameter or reference; tested). |
| Metadata (frozen with each attempt, in `frozen_metadata_snapshot`) | `assessment_schema_version`, `assessment_bank_version`, `assessment_set_id`, `assessment_bank_sha256` (+ the existing `fixed_set_id`, `fixed_bank_source_hash`) and `assessment_bank_status` (`ACTIVE_DEFAULT` / `CANDIDATE_EXPLICIT_OPT_IN`). The **frozen snapshot identity** is the existing `frozen_package_fingerprint` (SHA-256 of public+private+metadata). These fields are now written for C2 on **new** attempts only; attempts frozen earlier carry none of them, which analysts must read as "original bank, v1 schema" (their `fixed_bank_source_hash` is `43c73759…`). |
| MCQ3 rendering | `partials/session_main.html`: an option whose text is 2+ equal-length (≥3) rows of 0/1 separated by ` / ` is rendered as a stacked monospace block; every other option is byte-identical markup. CSS in `assessment_styles.html` uses the theme variables. |

## 2. Deviations and limits — please read
1. **Not embedded in the compiled study snapshot.** The module's docstring says banks are embedded in the compiled snapshot. Doing that for V2 would mean changing the compiler/study identity. Instead the candidate is read from the package at freeze time and **hash-pinned**; the frozen attempt then carries a full copy (public + private) plus the hash, so it is self-contained afterwards. [J]
2. **No operator-facing switch.** Exposing the selector through settings or the Master Console would touch `config.py`/`web.py` (protected) or Master Console code (out of scope). Selection today is a blueprint field only; a pilot would need a separate approved change. This is a limit, not a blocker, and it keeps the candidate unreachable by accident.
3. The candidate file's own `status` text still says `…NOT_LOADABLE_BY_THE_CURRENT_VALIDATOR…`. It is now stale but harmless; it was not edited because the file is hash-pinned and part of the audit chain. A future activation decision should republish it with a new pin.
4. Python 3.11 was used to run the tests (no 3.12 on the machine); see the regression report.

## 3. Mathematical and structural verification [V]
Independent re-computation (`tools/research/verify_c2_bank_v2.py`, which re-implements parity and does not import the runtime validator) — **0 failures**:
- **MCQ1** (each set): sent frame has even parity; the two flips give the stated received frame; the count of 1s is even → the overall check **passes** though the frame is corrupt; stem names the flipped positions; key text correct; the three distractors (fails / identifies positions / corrects) are false.
- **MCQ2**: public grid equals the oracle received grid; received = valid grid with exactly one flip; exactly one failed row and one failed column; their intersection is the flipped cell; received value and the correction (reverse 1→0) are right; **reversal reconstructs the valid grid and every one of the 7 groups passes**; exactly one option names the right cell **and** the right action; the other three are right-cell/wrong-action, adjacent-row, adjacent-column (the documented misconceptions); the stem states the single-flip assumption.
- **MCQ3**: the completion of the data bits (row bit per row, column bit per column, corner) equals the key; every row and every column of the key is even (incl. corner); all four options keep the data bits; **exactly one option is a fully valid grid**; each distractor fails the expected groups — `corner_inverted` (R3, C4), `odd_row_bits` (R1, R2), `odd_column_bits` (R3, C1–C3).
- **Across sets**: SUB1 prompt, rubric, anchors, calibration and resolved case are **byte-identical** to the original in all three sets; no teaching example is reused (rows 101/010, grid 1010/0101/1111, cells R1C2/R2C3 in MCQ2); same roles and four options in every set (parallel structure); public snapshots contain no key, oracle, role or feedback; shuffling never changes correctness (25 freezes per set per bank, tested).

### Every set and item
| Set | Item | Case | Working | Result | Option / misconception | Checks |
|---|---|---|---|---|---|---|
| C2B2-SET-A | MCQ1 | frame `101101` → positions 3,5 → `100111` | ones 4 → 4 (even) | check **passes** | key = 'It passes, even though the received frame is corrupted.' PASS; distractors: A: It fails (false: two flips keep the count of 1s even); C: It identifies both positions (false: one pass/fail bit cannot locate); D: It corrects both bits (false: parity detects, never corrects here) | PASS PASS PASS PASS |
| C2B2-SET-A | MCQ2 | grid `1100 / 1110 / 1010` | failed R2, C1 → cell **R2C1**, received 1 → reverse to 0 | reconstructed `1100 / 0110 / 1010` valid | — | PASS PASS PASS PASS PASS PASS |
| | | option A: The flipped cell is R3C1; reverse that bit. | | | right_column_wrong_row (adjacent_row) | PASS |
| | | option B: The flipped cell is R2C2; reverse that bit. | | | right_row_wrong_column (adjacent_column) | PASS |
| | | option C: The flipped cell is R2C1; reverse that bit. | | | CORRECT | PASS |
| | | option D: The flipped cell is R2C1; leave it, because the parity bits will fix it. | | | right_cell_wrong_action (the parity bits do not repair a bit) | PASS |
| | | exactly one correct option | | | 1 | PASS |
| C2B2-SET-A | MCQ3 | data `110 / 011` | row bits ['0', '0'], column bits `101`, corner `0` | complete `1100 / 0110 / 1010`, 7 groups even | — | PASS PASS PASS |
| | | option A: `1100 / 0110 / 1011` | data preserved: True | failing groups: ['R3', 'C4'] | corner_inverted | PASS |
| | | option B: `1100 / 0110 / 1010` | data preserved: True | failing groups: none | CORRECT | PASS |
| | | option C: `1101 / 0111 / 1010` | data preserved: True | failing groups: ['R1', 'R2'] | odd_row_bits | PASS |
| | | option D: `1100 / 0110 / 0100` | data preserved: True | failing groups: ['R3', 'C1', 'C2', 'C3'] | odd_column_bits | PASS |
| | | exactly one fully valid grid | | | 1 | PASS |
| C2B2-SET-B | MCQ1 | frame `110011` → positions 1,4 → `010111` | ones 4 → 4 (even) | check **passes** | key = 'It passes, even though the received frame is corrupted.' PASS; distractors: A: It fails (false: two flips keep the count of 1s even); C: It identifies both positions (false: one pass/fail bit cannot locate); D: It corrects both bits (false: parity detects, never corrects here) | PASS PASS PASS PASS |
| C2B2-SET-B | MCQ2 | grid `1011 / 1111 / 0110` | failed R1, C3 → cell **R1C3**, received 1 → reverse to 0 | reconstructed `1001 / 1111 / 0110` valid | — | PASS PASS PASS PASS PASS PASS |
| | | option A: The flipped cell is R1C3; reverse that bit. | | | CORRECT | PASS |
| | | option B: The flipped cell is R3C3; reverse that bit. | | | right_column_wrong_row (adjacent_row) | PASS |
| | | option C: The flipped cell is R1C4; reverse that bit. | | | right_row_wrong_column (adjacent_column) | PASS |
| | | option D: The flipped cell is R1C3; leave it, because the parity bits will fix it. | | | right_cell_wrong_action (the parity bits do not repair a bit) | PASS |
| | | exactly one correct option | | | 1 | PASS |
| C2B2-SET-B | MCQ3 | data `100 / 111` | row bits ['1', '1'], column bits `011`, corner `0` | complete `1001 / 1111 / 0110`, 7 groups even | — | PASS PASS PASS |
| | | option A: `1001 / 1111 / 0111` | data preserved: True | failing groups: ['R3', 'C4'] | corner_inverted | PASS |
| | | option B: `1000 / 1110 / 0110` | data preserved: True | failing groups: ['R1', 'R2'] | odd_row_bits | PASS |
| | | option C: `1001 / 1111 / 1000` | data preserved: True | failing groups: ['R3', 'C1', 'C2', 'C3'] | odd_column_bits | PASS |
| | | option D: `1001 / 1111 / 0110` | data preserved: True | failing groups: none | CORRECT | PASS |
| | | exactly one fully valid grid | | | 1 | PASS |
| C2B2-SET-C | MCQ1 | frame `011011` → positions 2,3 → `000011` | ones 4 → 2 (even) | check **passes** | key = 'It passes, even though the received frame is corrupted.' PASS; distractors: A: It fails (false: two flips keep the count of 1s even); C: It identifies both positions (false: one pass/fail bit cannot locate); D: It corrects both bits (false: parity detects, never corrects here) | PASS PASS PASS PASS |
| C2B2-SET-C | MCQ2 | grid `1111 / 0111 / 1100` | failed R2, C2 → cell **R2C2**, received 1 → reverse to 0 | reconstructed `1111 / 0011 / 1100` valid | — | PASS PASS PASS PASS PASS PASS |
| | | option A: The flipped cell is R3C2; reverse that bit. | | | right_column_wrong_row (adjacent_row) | PASS |
| | | option B: The flipped cell is R2C1; reverse that bit. | | | right_row_wrong_column (adjacent_column) | PASS |
| | | option C: The flipped cell is R2C2; leave it, because the parity bits will fix it. | | | right_cell_wrong_action (the parity bits do not repair a bit) | PASS |
| | | option D: The flipped cell is R2C2; reverse that bit. | | | CORRECT | PASS |
| | | exactly one correct option | | | 1 | PASS |
| C2B2-SET-C | MCQ3 | data `111 / 001` | row bits ['1', '1'], column bits `110`, corner `0` | complete `1111 / 0011 / 1100`, 7 groups even | — | PASS PASS PASS |
| | | option A: `1111 / 0011 / 1100` | data preserved: True | failing groups: none | CORRECT | PASS |
| | | option B: `1111 / 0011 / 1101` | data preserved: True | failing groups: ['R3', 'C4'] | corner_inverted | PASS |
| | | option C: `1110 / 0010 / 1100` | data preserved: True | failing groups: ['R1', 'R2'] | odd_row_bits | PASS |
| | | option D: `1111 / 0011 / 0010` | data preserved: True | failing groups: ['R3', 'C1', 'C2', 'C3'] | odd_column_bits | PASS |
| | | exactly one fully valid grid | | | 1 | PASS |

## Cross-set and cross-bank checks

| Check | Result |
|---|---|
| SUB1 of set A byte-identical to the original (prompt, rubric, anchors, calibration, case) | PASS |
| SUB1 of set B byte-identical to the original (prompt, rubric, anchors, calibration, case) | PASS |
| SUB1 of set C byte-identical to the original (prompt, rubric, anchors, calibration, case) | PASS |
| Set A reuses no teaching example (rows 101/010, grid 1010/0101/1111, cells R1C2/R2C3 in MCQ2 options) | PASS |
| Set B reuses no teaching example (rows 101/010, grid 1010/0101/1111, cells R1C2/R2C3 in MCQ2 options) | PASS |
| Set C reuses no teaching example (rows 101/010, grid 1010/0101/1111, cells R1C2/R2C3 in MCQ2 options) | PASS |
| Public snapshots contain no answer-bearing key | PASS |
| Parallel structure: same roles and 4 options per MCQ in all three sets | PASS |
| Authored key positions (before per-learner shuffle) A/B/C: {'A': ['B', 'C', 'B'], 'B': ['D', 'A', 'D'], 'C': ['A', 'D', 'A']} | informational |

**Failures: 0**


## 4. Coverage mapping [J, from the Phase 4.1 proposal; re-checked against the roles]
| Slot | Role | Objectives evidenced |
|---|---|---|
| MCQ1 | single_parity_even_flip_limitation | C2.1.O02 |
| MCQ2 | single_cell_localization_and_correction | C2.3.O02, O03, O04 (single-flip assumption given as a premise) |
| MCQ3 | parity_grid_construction | C2.2.O03, O04, O05 |
| SUB1 | comparison_of_two_bit_error_patterns (unchanged) | C2.4.O01, O02, O04, O05 (and C2.2/C2.4 material) |
**Candidate coverage is 11 of 23 objectives, not 23.** C2.3.O05 (what one failed row and column do and do not prove) remains **excluded from scored assessment**. **C2.2.O06** (verify every complete group) is no longer assessed directly and is an **implicit evidence gap** (the learner must check all groups to reject MCQ3 distractors, but no item measures it). **MCQ3 is a recognition (select-one) item, not independent free construction** [J].

## 5. Versioning and history verification [V]
- Default resolves to `C2_BANK_V1`; the compiled study contains only the original bank and no form selects V2.
- A V1 freeze records `C2_BANK_V1`/`…v1`/`C2-SET-X`/`43c73759…`; a V2 freeze records `C2_BANK_V2`/`…v2`/`C2B2-SET-X`/`cd6a5ec5…`; all four fields differ (analyses can separate V3+V1, V3+V2, V4+V1, V4+V2 because the bank is recorded independently of the contract id).
- A frozen original snapshot is unchanged by later V2 freezes (plain-data comparison). Sessions keep their frozen snapshots; nothing re-reads a bank for an existing attempt.
- Unknown bank version → error, never a fallback; the candidate file is refused if its hash differs.
- `ACTIVE_CONTRACT_ID["C2"]` is still V3; the original bank file hash is unchanged.

## 6. Rendering verification (real Chromium) [V]
`tests/test_c2_phase42_browser.py`, desktop/390/360 × light/dark × 3 sets: 4 option grids per page, none overflowing the page or its label, rows share left edge and width and stack vertically, no clipping, font ≥ 14 px, text/background contrast ≥ 4.5:1 in both themes, each option reachable by an accessible name containing its three rows, keyboard (Space / ArrowDown within the radio group) and pointer (click on the grid) selection work, MCQ1/MCQ2/SUB1 render as before, no console errors. Screenshots: `evidence/screenshots/assessment_*`. See the browser report for scope.

## 7. Not established [U]
Empirical difficulty equivalence of Sets A/B/C or of V2 versus V1; the pass-rate effect (construction items are probably harder); distractor attractiveness; Judge behaviour is untouched and uncalibrated for any new data.
