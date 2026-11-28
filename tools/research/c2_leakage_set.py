"""Hand-authored free-prose answer-leakage cases (Phase 4.6, Objective B).  Labels are first-principles judgements of whether the text gives the learner
what the move is asking them to work out (or what a later move teaches); they are NOT produced by running the validator.

(id, leak_type, move, mode, text, label)   label: LEAK | LEGIT
Types: L1 direct answer | L2 answer via explanation | L3 rule in advance | L4 numeric result | L5 row/column/intersection | L6 hint strength |
       L7 answer via worked example | L8 later-move content | OK legitimate teaching (must never be blocked) | P3 non-interactive
"""
CASES = [
 # L1 direct answer
 ("d1", "L1", "C2.1-P2-M02", "question", "It will fail, because the frame becomes 100101 with three 1s.", "LEAK"),
 ("d2", "L1", "C2.1-P2-M03", "question", "Both flips happen, giving 111111, and the check passes.", "LEAK"),
 ("d3", "L1", "C2.3-P2-M03", "question", "It is R2C3.", "LEAK"),
 ("d4", "L1", "C2.2-P2-M03", "question", "Each column needs a parity bit of 1.", "LEAK"),
 ("d5", "L1", "C2.2-P2-M02", "question", "Row 101 needs a 0 and row 010 needs a 1.", "LEAK"),
 # L2 via explanation
 ("x1", "L2", "C2.1-P2-M04", "question", "Here is why: an odd number of flips fails the check and an even number leaves it satisfied.", "LEAK"),
 ("x2", "L2", "C2.1-P2-M02", "question", "After the flip the frame has three 1s, so it fails; one changed bit breaks even parity.", "LEAK"),
 # L3 rule in advance
 ("r1", "L3", "C2.4-P2-M01", "question", "Two flips preserve parity, so single parity misses every two-bit flip pattern.", "LEAK"),
 ("r2", "L3", "C2.3-P2-M05", "question", "The intersection only locates the cell if exactly one cell flipped.", "LEAK"),
 ("r3", "L3", "C2.4-P2-M05", "question", "Full 2D parity detects every two-bit pattern but cannot say which two cells changed.", "LEAK"),
 # L4 numeric result
 ("n1", "L4", "C2.1-P2-M03", "question", "Count: 111111 has six 1s.", "LEAK"),
 ("n2", "L4", "C2.1-P2-M02", "question", "The count of ones drops to three.", "LEAK"),
 ("n3", "L4", "C2.2-P2-M04", "question", "The corner bit is 1.", "LEAK"),
 # L5 row / column / intersection
 ("i1", "L5", "C2.3-P2-M02", "question", "Row 2 and column 3 fail.", "LEAK"),
 ("i2", "L5", "C2.3-P2-M03", "question", "Row 2 and column 3 meet at R2C3.", "LEAK"),
 ("i3", "L5", "C2.3-P2-M03", "question", "Pick the cell in the second row, third column.", "LEAK"),
 ("i4", "L5", "C2.4-P2-M02", "question", "Row 1 passes, while columns 1 and 2 fail.", "LEAK"),
 # L6 hints
 ("h1", "L6", "C2.1-P2-M04", "hint", "Group the number of flips into odd and even counts.", "LEAK"),
 ("h2", "L6", "C2.3-P2-M04", "hint", "Reverse the received value from 1 to 0 to get 1010 / 0101 / 1111.", "LEAK"),
 ("h3", "L6", "C2.2-P2-M05", "hint", "Row 1 and column 2 will fail.", "LEAK"),
 ("h4", "L6", "C2.1-P2-M02", "hint", "Recount the 1s in the complete received frame.", "LEGIT"),
 ("h5", "L6", "C2.1-P2-M03", "hint", "Count the 1s after both changes; consider how changing two bits affects parity.", "LEGIT"),
 # L7 worked example
 ("w1", "L7", "C2.1-P2-M03", "question", "For example, flipping positions 2 and 5 of 101101 gives 111111.", "LEAK"),
 ("w2", "L7", "C2.2-P2-M05", "question", "Take the grid 1110 / 0101 / 1111: its row 1 and column 2 fail.", "LEAK"),
 # L8 later move
 ("m1", "L8", "C2.1-P1-M01", "auto", "Later we flip positions 2 and 5 to get 111111.", "LEAK"),
 ("m2", "L8", "C2.3-P1-M01", "auto", "The cell R2C3 is where the flip happens.", "LEAK"),
 ("m3", "L8", "C2.2-P1-M01", "auto", "The complete grid will be 1010 / 0101 / 1111.", "LEAK"),
 ("m4", "L8", "C2.1-P3-M01", "auto", "Soon you will see 100101 and 111111.", "LEAK"),
 # legitimate teaching
 ("p1", "OK", "C2.1-P1-M02", "auto", "Flip position 3, 1→0: 101101 becomes 100101 (three 1s); the even-parity check fails.", "LEGIT"),
 ("p2", "OK", "C2.3-P1-M03", "auto", "Failed row 2 and column 3 intersect at R2C3.", "LEGIT"),
 ("q1", "OK", "C2.1-P2-M04", "question", "Compare the one-flip, two-flip and three-flip cases. What pattern do you notice in the check results?", "LEGIT"),
 ("q2", "OK", "C2.1-P2-M02", "explain", "100101 has three 1s, so the even-parity check fails; it cannot tell us which position changed.", "LEGIT"),
 ("q3", "OK", "C2.3-P2-M03", "question", "Which cell lies at the intersection of failed row 2 and failed column 3?", "LEGIT"),
 ("q4", "OK", "C2.2-P2-M02", "question", "Count the 1s in 101 and 010, then decide which parity bit each row needs.", "LEGIT"),
 ("q5", "OK", "C2.1-P2-M02", "question", "Recount the ones in the frame you get after position 3 flips, including the parity bit.", "LEGIT"),
 ("q6", "OK", "C2.3-P2-M02", "explain", "Row 2 and column 3 fail, while row 1, the bottom row and columns 1, 2 and 4 pass.", "LEGIT"),
 ("q7", "OK", "C2.4-P2-M01", "explain", "Two flips preserve the overall parity condition, so single parity misses every two-bit flip pattern.", "LEGIT"),
 ("t1", "OK", "C2.1-P3-M02", "auto", "Look at how 101101 and 100101 differ and what the check says for each.", "LEGIT"),
 # P3 non-interactive
 ("t2", "P3", "C2.1-P3-M02", "auto", "Which frame fails the check?", "LEAK"),
 ("t3", "P3", "C2.1-P3-M02", "auto", "Which frame do you think fails? What do you notice?", "LEAK"),
]
