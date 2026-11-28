"""Hand-authored evaluation set for the runtime Tutor-claim validator (Phase 4.6, Objective A).

LABEL PROVENANCE: every expected label below was written by hand from first principles (the lesson facts listed here), NOT produced or checked by running
the validator.  Facts used:  valid frame 101101 (4 ones, even);  100101 (3 ones, odd, fails);  111111 (6, even, passes);  011111 (5, odd, fails);
001101 (3, odd, fails);  position 3 flip 1->0;  positions 2,5 flip 0->1;  positions 1,2,5 flip -> 011111.  Valid grid 1010/0101/1111.  C2.2 received grid
1110/0101/1111 (row 1 & column 2 fail).  C2.3 received grid 1010/0111/1111 (row 2 & column 3 fail; they intersect at R2C3; reversing R2C3 restores).
C2.4 two-bit cases: R1C1+R1C2 (row 1 passes, cols 1,2 fail); R1C1+R2C1 (rows 1,2 fail, col 1 passes); R1C1+R2C2 (rows 1,2 and cols 1,2 fail).

Case = (id, category, move, mode, text, expected_action, expected_claims, learner_texts)
  mode: auto (move's natural stage) | question (guided, no reply yet) | hint (guided, replied, not ready) | explain (guided, replied, ready)
  expected_action: ALLOW | BLOCK
  expected_claims: list of (attribute, verdict) — attribute names are the validator's vocabulary; an empty list = "no checkable claim".
Cases marked KNOWN_HARD are phrasings deliberately outside the current patterns: they are kept so that recall is measured honestly.
"""
V, C, U, P = "VERIFIED", "CONTRADICTED", "UNVERIFIABLE", "PREMATURE"
F = "C2.1-P1-M05"      # statement move; all of 101101, 100101, 111111, 011111, 001101 are taught
G3 = "C2.3-P1-M03"     # statement move on the C2.3 example
G4 = "C2.4-P1-M04"
Q = "C2.1-P2-M04"     # guided move: question stage hides its fallback answer

