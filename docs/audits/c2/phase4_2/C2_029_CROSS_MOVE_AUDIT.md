# C2-029 Cross-Move Audit (Phase 4.2)

**Verdict: C2-029 is CLOSED for V4 with respect to contamination** (evidence from another move reaching a move's Tutor or Judge). Zero moves of 60 receive an evidence token that their own pedagogy has not yet shown. Two classes of *under-supply* (facts that omit a value the move displays) are recorded as observations O-1/O-2; they are not contamination and were deliberately **not** changed. V2 and V3 are untouched; the defects found in them are documented, not fixed.
**Labels:** **[V]** verified by a test/script · **[J]** judgement.

## 1. Method [V]
`tools/research/audit_c2_cross_move_facts.py` (reproducible: `PYTHONPATH=src python tools/research/audit_c2_cross_move_facts.py --version V4 --out DIR`). For each of the 60 moves it builds the real Tutor and Judge prompts at the question stage and at the replied stage, extracts every *evidence token* (bit strings of 4–6 digits, `R<r>C<c>` coordinates), and compares them with the tokens **that move's own pedagogy has already shown** (authored text of every earlier subsection plus moves 1..n of the current one). The coordinate legend (`position_roles`, which names all 12 cells) defines notation and is excluded from case evidence.
- **FOREIGN** = token in the facts or in any prompt not yet shown to that pedagogy.
- **MISSING** = token in the move's own authored text that is absent from its facts.
Pinned by `tests/test_c2_phase42_hints_and_cases.py` (all 60 moves; a V3 run proves the audit can see the defects).

## 2. Scope covered
C2.2 P3 M01–M05, C2.3 P3 M01–M05 (the Phase 4.1 gap), plus every other move of C2.1–C2.4 in P1, P2, P3 (the cross-move audit): **60 moves × Tutor facts, Judge facts (the Judge prompt uses the same selector) and the complete serialized prompts at both stages.** Selection is by move number (not by pedagogy) for C2.2 and C2.3, so the P3 facts equal the P1/P2 facts per move; `test_c2_2_and_c2_3_p3_facts_are_exactly_the_audited_set` pins the ten P3 selections.

## 3. Findings
| # | Finding | Versions | Action |
|---|---|---|---|
| F-1 | **C2.3-P2-M02** (question: which row/column fails?) received `receiver_corruption.changed_position = R2C3` and `change = 0_to_1` in its facts. R2C3 is the answer to **C2.3-P2-M03** and P2 has not shown it. It was withheld at the question stage by the answer-isolation profile but reached the Tutor and Judge **after the learner's reply** (the explanation stage). | V2, V3, V4 (before Phase 4.2) | **Fixed in V4 only**: `EXACT_FIELDS[("C2.3","P2",2)]` keeps `received_grid`, `failed_groups`, `all_other_groups`. The Judge keeps what it needs (failed row 2 / column 3). V3 behaviour pinned by a test. |
| F-2 | C2.1-M02/M04 and the P3 contrast moves of C2.1/C2.4 (C2-026 / C2-029 as found in Phase 4.1) | V2, V3 | Already fixed in V4 in Phase 4.1; re-confirmed by this audit (0 foreign tokens). |
| F-3 | **C2.2 P3 M01–M05**: no foreign case. The only flagged tokens were legend coordinates (M01, M05 list the legend), which are notation. | all | none needed |
| F-4 | **C2.3 P3 M01–M05**: no foreign case (R2C3 first appears in P3 text at M01, which shows it). | all | none needed |
| O-1 | *Under-supply:* C2.3-P3-M01 and M04 facts omit the received grid `0111` and `R2C3` that those moves display (M01 selects `initial_grid`, `condition`; M04 selects `correction`, `corrected_grid`, `condition`). C2.2-P3-M02 displays contrast rows (`1011`, `0100`) that are hypotheticals, not in its facts. The authored move text is **not** part of the prompt, so the Tutor depends on the server-owned visual and the action description for those values. | V2–V4 | **Not changed** [J]: adding a value is a content decision, P3 is non-interactive so no learner answer depends on it, and the failure direction is safe (less information, not more). Flagged for the owner. |
| O-2 | *Under-supply (derived values):* complete rows (`0101`, `1010`) at C2.2-M02, corner coordinates at C2.2-M04, the base frame `101101` at C2.1-P1-M02/M03. All are derivable from the supplied facts or were shown in an earlier move. | V2–V4 | none |
| O-3 | C2.3-M01 facts include `condition` ("…failed row/column intersection identifies it only under this assumption") before M03 teaches intersection. It contains no case token (so it is not contamination by this audit's definition) but names the method one move early; the P2 question-stage isolation profile covers P2. | V2–V4 | **Not changed**; flagged [J] |

## 4. Per-move results for V4 [V]
| Move | Fact keys | Tokens in facts | FOREIGN in facts | FOREIGN in any prompt | MISSING from facts |
|---|---|---|---|---|---|
| C2.1-P1-M01 | initial_ones_count, initial_valid_complete_transmitted_frame, position_roles | 101101 | — | — | 10110 |
| C2.1-P1-M02 | cases | 100101 | — | — | 101101 |
| C2.1-P1-M03 | cases | 111111 | — | — | 101101 |
| C2.1-P1-M04 | cases, rule | 011111, 100101, 111111 | — | — | — |
| C2.1-P1-M05 | cases, rule | 001101, 100101, 111111 | — | — | — |
| C2.2-P1-M01 | data_grid, position_roles | — | — | — | — |
| C2.2-P1-M02 | data_grid, row_parity_bits | — | — | — | 0101, 1010 |
| C2.2-P1-M03 | column_parity_bits, data_grid | — | — | — | — |
| C2.2-P1-M04 | complete_columns, complete_rows, complete_transmitted_grid, corner_parity_bit | 0101, 1010, 1111 | — | — | R1C4, R2C4, R3C1, R3C3, R3C4 |
| C2.2-P1-M05 | complete_transmitted_grid, position_roles, receiver_corruption | 0101, 1010, 1110, 1111, R1C2 | — | — | — |
| C2.3-P1-M01 | condition, initial_grid | 0101, 1010, 1111 | — | — | R3C4 |
| C2.3-P1-M02 | initial_grid, receiver_corruption | 0101, 0111, 1010, 1111, R2C3 | — | — | — |
| C2.3-P1-M03 | condition, localized_position, receiver_corruption | 0111, 1010, 1111, R2C3 | — | — | — |
| C2.3-P1-M04 | condition, corrected_grid, correction | 0101, 1010, 1111 | — | — | R2C3 |
| C2.3-P1-M05 | condition, localized_position, scope | R2C3 | — | — | — |
| C2.4-P1-M01 | initial_grid, single_parity_comparison | 0101, 1010, 1111 | — | — | — |
| C2.4-P1-M02 | two_bit_cases | R1C1, R1C2 | — | — | — |
| C2.4-P1-M03 | two_bit_cases | R1C1, R2C1 | — | — | — |
| C2.4-P1-M04 | non_uniqueness_demo, two_bit_cases | R1C1, R1C2, R2C1, R2C2 | — | — | — |
| C2.4-P1-M05 | guarantee, limitation, two_bit_cases | R1C1, R1C2, R2C1, R2C2 | — | — | — |
| C2.1-P2-M01 | initial_ones_count, initial_valid_complete_transmitted_frame, position_roles | 101101 | — | — | 10110 |
| C2.1-P2-M02 | cases | 100101 | — | — | — |
| C2.1-P2-M03 | cases | 111111 | — | — | — |
| C2.1-P2-M04 | cases, rule | 011111, 100101, 111111 | — | — | — |
| C2.1-P2-M05 | cases, rule | 001101, 100101, 111111 | — | — | — |
| C2.2-P2-M01 | data_grid, position_roles | — | — | — | — |
| C2.2-P2-M02 | data_grid, row_parity_bits | — | — | — | 0101, 1010 |
| C2.2-P2-M03 | column_parity_bits, data_grid | — | — | — | — |
| C2.2-P2-M04 | complete_columns, complete_rows, complete_transmitted_grid, corner_parity_bit | 0101, 1010, 1111 | — | — | R1C4, R2C4, R3C1, R3C3, R3C4 |
| C2.2-P2-M05 | complete_transmitted_grid, position_roles, receiver_corruption | 0101, 1010, 1110, 1111, R1C2 | — | — | — |
| C2.3-P2-M01 | condition, initial_grid | 0101, 1010, 1111 | — | — | — |
| C2.3-P2-M02 | initial_grid, receiver_corruption | 0101, 0111, 1010, 1111 | — | — | — |
| C2.3-P2-M03 | condition, localized_position, receiver_corruption | 0111, 1010, 1111, R2C3 | — | — | — |
| C2.3-P2-M04 | condition, corrected_grid, correction | 0101, 1010, 1111 | — | — | R2C3 |
| C2.3-P2-M05 | condition, localized_position, scope | R2C3 | — | — | — |
| C2.4-P2-M01 | initial_grid, single_parity_comparison | 0101, 1010, 1111 | — | — | — |
| C2.4-P2-M02 | two_bit_cases | R1C1, R1C2 | — | — | — |
| C2.4-P2-M03 | two_bit_cases | R1C1, R2C1 | — | — | — |
| C2.4-P2-M04 | non_uniqueness_demo, two_bit_cases | R1C1, R1C2, R2C1, R2C2 | — | — | — |
| C2.4-P2-M05 | guarantee, limitation, two_bit_cases | R1C1, R1C2, R2C1, R2C2 | — | — | — |
| C2.1-P3-M01 | initial_ones_count, initial_valid_complete_transmitted_frame, position_roles | 101101 | — | — | 10110 |
| C2.1-P3-M02 | cases | 100101, 111111 | — | — | — |
| C2.1-P3-M03 | cases | 100101, 111111 | — | — | — |
| C2.1-P3-M04 | cases, rule | 011111, 100101, 111111 | — | — | — |
| C2.1-P3-M05 | cases, rule | 001101, 100101, 111111 | — | — | — |
| C2.2-P3-M01 | data_grid, position_roles | — | — | — | — |
| C2.2-P3-M02 | data_grid, row_parity_bits | — | — | — | 0100, 0101, 1010, 1011 |
| C2.2-P3-M03 | column_parity_bits, data_grid | — | — | — | — |
| C2.2-P3-M04 | complete_columns, complete_rows, complete_transmitted_grid, corner_parity_bit | 0101, 1010, 1111 | — | — | R3C4 |
| C2.2-P3-M05 | complete_transmitted_grid, position_roles, receiver_corruption | 0101, 1010, 1110, 1111, R1C2 | — | — | — |
| C2.3-P3-M01 | condition, initial_grid | 0101, 1010, 1111 | — | — | 0111, R2C3 |
| C2.3-P3-M02 | initial_grid, receiver_corruption | 0101, 0111, 1010, 1111, R2C3 | — | — | — |
| C2.3-P3-M03 | condition, localized_position, receiver_corruption | 0111, 1010, 1111, R2C3 | — | — | — |
| C2.3-P3-M04 | condition, corrected_grid, correction | 0101, 1010, 1111 | — | — | 0111, R2C3 |
| C2.3-P3-M05 | condition, localized_position, scope | R2C3 | — | — | — |
| C2.4-P3-M01 | initial_grid, single_parity_comparison | 0101, 1010, 1111 | — | — | — |
| C2.4-P3-M02 | two_bit_cases | R1C1, R1C2, R2C1 | — | — | — |
| C2.4-P3-M03 | non_uniqueness_demo, two_bit_cases | R1C1, R1C2, R2C1, R2C2 | — | — | — |
| C2.4-P3-M04 | two_bit_cases | R1C1, R1C2, R2C1, R2C2 | — | — | — |
| C2.4-P3-M05 | guarantee, limitation, two_bit_cases | R1C1, R1C2, R2C1, R2C2 | — | — | — |

V3 for comparison (`evidence/c2_029_audit_V3.md`): 7 moves with foreign evidence — C2.1-M02 and M04 in the three pedagogies' P1/P2/P3 selections (C2-026/029) and C2.3-P2-M02 (F-1).

## 5. Acceptance conditions
| Condition | Result |
|---|---|
| Every supplied case belongs to the move or was shown earlier in the same pedagogy | **0 foreign tokens, 60/60 moves** [V] |
| No unrelated example injected | pass (same measure) |
| Judge receives correct ground truth | pass for every interactive move; Judge facts for C2.3-P2-M02 retain the failed groups [V] |
| Tutor receives only what the stage allows | pass; F-1 closed; question-stage withholding unchanged [V] |
| No premature answer | pass by the same measure; O-3 noted |
| P3 non-interactive | all 20 P3 moves have `learner_response_policy = compare`, no hint ladder, no `Ask`, no `?` (V3 and V4); no control in any P3 visual in a real browser [V] |
| V2/V3 byte-identical, fix V4-gated | `controlled_c2_contracts.json` and `_v3.json` hashes unchanged; the field trimming runs only when the contract's policy sets `exact_case_selection` (V4 only) [V] |
