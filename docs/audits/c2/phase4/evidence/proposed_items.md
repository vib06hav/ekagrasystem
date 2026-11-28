#### Set A

**Proposed MCQ2′ (localize and correct)** — received grid `0011 / 1110 / 0101`.
Stem: *The receiver checks every complete row and every complete column of the received grid below. Exactly one transmitted cell has flipped. Which statement gives the correct cell and the correct next step?*

- “The flipped cell is R2C1; reverse that bit.” — ✔
- “The flipped cell is R3C1; reverse that bit.” — ✘ misconception: right failed column, wrong row
- “The flipped cell is R2C2; reverse that bit.” — ✘ misconception: right failed row, wrong column
- “The flipped cell is R2C1; leave it, because the parity bits will fix it.” — ✘ misconception: right cell, but thinks the parity bits repair it

Working: failed groups R2, C1; intersection R2C1; received value there is 1, so reversing it restores `0011 / 0110 / 0101`.

**Proposed MCQ3′ (construct the bottom row)** — data `001 / 011`, even parity.
Stem: *A sender writes the data bits in the two rows shown, adds a row-checking bit to the end of each row, adds a column-checking bit under each data column, and adds a bottom-right cell that completes both the bottom row and the rightmost column. What is the complete bottom row?*

- `0101` — ✔ (completes the grid 0011 / 0110 / 0101)
- `1011` — ✘ misconception: uses odd parity for the column bits
- `0100` — ✘ misconception: columns right, corner wrong
- `1010` — ✘ misconception: odd parity for the whole row

#### Set B

**Proposed MCQ2′ (localize and correct)** — received grid `0001 / 1010 / 1001`.
Stem: *The receiver checks every complete row and every complete column of the received grid below. Exactly one transmitted cell has flipped. Which statement gives the correct cell and the correct next step?*

- “The flipped cell is R1C3; reverse that bit.” — ✔
- “The flipped cell is R3C3; reverse that bit.” — ✘ misconception: right failed column, wrong row
- “The flipped cell is R1C4; reverse that bit.” — ✘ misconception: right failed row, wrong column
- “The flipped cell is R1C3; leave it, because the parity bits will fix it.” — ✘ misconception: right cell, but thinks the parity bits repair it

Working: failed groups R1, C3; intersection R1C3; received value there is 0, so reversing it restores `0011 / 1010 / 1001`.

**Proposed MCQ3′ (construct the bottom row)** — data `001 / 101`, even parity.
Stem: *A sender writes the data bits in the two rows shown, adds a row-checking bit to the end of each row, adds a column-checking bit under each data column, and adds a bottom-right cell that completes both the bottom row and the rightmost column. What is the complete bottom row?*

- `1001` — ✔ (completes the grid 0011 / 1010 / 1001)
- `0111` — ✘ misconception: uses odd parity for the column bits
- `1000` — ✘ misconception: columns right, corner wrong
- `0110` — ✘ misconception: odd parity for the whole row

#### Set C

**Proposed MCQ2′ (localize and correct)** — received grid `0010 / 1111 / 1100`.
Stem: *The receiver checks every complete row and every complete column of the received grid below. Exactly one transmitted cell has flipped. Which statement gives the correct cell and the correct next step?*

- “The flipped cell is R1C4; reverse that bit.” — ✔
- “The flipped cell is R2C4; reverse that bit.” — ✘ misconception: right failed column, wrong row
- “The flipped cell is R1C1; reverse that bit.” — ✘ misconception: right failed row, wrong column
- “The flipped cell is R1C4; leave it, because the parity bits will fix it.” — ✘ misconception: right cell, but thinks the parity bits repair it

Working: failed groups R1, C4; intersection R1C4; received value there is 0, so reversing it restores `0011 / 1111 / 1100`.

**Proposed MCQ3′ (construct the bottom row)** — data `001 / 111`, even parity.
Stem: *A sender writes the data bits in the two rows shown, adds a row-checking bit to the end of each row, adds a column-checking bit under each data column, and adds a bottom-right cell that completes both the bottom row and the rightmost column. What is the complete bottom row?*

- `1100` — ✔ (completes the grid 0011 / 1111 / 1100)
- `0010` — ✘ misconception: uses odd parity for the column bits
- `1101` — ✘ misconception: columns right, corner wrong
- `0011` — ✘ misconception: odd parity for the whole row