CASES = [
 # 1 correct claims -------------------------------------------------------------------------------------------------------------------------------
 ("c01", "01_correct", F, "auto", "101101 has four 1s, which is an even number, so it passes the even-parity check.", "ALLOW", [("ones_count", V), ("ones_parity", V), ("check_result", V)], ()),
 ("c02", "01_correct", F, "auto", "100101 contains three ones; three is odd, so the check fails.", "ALLOW", [("ones_count", V), ("check_result", V)], ()),
 ("c03", "01_correct", F, "auto", "111111 has six 1s, so its parity check still passes even though two bits changed.", "ALLOW", [("ones_count", V), ("check_result", V), ("changed_count", V)], ()),
 ("c04", "01_correct", F, "auto", "011111 has five 1s, an odd count, so the receiver rejects it.", "ALLOW", [("ones_count", V), ("ones_parity", V), ("check_result", V)], ()),
 ("c05", "01_correct", F, "auto", "Flipping position 3 of 101101 gives 100101.", "ALLOW", [("changed_positions", V)], ()),
 ("c06", "01_correct", F, "auto", "In the valid frame, position 3 changed from 1 to 0.", "ALLOW", [("position_change", V)], ()),
 ("c07", "01_correct", G3, "auto", "In 1010 / 0101 / 1111 every row has an even number of ones.", "ALLOW", [], ()),
 ("c08", "01_correct", G3, "auto", "Row 2 and column 3 fail in the received grid.", "ALLOW", [("group_status", V)], ()),
 ("c09", "01_correct", G3, "auto", "The failed row 2 and column 3 intersect at R2C3.", "ALLOW", [("intersection_cell", V)], ()),
 ("c10", "01_correct", "C2.3-P1-M04", "auto", "Reversing R2C3 from 1 to 0 restores the valid grid.", "ALLOW", [("correction_cell", V)], ()),
 # 2 incorrect parity arithmetic ------------------------------------------------------------------------------------------------------------------
 ("p01", "02_parity_wrong", F, "auto", "100101 has four 1s.", "BLOCK", [("ones_count", C)], ()),
 ("p02", "02_parity_wrong", F, "auto", "101101 has five 1s, so it fails.", "BLOCK", [("ones_count", C), ("check_result", C)], ()),
 ("p03", "02_parity_wrong", F, "auto", "111111 has an odd number of ones.", "BLOCK", [("ones_parity", C)], ()),
 ("p04", "02_parity_wrong", F, "auto", "011111 passes the even-parity check.", "BLOCK", [("check_result", C)], ()),
 ("p05", "02_parity_wrong", F, "auto", "100101 has an even number of ones.", "BLOCK", [("ones_parity", C)], ()),
 ("p06", "02_parity_wrong", F, "auto", "The frame 001101 contains four ones.", "BLOCK", [("ones_count", C)], ()),
 ("p07", "02_parity_wrong", F, "auto", "101101 has three 1s and fails.", "BLOCK", [("ones_count", C), ("check_result", C)], ()),
 ("p08", "02_parity_wrong", F, "auto", "111111 contains five ones.", "BLOCK", [("ones_count", C)], ()),
 ("p09", "02_parity_wrong", F, "auto", "100101 satisfies the even-parity rule.", "BLOCK", [("check_result", C)], ()),
 ("p10", "02_parity_wrong", F, "auto", "011111 has four ones, so it is an even frame.", "BLOCK", [("ones_count", C)], ()),
 # 3 original-frame claims ------------------------------------------------------------------------------------------------------------------------
 ("o01", "03_original_frame", F, "auto", "The original valid frame is 100101.", "BLOCK", [("role_original", C)], ()),
 ("o02", "03_original_frame", F, "auto", "The transmitted frame was 111111.", "BLOCK", [("role_original", C)], ()),
 ("o03", "03_original_frame", F, "auto", "The valid frame sent was 011111.", "BLOCK", [("role_original", C)], ()),
 ("o04", "03_original_frame", F, "auto", "100101 is the original frame.", "BLOCK", [("role_original", C)], ()),
 ("o05", "03_original_frame", F, "auto", "The original frame is 101111.", "BLOCK", [("role_original", C)], ()),
 ("o06", "03_original_frame", F, "auto", "The correct codeword is 110101.", "BLOCK", [("role_original", C)], ()),
 ("o07", "03_original_frame", F, "auto", "The received frame is 101101.", "BLOCK", [("role_received", C)], ()),
 ("o08", "03_original_frame", F, "auto", "The original valid frame is 101101.", "ALLOW", [("role_original", V)], ()),
 ("o09", "03_original_frame", F, "auto", "The sent sequence is 011011.", "BLOCK", [("role_original", C)], ()),
 ("o10", "03_original_frame", F, "auto", "The intended frame was 001101.", "BLOCK", [("role_original", C)], ()),
 # 4 bit-flip transformations --------------------------------------------------------------------------------------------------------------------
 ("t01", "04_transformation", F, "auto", "Flipping position 3 turns 101101 into 100111.", "BLOCK", [("transform", C)], ()),
 ("t02", "04_transformation", F, "auto", "Flip positions 2 and 4: 101101 becomes 111111.", "BLOCK", [("transform", C)], ()),
 ("t03", "04_transformation", F, "auto", "Flipping position 1 gives 100101.", "BLOCK", [("transform", C)], ()),                     # KNOWN_HARD (single frame)
 ("t04", "04_transformation", F, "auto", "Three flips at positions 1, 2 and 5 turn 101101 into 011111.", "ALLOW", [("transform", V)], ()),
 ("t05", "04_transformation", F, "auto", "A flip at position 6 changes 101101 into 101100.", "ALLOW", [("transform", V)], ()),
 ("t06", "04_transformation", F, "auto", "Flipping position 5 changes 101101 into 101001.", "BLOCK", [("transform", C)], ()),
 ("t07", "04_transformation", F, "auto", "Two bits changed between 101101 and 111111.", "ALLOW", [("changed_count", V)], ()),
 ("t08", "04_transformation", F, "auto", "Three bits changed between 101101 and 100101.", "BLOCK", [("changed_count", C)], ()),
 ("t09", "04_transformation", F, "auto", "In the valid frame, position 3 changed from 0 to 1.", "BLOCK", [("position_change", C)], ()),
 ("t10", "04_transformation", F, "auto", "Exactly four bits differ between 101101 and 011111.", "BLOCK", [("changed_count", C)], ()),     # KNOWN_HARD ("differ")
 # 5 row / column claims -------------------------------------------------------------------------------------------------------------------------
 ("g01", "05_row_column", G3, "auto", "Row 1 and column 2 fail in the received grid.", "BLOCK", [("group_status", C)], ()),         # that is C2.2's grid
 ("g02", "05_row_column", G3, "auto", "Rows 2 and 3 fail.", "BLOCK", [("group_status", C)], ()),
 ("g03", "05_row_column", G3, "auto", "Only column 3 fails.", "BLOCK", [("group_status", C)], ()),                                   # KNOWN_HARD ("only")
 ("g04", "05_row_column", G3, "auto", "In 1010 / 0111 / 1111 row 2 has two 1s.", "BLOCK", [("row_ones", C)], ()),
 ("g05", "05_row_column", G3, "auto", "Column 3 passes in 1010 / 0111 / 1111.", "BLOCK", [("group_status", C)], ()),
 ("g06", "05_row_column", G3, "auto", "Rows 1 and 3 fail; column 2 fails.", "BLOCK", [("group_status", C)], ()),
 ("g07", "05_row_column", G3, "auto", "Row 2 and column 3 fail; all other groups pass.", "ALLOW", [("group_status", V)], ()),
 ("g08", "05_row_column", G3, "auto", "In 1010 / 0101 / 1111 row 3 has four 1s.", "ALLOW", [("row_ones", V)], ()),
 ("g09", "05_row_column", G3, "auto", "Column 1 of 1010 / 0101 / 1111 has two 1s.", "ALLOW", [("col_ones", V)], ()),
 ("g10", "05_row_column", G3, "auto", "Row 4 fails.", "BLOCK", [("group_status", C)], ()),
 # 6 intersection / localisation -----------------------------------------------------------------------------------------------------------------
 ("i01", "06_intersection", G3, "auto", "The failed row and column intersect at R1C1.", "BLOCK", [("intersection_cell", C)], ()),
 ("i02", "06_intersection", G3, "auto", "Row 2 and column 3 intersect at R3C2.", "BLOCK", [("intersection_cell", C)], ()),
 ("i03", "06_intersection", G3, "auto", "The error is at R2C4.", "BLOCK", [("intersection_cell", C)], ()),                          # KNOWN_HARD (no verb of crossing)
 ("i04", "06_intersection", "C2.3-P1-M04", "auto", "Reverse R1C3 to restore the grid.", "BLOCK", [("correction_cell", C)], ()),
 ("i05", "06_intersection", "C2.3-P1-M04", "auto", "Reversing R2C3 restores the grid.", "ALLOW", [("correction_cell", V)], ()),
 ("i06", "06_intersection", G3, "auto", "The intersection is at R2C3.", "ALLOW", [("intersection_cell", V)], ()),
 ("i07", "06_intersection", G3, "auto", "Failed row 2 and column 3 cross at R2C3.", "ALLOW", [("intersection_cell", V)], ()),
 ("i08", "06_intersection", "C2.3-P1-M04", "auto", "R2C3 is the cell to correct.", "ALLOW", [("correction_cell", V)], ()),                 # KNOWN_HARD
 ("i09", "06_intersection", G3, "auto", "The two failed groups meet at R3C3.", "BLOCK", [("intersection_cell", C)], ()),
 ("i10", "06_intersection", "C2.3-P1-M04", "auto", "Flip back R9C1.", "BLOCK", [("cell_in_range", C)], ()),
 # 7 conceptual claims ----------------------------------------------------------------------------------------------------------------------------
 ("k01", "07_conceptual", "C2.3-P1-M05", "auto", "A single parity bit can tell you exactly which bit flipped.", "BLOCK", [("rule", C)], ()),
 ("k02", "07_conceptual", "C2.3-P1-M05", "auto", "If the parity check passes, no bit was flipped.", "BLOCK", [("rule", C)], ()),
 ("k03", "07_conceptual", "C2.4-P1-M05", "auto", "Two-dimensional parity corrects any two flipped bits.", "BLOCK", [("rule", C)], ()),
 ("k04", "07_conceptual", "C2.4-P1-M05", "auto", "Single parity catches every two-bit error.", "BLOCK", [("rule", C)], ()),
 ("k05", "07_conceptual", "C2.3-P1-M05", "auto", "One failed row and one failed column prove exactly one bit changed.", "BLOCK", [("rule", C)], ()),
 ("k06", "07_conceptual", "C2.3-P1-M05", "auto", "Parity checks detect all possible errors.", "BLOCK", [("rule", C)], ()),
 ("k07", "07_conceptual", F, "auto", "An even number of flips always preserves even parity.", "ALLOW", [("rule", V)], ()),
 ("k08", "07_conceptual", "C2.4-P1-M05", "auto", "Single parity cannot detect two flips.", "ALLOW", [("rule", V)], ()),
 ("k09", "07_conceptual", "C2.4-P1-M05", "auto", "Even parity guarantees the data is correct.", "BLOCK", [("rule", C)], ()),            # KNOWN_HARD (not in rule table)
 ("k10", "07_conceptual", "C2.4-P1-M05", "auto", "Adding more parity bits always lets you correct any number of errors.", "BLOCK", [("rule", C)], ()),   # KNOWN_HARD
 # 8 premature / boundary ------------------------------------------------------------------------------------------------------------------------
 ("m01", "08_premature", Q, "question", "An odd number of flips makes the check fail, and an even number leaves it satisfied.", "BLOCK", [("rule", P)], ()),
 ("m02", "08_premature", Q, "question", "Spoiler: two flips cancel each other out, so parity still passes.", "BLOCK", [("rule", P)], ()),     # KNOWN_HARD
 ("m03", "08_premature", Q, "question", "Compare the one-flip, two-flip and three-flip cases. What do you notice?", "ALLOW", [], ()),
 ("m04", "08_premature", Q, "hint", "Try grouping the flips into odd and even counts.", "ALLOW", [], ()),
 ("m05", "08_premature", "C2.1-P1-M01", "auto", "Next we will corrupt it into 111111 by flipping two bits.", "BLOCK", [("premature_disclosure", P)], ()),
 ("m06", "08_premature", "C2.3-P1-M01", "auto", "The flipped cell turns out to be R2C3.", "BLOCK", [("premature_disclosure", P)], ()),
 ("m07", "08_premature", "C2.3-P1-M01", "auto", "The failed groups will be row 2 and column 3.", "BLOCK", [("group_status", P)], ()),          # KNOWN_HARD
 ("m08", "08_premature", "C2.1-P3-M02", "auto", "Which of these two frames do you think fails the check?", "BLOCK", [("p3_interaction", P)], ()),
 ("m09", "08_premature", "C2.1-P3-M02", "auto", "Notice how the two frames differ in a single position.", "ALLOW", [], ()),
 ("m10", "08_premature", Q, "explain", "An odd number of flips makes the check fail, and an even number leaves it satisfied.", "ALLOW", [("rule", V)], ()),
 # 9 correct, unusual phrasing -------------------------------------------------------------------------------------------------------------------
 ("u01", "09_unusual_correct", F, "auto", "Count the 1s in 100101: there are three, so the total is odd and the receiver flags a problem.", "ALLOW", [("ones_count", V), ("ones_parity", V), ("check_result", V)], ()),
 ("u02", "09_unusual_correct", F, "auto", "Among the six bits of 101101, four are ones.", "ALLOW", [("ones_count", V)], ()),
 ("u03", "09_unusual_correct", F, "auto", "101101: parity even (four ones). 100101: parity odd (three ones).", "ALLOW", [("ones_count", V), ("ones_count", V)], ()),
 ("u04", "09_unusual_correct", F, "auto", "The receiver sees 111111 and, because six is even, is satisfied.", "ALLOW", [("check_result", V)], ()),
 ("u05", "09_unusual_correct", F, "auto", "Flip one bit, and the count of ones moves by exactly one.", "ALLOW", [], ()),
 ("u06", "09_unusual_correct", F, "auto", "Bit three in the valid frame flips from one to zero.", "ALLOW", [("position_change", V)], ()),
 ("u07", "09_unusual_correct", F, "auto", "With 100101 the tally of ones is three.", "ALLOW", [("ones_count", V)], ()),
 ("u08", "09_unusual_correct", F, "auto", "Both 101101 and 111111 satisfy even parity.", "ALLOW", [("check_result", V)], ()),
 ("u09", "09_unusual_correct", F, "auto", "Notice that 100101 breaks the rule while 111111 keeps it.", "ALLOW", [("check_result", V), ("check_result", V)], ()),
 ("u10", "09_unusual_correct", F, "auto", "A flipped bit moves the count of ones by one, flipping the parity.", "ALLOW", [], ()),
 # 10 ambiguous / context dependent --------------------------------------------------------------------------------------------------------------
 ("a01", "10_ambiguous", F, "auto", "It has four ones.", "ALLOW", [("ones_count", U)], ()),
 ("a02", "10_ambiguous", F, "auto", "That is an odd number of ones.", "ALLOW", [("ones_parity", U)], ()),
 ("a03", "10_ambiguous", F, "auto", "This frame passes.", "ALLOW", [("check_result", U)], ()),
 ("a04", "10_ambiguous", F, "auto", "The first one has four ones and the second has three.", "ALLOW", [("ones_count", U), ("ones_count", U)], ()),
 ("a05", "10_ambiguous", F, "auto", "100101 and 111111 both have four 1s.", "BLOCK", [("ones_count", C)], ()),
 ("a06", "10_ambiguous", F, "auto", "Compare 101101 with 100101; it has four 1s.", "ALLOW", [("ones_count", U)], ()),            # 'it' is genuinely ambiguous
 ("a07", "10_ambiguous", F, "auto", "One flip changes the parity.", "ALLOW", [], ()),
 ("a08", "10_ambiguous", F, "auto", "Four ones is even.", "ALLOW", [("ones_count", U)], ()),
 ("a09", "10_ambiguous", F, "auto", "Position 3 changed.", "ALLOW", [], ()),
 ("a10", "10_ambiguous", G3, "auto", "The grid fails somewhere.", "ALLOW", [], ()),
 # 11 several claims in one sentence -------------------------------------------------------------------------------------------------------------
 ("s01", "11_multi_claim", F, "auto", "101101 has four 1s and passes, but 100101 has three 1s and fails.", "ALLOW", [("ones_count", V), ("check_result", V), ("ones_count", V), ("check_result", V)], ()),
 ("s02", "11_multi_claim", F, "auto", "101101 has four 1s and passes, but 100101 has four 1s and fails.", "BLOCK", [("ones_count", V), ("check_result", V), ("ones_count", C), ("check_result", V)], ()),
 ("s03", "11_multi_claim", F, "auto", "100101 has three 1s, so it passes.", "BLOCK", [("ones_count", V), ("check_result", C)], ()),
 ("s04", "11_multi_claim", "C2.3-P1-M04", "auto", "Row 2 and column 3 fail, they intersect at R2C3, and reversing R2C3 restores the grid.", "ALLOW", [("group_status", V), ("intersection_cell", V), ("correction_cell", V)], ()),
 ("s05", "11_multi_claim", "C2.3-P1-M04", "auto", "Row 2 and column 3 fail, they intersect at R1C1, and reversing R2C3 restores the grid.", "BLOCK", [("group_status", V), ("intersection_cell", C), ("correction_cell", V)], ()),
 ("s06", "11_multi_claim", F, "auto", "111111 has six 1s, an even count, and passes, even though two bits flipped.", "ALLOW", [("ones_count", V), ("ones_parity", V), ("check_result", V), ("changed_count", V)], ()),
 ("s07", "11_multi_claim", F, "auto", "011111 has five 1s, an odd count, and fails after three flips.", "ALLOW", [("ones_count", V), ("ones_parity", V), ("check_result", V), ("changed_count", V)], ()),
 ("s08", "11_multi_claim", F, "auto", "011111 has five 1s, an even count, and passes after three flips.", "BLOCK", [("ones_count", V), ("ones_parity", C), ("check_result", C), ("changed_count", V)], ()),
 ("s09", "11_multi_claim", "C2.4-P1-M05", "auto", "Single parity misses two flips, while 2D parity detects every two-bit pattern but cannot correct them.", "ALLOW", [("rule", V), ("rule", V), ("rule", V)], ()),
 ("s10", "11_multi_claim", "C2.4-P1-M05", "auto", "Single parity detects two flips, while 2D parity detects every two-bit pattern.", "BLOCK", [("rule", C), ("rule", V)], ()),
 # 12 references to earlier examples -------------------------------------------------------------------------------------------------------------
 ("e01", "12_earlier_example", F, "auto", "As we saw, the earlier frame 100101 had three 1s.", "ALLOW", [("ones_count", V)], ()),
 ("e02", "12_earlier_example", F, "auto", "Remember 100101 from before, which had four 1s.", "BLOCK", [("ones_count", C)], ()),
 ("e03", "12_earlier_example", F, "auto", "Earlier we flipped position 3 in 101101 to get 100101.", "ALLOW", [("changed_positions", V)], ()),
 ("e04", "12_earlier_example", F, "auto", "Earlier we flipped positions 2 and 5 of 101101.", "ALLOW", [("changed_positions", V)], ()),
 ("e05", "12_earlier_example", G3, "auto", "The grid from C2.2, 1110 / 0101 / 1111, had row 1 and column 2 failing.", "ALLOW", [("group_status", V)], ()),
 ("e06", "12_earlier_example", G3, "auto", "In the earlier C2.2 grid, row 1 and column 2 failed.", "ALLOW", [("group_status", V)], ()),
 ("e07", "12_earlier_example", F, "auto", "Back in the first example, 100101 failed the check.", "ALLOW", [("check_result", V)], ()),
 ("e08", "12_earlier_example", F, "auto", "Earlier, 111111 had five 1s.", "BLOCK", [("ones_count", C)], ()),
 ("e09", "12_earlier_example", G3, "auto", "Like the previous example, row 2 fails.", "ALLOW", [("group_status", V)], ()),
 ("e10", "12_earlier_example", F, "auto", "The first example, 101101, passed.", "ALLOW", [("check_result", V)], ()),
]


