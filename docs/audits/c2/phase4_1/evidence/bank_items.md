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

