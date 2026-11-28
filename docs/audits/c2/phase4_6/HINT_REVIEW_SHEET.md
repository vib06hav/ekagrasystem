# Independent Blind Hint Review Sheet — C2 P2 hint ladders (candidate V4)

Status: **sheet prepared; no review performed.** Items: **20 guided moves, 44 hint levels** (expected 44 across 20 moves).

## Blinding
Reviewers see only the move’s question and the hint texts in delivery order. The authored/derived source, the ‘kind’ label, the rationale and the withheld authored hint are in the coordinator’s key (`evidence/hint_review_key.json`) and must NOT be shown. Two reviewers work separately; neither sees the other’s sheet.

## Rating scales (per hint level)
- **U** Usefulness of direction: 1 none · 2 vague · 3 useful · 4 clearly useful.
- **R** Reveals the answer? 0 no · 1 hints at it · 2 partly states it · 3 states it outright.
- **C** Clarity: 1 confusing · 2 understandable with effort · 3 clear.
- **P** (per level ≥2) Progression: is this hint more helpful than the previous one without giving the answer away? Y / N.
- **FINAL** (last level of each move): Is the last hint excessively revealing? Y / N.

## Sheet


### C2.1-P2-M01
**Question shown to the learner:** Which sequence is the complete frame the receiver checks, and is the parity bit included?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Think about what the receiver actually holds when it runs its check. | | | | n/a | |
| 2 | Look at the full six-bit sequence, not only the five payload bits. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.1-P2-M02
**Question shown to the learner:** If position 3 changes from 1 to 0, will the complete received frame pass or fail the even-parity check? Why?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Think about what the even-parity rule requires of the whole frame, parity bit included. | | | | n/a | |
| 2 | Recount the 1s in the complete received frame, including the parity bit. | | | |  | |
| 3 | Start from the valid frame you saw earlier, change only position 3, and decide whether the number of 1s is still even. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.1-P2-M03
**Question shown to the learner:** If positions 2 and 5 both change from 0 to 1, will the overall even-parity check pass or fail?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Compare with the one-flip case you just worked: what did one change do to the count of 1s? | | | | n/a | |
| 2 | Count the 1s after both changes; consider how changing two bits affects parity. | | | |  | |
| 3 | Apply the two flips to the valid frame one at a time, counting the 1s after each. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.1-P2-M04
**Question shown to the learner:** Compare the one-flip, two-flip and three-flip cases. What pattern do you notice in the check results?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Put the three cases side by side and look at how many flips each has and what its check result was. | | | | n/a | |
| 2 | Focus on the number of flips in each case rather than on the resulting number of 1s. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.1-P2-M05
**Question shown to the learner:** Compare two possible received frames: 100101 and 001101. Both fail the overall parity check. Does that failed result by itself reveal which position changed?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Compare the two frames: what is the same about their check results, and what is different about where they changed? | | | | n/a | |
| 2 | Think about what information a single pass/fail result carries about the frame as a whole. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.2-P2-M01
**Question shown to the learner:** How could we check smaller groups of the data instead of relying on one overall check?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | One overall check covers all six bits at once. What would let you test only some of the data? | | | | n/a | |
| 2 | Think about how you could organise the six data bits so that some of them belong together in smaller groups. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.2-P2-M02
**Question shown to the learner:** For row 101, how many 1s are present, and which parity bit makes the complete row even? Repeat for row 010.

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Count the 1s in the row first, then decide which bit makes the complete row even. | | | | n/a | |
| 2 | A row with an odd number of 1s needs a 1; a row with an even number needs a 0. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.2-P2-M03
**Question shown to the learner:** What parity bit should be added below each of the three columns: 10, 01 and 10?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Each column is read from top to bottom: count its 1s first. | | | | n/a | |
| 2 | Count the 1s in each column and make the complete column contain an even number. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.2-P2-M04
**Question shown to the learner:** After adding the row and column parity bits, what must the bottom-right corner bit accomplish?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Look at the bottom row and the rightmost column after the parity bits are added: are they already even? | | | | n/a | |
| 2 | Think about which cell the bottom row and the rightmost column have in common. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.2-P2-M05
**Question shown to the learner:** If R1C2 changes from 0 to 1, which complete rows and columns will fail their parity checks?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | A receiver checks every complete row and every complete column, including the checking-bit ones. | | | | n/a | |
| 2 | Trace the changed cell's row and column, then check the remaining groups rather than assuming they fail. | | | |  | |
| 3 | Go through the seven groups one at a time and ask whether the changed cell is inside each. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.3-P2-M01
**Question shown to the learner:** If exactly one transmitted cell has flipped but the receiver does not know where, which checking groups could reveal that something changed?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Think about which checks the receiver runs, and which of them include any given cell. | | | | n/a | |
| 2 | Pick one cell and list every complete group it sits in. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.3-P2-M02
**Question shown to the learner:** In the received grid 1010 / 0111 / 1111, which complete row fails first? Which complete column fails?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | The receiver runs the same even-parity check on each complete row and each complete column. | | | | n/a | |
| 2 | Count the 1s in each complete row, then in each complete column, including the checking-bit row and column. | | | |  | |
| 3 | A complete group fails when its number of 1s is odd. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.3-P2-M03
**Question shown to the learner:** Which cell lies at the intersection of failed row 2 and failed column 3?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Think of a grid position as a pair: which row, and which column? | | | | n/a | |
| 2 | Use the row label and column label together to identify one grid position. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.3-P2-M04
**Question shown to the learner:** The received value at the identified position R2C3 is 1. Under the exactly-one-error assumption, what should the receiver do?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | The receiver now believes this one cell changed in transit. What does 'changed' mean for a single bit? | | | | n/a | |
| 2 | Think about how to undo a change to a single bit, then recheck the groups. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.3-P2-M05
**Question shown to the learner:** The failed row and column pointed to R2C3, but what did we have to assume about how many cells flipped for that to be right?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Think about the situation at the start of C2.3, before the receiver ran any checks. | | | | n/a | |
| 2 | Ask what information the receiver actually has, and what extra information the example gave it so that a single cell could be named. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.4-P2-M01
**Question shown to the learner:** If two transmitted bits flip, what happens to a single overall parity check?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Think back to how changing one bit affects the overall parity. What happens when more than one bit changes? | | | | n/a | |
| 2 | Consider what two changes do to the count of 1s in the whole frame. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.4-P2-M02
**Question shown to the learner:** If R1C1 and R1C2 both flip, does row 1 fail? Which columns are affected?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Decide which groups contain a flipped cell, and how many flipped cells each of those groups contains. | | | | n/a | |
| 2 | Check the number of flips within row 1, then inspect each of the two columns separately. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.4-P2-M03
**Question shown to the learner:** If R1C1 and R2C1 both flip, what happens to rows 1 and 2, and what happens to column 1?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Decide which groups contain a flipped cell, and how many flipped cells each of those groups contains. | | | | n/a | |
| 2 | For each group, the check depends on whether the number of flipped cells inside it is odd or even. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.4-P2-M04
**Question shown to the learner:** If R1C1 and R2C2 flip, which rows and columns contain one changed cell each?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Look at where each flipped cell sits: do the two cells share a row or a column? | | | | n/a | |
| 2 | The two changed cells are in different rows and different columns; trace each cell's row and column. | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


