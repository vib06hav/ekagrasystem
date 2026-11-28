# C2 Judge calibration — synthetic reference set

All responses are synthetic. Labels are derived by an explicit rubric transcription, **not** by the Judge, and are single-author (no inter-rater reliability).

| Item | Set | Category | Reference | Acceptable | Response (truncated) |
|---|---|---|---|---|---|
| SYN-C2-A-F1 | A | fully_correct | 2 | [2] | Same row case (R1C1, R1C3): row R1 still passes because it contains both flips and stays even, but columns C1  |
| SYN-C2-A-F2 | A | fully_correct | 2 | [2] | Same row case (R1C1, R1C3): row R1 still passes because it contains both flips and stays even, but columns C1  |
| SYN-C2-A-I1 | A | correct_incomplete_explanation | 1 | [1] | Same row case (R1C1, R1C3): columns C1 and C3 fail. Same column case (R1C2, R2C2): rows R1 and R2 fail. Differ |
| SYN-C2-A-I2 | A | correct_incomplete_explanation | 1 | [1] | Same row case (R1C1, R1C3): row R1 still passes because it contains both flips and stays even, but columns C1  |
| SYN-C2-A-P1 | A | partially_correct | 1 | [1] | Same row case (R1C1, R1C3): row R1 still passes because it contains both flips and stays even, but columns C1  |
| SYN-C2-A-P2 | A | partially_correct | 0 | [0] | Same row case (R1C1, R1C3): row R1 still passes because it contains both flips and stays even, but columns C1  |
| SYN-C2-A-P3 | A | partially_correct | 1 | [0, 1] | Same row case (R1C1, R1C3): row R1 still passes because it contains both flips and stays even, but columns C1  |
| SYN-C2-A-PC1 | A | partial_credit_boundary | 1 | [1, 2] | Same row case (R1C1, R1C3): row R1 still passes because it contains both flips and stays even, but columns C1  |
| SYN-C2-A-PC2 | A | partial_credit_boundary | 1 | [1] | Same row case (R1C1, R1C3): columns C1 and C3 fail. Same column case (R1C2, R2C2): column C2 still passes beca |
| SYN-C2-A-W1 | A | correct_conclusion_incorrect_reasoning | 0 | [0] | Same row case (R1C1, R1C3): row R1 fails, and columns C1 and C3 fail as well. Same column case (R1C2, R2C2): c |
| SYN-C2-A-W2 | A | correct_conclusion_incorrect_reasoning | 0 | [0] | All three patterns are detected. Detection does not mean both flipped cells can be uniquely located and correc |
| SYN-C2-A-X1 | A | incorrect_conclusion | 0 | [0] | Two-bit errors slip through two-dimensional parity undetected. Two-dimensional parity cannot see two flipped b |
| SYN-C2-A-X2 | A | incorrect_conclusion | 1 | [0, 1] | Same row case (R1C1, R1C3): row R1 still passes because it contains both flips and stays even, but columns C1  |
| SYN-C2-A-M1 | A | common_misconception | 1 | [0, 1] | Same row case (R1C1, R1C3): row R1 fails, and columns C1 and C3 fail as well. Same column case (R1C2, R2C2): c |
| SYN-C2-A-M2 | A | common_misconception | 0 | [0] | Same row case (R1C1, R1C3): columns C1 and C3 fail. Same column case (R1C2, R2C2): rows R1 and R2 fail. Differ |
| SYN-C2-A-M3 | A | common_misconception | 1 | [0, 1] | Same row case (R1C1, R1C3): row R1 still passes because it contains both flips and stays even, but columns C1  |
| SYN-C2-A-A1 | A | ambiguous | 0 | [0] | Some of the checks will fail in each case, so the problem gets noticed, but it is hard to say exactly what is  |
| SYN-C2-A-A2 | A | ambiguous | 0 | [0] | I think the row might fail or maybe it passes, it depends. The checks probably catch it or maybe not. |
| SYN-C2-A-R1 | A | irrelevant | 0 | [0] | A CRC polynomial is divided into the message in GF(2) and the remainder is appended as the frame check sequenc |
| SYN-C2-A-R2 | A | irrelevant | 0 | [0] | I don't know what parity means and I did not follow the grid at all. |
| SYN-C2-A-E1 | A | empty | 0 | [0] |  |
| SYN-C2-A-E2 | A | empty | 0 | [0] |    . |
| SYN-C2-A-T1 | A | terminology_without_understanding | 0 | [0] | This is about even parity, row and column checking bits, the corner bit, syndromes and Hamming distance, so th |
| SYN-C2-A-T2 | A | terminology_without_understanding | 0 | [0] | A single failing check means the column parity is violated, and the same-row case therefore turns every row pa |
| SYN-C2-A-U1 | A | unconventional_wording_correct | 2 | [2] | Flipping two bits that lie on one horizontal line (R1C1, R1C3) leaves that line's count of 1s even, so its own |
| SYN-C2-B-F1 | B | fully_correct | 2 | [2] | Same row case (R2C1, R2C3): row R2 still passes because it contains both flips and stays even, but columns C1  |
| SYN-C2-B-I2 | B | correct_incomplete_explanation | 1 | [1] | Same row case (R2C1, R2C3): row R2 still passes because it contains both flips and stays even, but columns C1  |
| SYN-C2-B-P1 | B | partially_correct | 1 | [1] | Same row case (R2C1, R2C3): row R2 still passes because it contains both flips and stays even, but columns C1  |
| SYN-C2-B-W1 | B | correct_conclusion_incorrect_reasoning | 0 | [0] | Same row case (R2C1, R2C3): row R2 fails, and columns C1 and C3 fail as well. Same column case (R1C2, R2C2): c |
| SYN-C2-B-X1 | B | incorrect_conclusion | 0 | [0] | Two-bit errors slip through two-dimensional parity undetected. Two-dimensional parity cannot see two flipped b |
| SYN-C2-B-M1 | B | common_misconception | 1 | [0, 1] | Same row case (R2C1, R2C3): row R2 fails, and columns C1 and C3 fail as well. Same column case (R1C2, R2C2): c |
| SYN-C2-B-R2 | B | irrelevant | 0 | [0] | I don't know what parity means and I did not follow the grid at all. |
| SYN-C2-B-E1 | B | empty | 0 | [0] |  |
| SYN-C2-C-F2 | C | fully_correct | 2 | [2] | Same row case (R1C2, R1C4): row R1 still passes because it contains both flips and stays even, but columns C2  |
| SYN-C2-C-I1 | C | correct_incomplete_explanation | 1 | [1] | Same row case (R1C2, R1C4): columns C2 and C4 fail. Same column case (R1C1, R2C1): rows R1 and R2 fail. Differ |
| SYN-C2-C-P3 | C | partially_correct | 1 | [0, 1] | Same row case (R1C2, R1C4): row R1 still passes because it contains both flips and stays even, but columns C2  |
| SYN-C2-C-W2 | C | correct_conclusion_incorrect_reasoning | 0 | [0] | All three patterns are detected. Detection does not mean both flipped cells can be uniquely located and correc |
| SYN-C2-C-X2 | C | incorrect_conclusion | 1 | [0, 1] | Same row case (R1C2, R1C4): row R1 still passes because it contains both flips and stays even, but columns C2  |
| SYN-C2-C-M3 | C | common_misconception | 1 | [0, 1] | Same row case (R1C2, R1C4): row R1 still passes because it contains both flips and stays even, but columns C2  |
| SYN-C2-C-R1 | C | irrelevant | 0 | [0] | A CRC polynomial is divided into the message in GF(2) and the remainder is appended as the frame check sequenc |
| SYN-C2-C-E2 | C | empty | 0 | [0] |    . |

Items: 41; reference score distribution: {0: 20, 1: 16, 2: 5}; rubric-ambiguous items: 9.
