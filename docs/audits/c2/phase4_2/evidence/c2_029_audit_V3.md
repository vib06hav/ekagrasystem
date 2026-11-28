# C2-029 move-by-move evidence audit — `EKAGRAAI_CONTROLLED_C2_V3`

FOREIGN = token in the facts/prompts that this pedagogy has not yet shown. MISSING = token in the move's own text that is not in its facts.

| Move | Fact keys | Tokens in facts | FOREIGN in facts | FOREIGN in any prompt | MISSING from facts |
|---|---|---|---|---|---|
| C2.1-P1-M01 | initial_ones_count, initial_valid_complete_transmitted_frame, position_roles | 101101 | — | — | 10110 |
| C2.1-P1-M02 | cases | 001101, 100101 | 001101 | 001101 | 101101 |
| C2.1-P1-M03 | cases | 111111 | — | — | 101101 |
| C2.1-P1-M04 | cases, rule | 001101, 011111, 100101, 111111 | 001101 | 001101 | — |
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
| C2.4-P1-M04 | two_bit_cases | R1C1, R2C2 | — | — | — |
| C2.4-P1-M05 | guarantee, limitation, two_bit_cases | R1C1, R1C2, R2C1, R2C2 | — | — | — |
| C2.1-P2-M01 | initial_ones_count, initial_valid_complete_transmitted_frame, position_roles | 101101 | — | — | 10110 |
| C2.1-P2-M02 | cases | 001101, 100101 | 001101 | 001101 | — |
| C2.1-P2-M03 | cases | 111111 | — | — | — |
| C2.1-P2-M04 | cases, rule | 001101, 011111, 100101, 111111 | 001101 | 001101 | — |
| C2.1-P2-M05 | cases, rule | 001101, 100101, 111111 | — | — | — |
| C2.2-P2-M01 | data_grid, position_roles | — | — | — | — |
| C2.2-P2-M02 | data_grid, row_parity_bits | — | — | — | 0101, 1010 |
| C2.2-P2-M03 | column_parity_bits, data_grid | — | — | — | — |
| C2.2-P2-M04 | complete_columns, complete_rows, complete_transmitted_grid, corner_parity_bit | 0101, 1010, 1111 | — | — | R1C4, R2C4, R3C1, R3C3, R3C4 |
| C2.2-P2-M05 | complete_transmitted_grid, position_roles, receiver_corruption | 0101, 1010, 1110, 1111, R1C2 | — | — | — |
| C2.3-P2-M01 | condition, initial_grid | 0101, 1010, 1111 | — | — | — |
| C2.3-P2-M02 | initial_grid, receiver_corruption | 0101, 0111, 1010, 1111, R2C3 | R2C3 | — | — |
| C2.3-P2-M03 | condition, localized_position, receiver_corruption | 0111, 1010, 1111, R2C3 | — | — | — |
| C2.3-P2-M04 | condition, corrected_grid, correction | 0101, 1010, 1111 | — | — | R2C3 |
| C2.3-P2-M05 | condition, localized_position, scope | R2C3 | — | — | — |
| C2.4-P2-M01 | initial_grid, single_parity_comparison | 0101, 1010, 1111 | — | — | — |
| C2.4-P2-M02 | two_bit_cases | R1C1, R1C2 | — | — | — |
| C2.4-P2-M03 | two_bit_cases | R1C1, R2C1 | — | — | — |
| C2.4-P2-M04 | two_bit_cases | R1C1, R2C2 | — | — | — |
| C2.4-P2-M05 | guarantee, limitation, two_bit_cases | R1C1, R1C2, R2C1, R2C2 | — | — | — |
| C2.1-P3-M01 | initial_ones_count, initial_valid_complete_transmitted_frame, position_roles | 101101 | — | — | 10110 |
| C2.1-P3-M02 | cases | 001101, 100101 | 001101 | 001101 | 111111 |
| C2.1-P3-M03 | cases | 111111 | — | — | 100101 |
| C2.1-P3-M04 | cases, rule | 001101, 011111, 100101, 111111 | 001101 | 001101 | — |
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
| C2.4-P3-M02 | two_bit_cases | R1C1, R1C2 | — | — | R2C1 |
| C2.4-P3-M03 | two_bit_cases | R1C1, R2C1 | — | — | R2C2 |
| C2.4-P3-M04 | two_bit_cases | R1C1, R2C2 | — | — | — |
| C2.4-P3-M05 | guarantee, limitation, two_bit_cases | R1C1, R1C2, R2C1, R2C2 | — | — | — |

Moves: 60. Moves with FOREIGN evidence: 7 (C2.1-P1-M02, C2.1-P1-M04, C2.1-P2-M02, C2.1-P2-M04, C2.3-P2-M02, C2.1-P3-M02, C2.1-P3-M04).
Moves with MISSING evidence: 20.