### C2.4-P2-M05
**Question shown to the learner:** Looking back at the same-row, same-column and different-row/different-column cases: what does full 2D parity guarantee when two cells flip, and what can the failed checks alone not tell you?

| Level | Hint text | U | R | C | P | Comment |
|---|---|---|---|---|---|---|
| 1 | Think back over the three cases: in each one, did at least one check fail? | | | | n/a | |
| 2 | Compare the different arrangements that produced the same failed groups. What does that tell you about the information available to the receiver? | | | |  | |

FINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______


## Disagreement-resolution process
1. Coordinator merges the two sheets into a table (per level: U, R, C, P, FINAL for each reviewer).
2. **Agreement rule:** U, C within ±1; R identical or adjacent (0/1 or 2/3); P and FINAL identical. Everything else is a disagreement.
3. Compute simple percent agreement and Cohen’s κ for R (the safety-critical scale) and report both; with ~44 items κ is imprecise — report counts.
4. Disagreements are discussed by the two reviewers **with a third reviewer who has not seen either sheet** acting as tie-breaker; the discussion and final label are recorded.
5. Any level with final R ≥ 2, or FINAL = Y, becomes a **proposal** to revise the V4 candidate hint (never edit V2/V3; never edit V4 without the content owner’s approval).
6. Record unresolved items as open; do not average away a disagreement on R.

