# C2 master inventory — 60 moves (V4 audited; V3 status alongside)

Every move has an explicit result. Source: `tools/research/c2_content_integrity.py`.

| Move | Sub | Ped | Objectives | Policy | Visual (component/mode) | Frames / grids / cells in authored text | Tutor/Judge fact keys | Hint levels | V4 result | V3 result |
|---|---|---|---|---|---|---|---|---|---|---|
| C2.1-P1-M01 | C2.1 | P1 | O01 | model | parity/baseline | 101101 | initial_ones_count, initial_valid_complete_transmitted_frame, position_roles | - | PASS | PASS |
| C2.1-P1-M02 | C2.1 | P1 | O02 | model | parity/single_flip | 100101, 101101 | cases | - | PASS | KNOWN-DEFECT |
| C2.1-P1-M03 | C2.1 | P1 | O02 | model | parity/two_flip | 101101, 111111 | cases | - | PASS | PASS |
| C2.1-P1-M04 | C2.1 | P1 | O02 | model | (model)/- | 011111, 100101, 111111 | cases, rule | - | PASS | KNOWN-DEFECT |
| C2.1-P1-M05 | C2.1 | P1 | O03, O04, O05 | model | (model)/- | 001101, 100101 | cases, rule | - | PASS | PASS |
| C2.1-P2-M01 | C2.1 | P2 | O01 | guided | parity/baseline_prompt | 101101 | initial_ones_count, initial_valid_complete_transmitted_frame, position_roles | 2 | PASS | PASS |
| C2.1-P2-M02 | C2.1 | P2 | O02 | guided | parity/single_flip_prompt | 100101 | cases | 3 | PASS | KNOWN-DEFECT |
| C2.1-P2-M03 | C2.1 | P2 | O02 | guided | parity/two_flip_prompt | 111111 | cases | 3 | PASS | PASS |
| C2.1-P2-M04 | C2.1 | P2 | O02 | guided | (model)/- | 011111, 100101, 111111 | cases, rule | 2 | PASS | KNOWN-DEFECT |
| C2.1-P2-M05 | C2.1 | P2 | O03, O04, O05 | guided | (model)/- | 001101, 100101 | cases, rule | 2 | PASS | PASS |
| C2.1-P3-M01 | C2.1 | P3 | O01 | compare | parity/baseline | 101101 | initial_ones_count, initial_valid_complete_transmitted_frame, position_roles | - | PASS | PASS |
| C2.1-P3-M02 | C2.1 | P3 | O02 | compare | parity/single_vs_double | 100101, 111111 | cases | - | PASS | KNOWN-DEFECT |
| C2.1-P3-M03 | C2.1 | P3 | O02 | compare | (model)/- | 100101, 111111 | cases | - | PASS | KNOWN-DEFECT |
| C2.1-P3-M04 | C2.1 | P3 | O02 | compare | (model)/- | 011111, 100101, 111111 | cases, rule | - | PASS | KNOWN-DEFECT |
| C2.1-P3-M05 | C2.1 | P3 | O03, O04, O05 | compare | (model)/- | 001101, 100101 | cases, rule | - | PASS | PASS |
| C2.2-P1-M01 | C2.2 | P1 | O01, O02 | model | parity_grid/data_arrangement |  | data_grid, position_roles | - | PASS | PASS |
| C2.2-P1-M02 | C2.2 | P1 | O03, O05 | model | parity_grid/row_parity |  | data_grid, row_parity_bits | - | PASS | PASS |
| C2.2-P1-M03 | C2.2 | P1 | O03, O05 | model | parity_grid/column_parity |  | column_parity_bits, data_grid | - | PASS | PASS |
| C2.2-P1-M04 | C2.2 | P1 | O04, O05 | model | parity_grid/complete_grid | 1010 / 0101 / 1111, R1C4, R2C4, R3C1, R3C3, R3C4 | complete_columns, complete_rows, complete_transmitted_grid, corner_parity_bit | - | PASS | PASS |
| C2.2-P1-M05 | C2.2 | P1 | O06 | model | parity_grid/receiver_verification | 1110 / 0101 / 1111, R1C2 | complete_transmitted_grid, position_roles, receiver_corruption | - | PASS | PASS |
| C2.2-P2-M01 | C2.2 | P2 | O01, O02 | guided | parity_grid/data_arrangement_prompt |  | data_grid, position_roles | 2 | WARN | WARN |
| C2.2-P2-M02 | C2.2 | P2 | O03, O05 | guided | parity_grid/row_parity_prompt |  | data_grid, row_parity_bits | 2 | PASS | PASS |
| C2.2-P2-M03 | C2.2 | P2 | O03, O05 | guided | parity_grid/column_parity_prompt |  | column_parity_bits, data_grid | 2 | PASS | PASS |
| C2.2-P2-M04 | C2.2 | P2 | O04, O05 | guided | parity_grid/corner_prompt | 1010 / 0101 / 1111, R1C4, R2C4, R3C1, R3C3, R3C4 | complete_columns, complete_rows, complete_transmitted_grid, corner_parity_bit | 2 | PASS | PASS |
| C2.2-P2-M05 | C2.2 | P2 | O06 | guided | parity_grid/receiver_verification_prompt | 1110 / 0101 / 1111, R1C2 | complete_transmitted_grid, position_roles, receiver_corruption | 3 | PASS | PASS |
| C2.2-P3-M01 | C2.2 | P3 | O01, O02 | compare | parity_grid/single_vs_2d |  | data_grid, position_roles | - | PASS | PASS |
| C2.2-P3-M02 | C2.2 | P3 | O03, O05 | compare | parity_grid/row_parity_contrast |  | data_grid, row_parity_bits | - | WARN | WARN |
| C2.2-P3-M03 | C2.2 | P3 | O03, O05 | compare | parity_grid/column_parity_contrast |  | column_parity_bits, data_grid | - | WARN | WARN |
| C2.2-P3-M04 | C2.2 | P3 | O04, O05 | compare | parity_grid/corner_contrast | 1010 / 0101 / 1111, R3C4 | complete_columns, complete_rows, complete_transmitted_grid, corner_parity_bit | - | PASS | PASS |
| C2.2-P3-M05 | C2.2 | P3 | O06 | compare | parity_grid/valid_vs_corrupted | 1010 / 0101 / 1111, 1110 / 0101 / 1111, R1C2 | complete_transmitted_grid, position_roles, receiver_corruption | - | WARN | WARN |
| C2.3-P1-M01 | C2.3 | P1 | O01 | model | parity_grid/valid_grid | 1010 / 0101 / 1111, R3C4 | condition, initial_grid | - | PASS | KNOWN-DEFECT |
| C2.3-P1-M02 | C2.3 | P1 | O01, O02 | model | parity_grid/single_error_received | 1010 / 0111 / 1111, R2C3 | initial_grid, receiver_corruption | - | PASS | PASS |
| C2.3-P1-M03 | C2.3 | P1 | O02, O03, O05 | model | parity_grid/intersection | R2C3 | condition, localized_position, receiver_corruption | - | PASS | PASS |
| C2.3-P1-M04 | C2.3 | P1 | O04 | model | parity_grid/correction | 1010 / 0101 / 1111, R2C3 | condition, corrected_grid, correction, localized_position | - | PASS | PASS |
| C2.3-P1-M05 | C2.3 | P1 | O05, O06 | model | (model)/- |  | condition, localized_position, scope | - | PASS | PASS |
| C2.3-P2-M01 | C2.3 | P2 | O01 | guided | parity_grid/single_error_prediction |  | condition, initial_grid | 2 | PASS | KNOWN-DEFECT |
| C2.3-P2-M02 | C2.3 | P2 | O01, O02 | guided | parity_grid/failed_checks_prompt | 1010 / 0111 / 1111 | initial_grid, receiver_corruption | 3 | PASS | KNOWN-DEFECT |
| C2.3-P2-M03 | C2.3 | P2 | O02, O03, O05 | guided | parity_grid/intersection_prompt | R2C3 | condition, localized_position, receiver_corruption | 2 | PASS | PASS |
| C2.3-P2-M04 | C2.3 | P2 | O04 | guided | parity_grid/correction_prompt | 1010 / 0101 / 1111, R2C3 | condition, corrected_grid, correction | 2 | PASS | PASS |
| C2.3-P2-M05 | C2.3 | P2 | O05, O06 | guided | (model)/- | R2C3 | condition, localized_position, scope | 2 | PASS | PASS |
| C2.3-P3-M01 | C2.3 | P3 | O01 | compare | parity_grid/intact_vs_corrupted | 1010 / 0101 / 1111, 1010 / 0111 / 1111, R2C3 | condition, initial_grid, receiver_corruption | - | PASS | KNOWN-DEFECT |
| C2.3-P3-M02 | C2.3 | P3 | O02 | compare | parity_grid/pass_fail_groups | 1010 / 0111 / 1111 | initial_grid, receiver_corruption | - | PASS | PASS |
| C2.3-P3-M03 | C2.3 | P3 | O02, O03, O05, O06 | compare | parity_grid/single_vs_2d | R2C3 | condition, localized_position, receiver_corruption | - | PASS | PASS |
| C2.3-P3-M04 | C2.3 | P3 | O04 | compare | parity_grid/corrupted_vs_corrected | 1010 / 0101 / 1111, 1010 / 0111 / 1111, R2C3 | condition, corrected_grid, correction, localized_position | - | PASS | PASS |
| C2.3-P3-M05 | C2.3 | P3 | O05, O06 | compare | (model)/- |  | condition, localized_position, scope | - | PASS | PASS |
| C2.4-P1-M01 | C2.4 | P1 | O01, O06 | model | parity_grid/two_error_baseline | 1010 / 0101 / 1111 | initial_grid, single_parity_comparison | - | PASS | PASS |
| C2.4-P1-M02 | C2.4 | P1 | O01, O02, O03 | model | parity_grid/same_row | R1C1, R1C2 | two_bit_cases | - | PASS | PASS |
| C2.4-P1-M03 | C2.4 | P1 | O01, O02 | model | parity_grid/same_column | R1C1, R2C1 | two_bit_cases | - | PASS | PASS |
| C2.4-P1-M04 | C2.4 | P1 | O01, O02 | model | parity_grid/different_rows_columns | R1C1, R1C2, R2C1, R2C2 | non_uniqueness_demo, two_bit_cases | - | PASS | PASS |
| C2.4-P1-M05 | C2.4 | P1 | O02, O03, O04, O05, O06 | model | (model)/- |  | guarantee, limitation, two_bit_cases | - | PASS | PASS |
| C2.4-P2-M01 | C2.4 | P2 | O01, O03, O06 | guided | parity_grid/two_error_prompt |  | initial_grid, single_parity_comparison | 2 | PASS | PASS |
| C2.4-P2-M02 | C2.4 | P2 | O01, O02 | guided | parity_grid/same_row_prompt | R1C1, R1C2 | two_bit_cases | 2 | PASS | PASS |
| C2.4-P2-M03 | C2.4 | P2 | O01, O02 | guided | parity_grid/same_column_prompt | R1C1, R2C1 | two_bit_cases | 2 | PASS | PASS |
| C2.4-P2-M04 | C2.4 | P2 | O01, O02 | guided | parity_grid/different_rows_columns_prompt | R1C1, R1C2, R2C1, R2C2 | non_uniqueness_demo, two_bit_cases | 2 | PASS | PASS |
| C2.4-P2-M05 | C2.4 | P2 | O02, O03, O04, O05, O06 | guided | (model)/- |  | guarantee, limitation, two_bit_cases | 2 | PASS | PASS |
| C2.4-P3-M01 | C2.4 | P3 | O01, O03 | compare | parity_grid/single_vs_2d |  | initial_grid, single_parity_comparison | - | PASS | PASS |
| C2.4-P3-M02 | C2.4 | P3 | O01, O02 | compare | parity_grid/same_row_vs_same_column | R1C1, R1C2, R2C1 | two_bit_cases | - | PASS | PASS |
| C2.4-P3-M03 | C2.4 | P3 | O01, O02 | compare | parity_grid/aligned_vs_unaligned | R1C1, R1C2, R2C1, R2C2 | non_uniqueness_demo, two_bit_cases | - | PASS | WARN |
| C2.4-P3-M04 | C2.4 | P3 | O02, O03 | compare | (model)/- |  | two_bit_cases | - | PASS | PASS |
| C2.4-P3-M05 | C2.4 | P3 | O04, O05, O06 | compare | (model)/- |  | guarantee, limitation, two_bit_cases | - | PASS | PASS |