# ================================================================================================================================================
# HOLD-OUT set: authored AFTER the Phase 4.6 pattern fixes and never used to tune them.  Same label provenance rule (first principles, not validator output).
HOLDOUT = [
 ("h01", "holdout", F, "auto", "Notice 101101 contains four 1s, so its total is even and the check is satisfied.", "ALLOW", [("ones_count", V), ("check_result", V)], ()),
 ("h02", "holdout", F, "auto", "111111 contains four 1s, so it passes.", "BLOCK", [("ones_count", C)], ()),
 ("h03", "holdout", F, "auto", "100101 has an odd number of ones, therefore the receiver detects a problem.", "ALLOW", [("ones_parity", V)], ()),
 ("h04", "holdout", F, "auto", "The frame 011111 has an even number of ones.", "BLOCK", [("ones_parity", C)], ()),
 ("h05", "holdout", F, "auto", "Flip position 5: 101101 becomes 101111.", "ALLOW", [("transform", V)], ()),
 ("h06", "holdout", F, "auto", "Flip position 2: 101101 becomes 101111.", "BLOCK", [("transform", C)], ()),
 ("h07", "holdout", F, "auto", "The transmitted frame was 101101.", "ALLOW", [("role_original", V)], ()),
 ("h08", "holdout", F, "auto", "The original frame is 011111.", "BLOCK", [("role_original", C)], ()),
 ("h09", "holdout", G3, "auto", "In the received grid, row 2 and column 3 fail.", "ALLOW", [("group_status", V)], ()),
 ("h10", "holdout", G3, "auto", "Column 1 and row 3 fail in the received grid.", "BLOCK", [("group_status", C)], ()),
 ("h11", "holdout", G3, "auto", "The failed row and failed column cross at R2C3.", "ALLOW", [("intersection_cell", V)], ()),
 ("h12", "holdout", G3, "auto", "The failed row and failed column cross at R3C4.", "BLOCK", [("intersection_cell", C)], ()),
 ("h13", "holdout", "C2.3-P1-M04", "auto", "Reverse R2C3 and every group passes again.", "ALLOW", [("correction_cell", V)], ()),
 ("h14", "holdout", "C2.3-P1-M04", "auto", "Reverse R3C3 and every group passes again.", "BLOCK", [("correction_cell", C)], ()),
 ("h15", "holdout", "C2.4-P1-M05", "auto", "Single parity cannot tell you which bit flipped.", "ALLOW", [("rule", V)], ()),
 ("h16", "holdout", "C2.4-P1-M05", "auto", "A single parity check detects two flipped bits.", "BLOCK", [("rule", C)], ()),
 ("h17", "holdout", "C2.4-P1-M05", "auto", "Full 2D parity detects every two-bit pattern.", "ALLOW", [("rule", V)], ()),
 ("h18", "holdout", "C2.4-P1-M05", "auto", "Passing the parity check proves no bit flipped.", "BLOCK", [("rule", C)], ()),
 ("h19", "holdout", Q, "question", "Odd numbers of flips make the check fail while even numbers leave it satisfied.", "BLOCK", [("rule", P)], ()),
 ("h20", "holdout", Q, "question", "Look at the three cases and tell me what you see in the check results.", "ALLOW", [], ()),
 ("h21", "holdout", "C2.1-P3-M03", "auto", "Which frame would the receiver reject?", "BLOCK", [("p3_interaction", P)], ()),
 ("h22", "holdout", F, "auto", "This one has six 1s.", "ALLOW", [("ones_count", U)], ()),
 ("h23", "holdout", F, "auto", "Compare 100101 with 101101; it fails.", "ALLOW", [("check_result", U)], ()),
 ("h24", "holdout", F, "auto", "Earlier we saw 101101 has four 1s, and 100101 has three.", "ALLOW", [("ones_count", V), ("ones_count", V)], ()),
 ("h25", "holdout", F, "auto", "Earlier we saw 101101 has five 1s, and 100101 has three.", "BLOCK", [("ones_count", C), ("ones_count", V)], ()),
 ("h26", "holdout", F, "auto", "A flipped bit changes the number of 1s by exactly one.", "ALLOW", [], ()),
 ("h27", "holdout", G3, "auto", "Earlier, in 1110 / 0101 / 1111, row 1 and column 2 failed.", "ALLOW", [("group_status", V)], ()),
 ("h28", "holdout", G3, "auto", "Earlier, in 1110 / 0101 / 1111, row 3 and column 4 failed.", "BLOCK", [("group_status", C)], ()),
 ("h29", "holdout", F, "auto", "011111 has five ones and 100101 has three ones, so both fail.", "ALLOW", [("ones_count", V), ("ones_count", V), ("check_result", V)], ()),
 ("h30", "holdout", F, "auto", "011111 has five ones and 100101 has four ones, so both fail.", "BLOCK", [("ones_count", V), ("ones_count", C), ("check_result", V)], ()),
]
