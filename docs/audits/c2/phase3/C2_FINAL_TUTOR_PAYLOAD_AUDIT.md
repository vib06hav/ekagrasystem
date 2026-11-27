# C2 Final Tutor Payload Audit

*Method: for all 20 P2 moves of contract V3, the real `tutor_prompt` was built for the first guided turn, the serialized `[ACTIVE_MOVE_CONTEXT]` parsed, and then (a) every leaf value on each withheld answer path compared against the whole payload (excluding the question text, which may state its own premises), (b) every `RrCc` coordinate compared with the question, (c) the authored requirement compared with the payload, (d) the visual model for the question stage inspected for flags, notes and steps, (e) every learning-objective sentence read against the question by hand. Script: `evidence/payload_audit.py`; results reproducible. No AI provider was called.*

## Result
**The first audit found real leaks, all in learning-objective wording and one coordinate. All are fixed and covered by regression tests.** After the fix the audit finds no concrete answer, no target coordinate, no answer-bearing visual metadata and no hidden answer in notes, in all 18 isolated moves.

### Leaks found and fixed
| Move | Leak | Fix |
|---|---|---|
| C2.1-P2-M04 | Objective C2.1.O02 states the odd-flip-detected / even-flip-missed rule, which *is* the pattern the question asks for | objective withheld on the question turn |
| C2.1-P2-M02, M03 | Same objective; it entails the prediction in one step | withheld (documented as a judgement call: it is a general rule, not a value) |
| C2.4-P2-M05 | Objectives O02 ("detects every two-bit flip pattern"), O03 ("single parity misses…"), O05 ("does not generally guarantee unique correction") state the guarantee and the limitation, which are the answer; the literal-overlap rule missed them because the wording differs from the fact strings | withheld by an explicit table |
| C2.3-P2-M05 | Objective C2.3.O05 states the exactly-one-error assumption, which is the answer; and the located cell R2C3 (not needed for a conceptual question) was in the facts | objective withheld; `localized_position` withheld |
| C2.4-P2-M01 | O03 repeated the answer | already withheld (unchanged) |
| C2.1-P2-M05 *(exception)* | Its facts are premises, but the authored requirement ("Localization limit and both limitations explained") and objectives O03/O05 state the answer | **wording-only protection added** (see below) |

### Design of the fix
- `OBJECTIVE_WITHHELD` in `c2_answer_isolation.py`: an explicit per-move table. Objectives that **state a proposition equal to, or directly entailing, the answer** are withheld. Objectives phrased as tasks ("Distinguish…", "Contrast…") or stating only the premise are kept. **Nothing is removed wholesale**: every move that has any objective still shows the Tutor at least one, except C2.1-P2-M02/M03/M04, whose single objective is exactly the rule that decides the answer.
- After the learner replies, all objectives return unchanged (tested).
- The Judge is unchanged: it still receives the full facts, the authored completion evidence and the question.

## Per-move outcome (question-stage payload, V3)
| Move | Objectives withheld | Objectives kept | Facts chars sent |
|---|---|---|---|
| C2.1-P2-M01 | — | C2.1.O01 | 2 |
| C2.1-P2-M02 | C2.1.O02 | — | 2 |
| C2.1-P2-M03 | C2.1.O02 | — | 2 |
| C2.1-P2-M04 | C2.1.O02 | — | 599 |
| C2.1-P2-M05 | C2.1.O03, C2.1.O05 | C2.1.O04 | 646 |
| C2.2-P2-M01 | — | C2.2.O01, C2.2.O02 | 2 |
| C2.2-P2-M02 | — | C2.2.O03, C2.2.O05 | 29 |
| C2.2-P2-M03 | — | C2.2.O03, C2.2.O05 | 29 |
| C2.2-P2-M04 | — | C2.2.O04, C2.2.O05 | 2 |
| C2.2-P2-M05 | — | C2.2.O06 | 793 |
| C2.3-P2-M01 | — | C2.3.O01 | 173 |
| C2.3-P2-M02 | — | C2.3.O01, C2.3.O02 | 68 |
| C2.3-P2-M03 | — | C2.3.O02, C2.3.O03, C2.3.O05 | 258 |
| C2.3-P2-M04 | — | C2.3.O04 | 131 |
| C2.3-P2-M05 | C2.3.O05 | C2.3.O06 | 109 |
| C2.4-P2-M01 | C2.4.O03 | C2.4.O01, C2.4.O06 | 42 |
| C2.4-P2-M02 | — | C2.4.O01, C2.4.O02 | 80 |
| C2.4-P2-M03 | — | C2.4.O01, C2.4.O02 | 83 |
| C2.4-P2-M04 | — | C2.4.O01, C2.4.O02 | 98 |
| C2.4-P2-M05 | C2.4.O02, C2.4.O03, C2.4.O05 | C2.4.O04, C2.4.O06 | 521 |
All 18 isolated moves: no leaf of any withheld answer path is present anywhere in the payload (except where the question states it), the authored requirement/action are replaced by neutral text, the question-stage notice is present, and the visual model has no `located` / `changed` / `corrected` flag, no notes and no steps (clean for all 20 P2 moves).

## Coordinates still present, and why they are not answers
| Move | Coordinates present | Why acceptable |
|---|---|---|
| C2.2-P2-M05 | all 11 data/parity cell names (R1C1…R3C4) | `position_roles` is a static legend of which cells are data, row-parity, column-parity or corner. It names cells but marks none as changed or failed; the question itself states the flipped cell R1C2. The failed groups (the answer) are withheld. |
| C2.4-P2-M05 | R1C1, R1C2, R2C1, R2C2 | The three arrangements' flipped cells are the premise the question refers to ("same-row, same-column, different…"). The case *failed rows/columns* remain: they are evidence, not the stated guarantee/limitation (see residual 1). |
| C2.3-P2-M04 | R2C3 | stated by the question itself ("The received value at the identified position R2C3 is 1"). |
Where the coordinate is not stated by the question, a regression test asserts it is absent (`test_no_coordinate_other_than_the_questions_own_and_the_role_listing_reaches_the_tutor`, 20 cases).

## Tutor still has useful scaffolding
After isolation the Tutor keeps: the whole authored question, the premise facts (for example the received grid in C2.3-M02/M03, the case results in C2.1-M04, the assumption scope in C2.3-M05), the remaining objectives, the mathematical rules, the pedagogy and the doubt/clarification mechanism, plus the notice explaining that full facts arrive after the reply. For six moves the facts are reduced to almost nothing (2 chars) because the facts *are* the answer (construction questions in C2.1-M01–M03 and C2.2-M01, M04); the question and the visual are what the learner works from, so asking it needs no more.

## The two non-isolated moves — documented reasons
1. **C2.3-P2-M01** — "If exactly one transmitted cell has flipped but the receiver does not know where, which checking groups could be affected?" Facts contain only the valid initial grid (the premise); the authored requirement names the *assumption and affected groups* but no value, cell or result; the single objective states the premise (a transmission in which exactly one cell flips). Nothing answer-bearing exists to withhold. Verified payload: no concrete answer, no target coordinate.
2. **C2.1-P2-M05** — facts are premises only (the two frames; the question says both fail). Its authored requirement and objectives O03/O05 did state the answer, so **wording-only protection** now applies: neutral requirement/action and the two objectives withheld; facts unchanged. This is a deliberate, small extension of the approved exception: the exception (no fact isolation) stands, but the audit showed its wording was answer-bearing, and the owner's decision 3 requires wording that reveals the answer to be withheld.

## Residual limitations (honest)
1. **C2.4-P2-M05 case results** (failed rows/columns per arrangement) are retained; they are evidence from which a model could *derive* the limitation ("two cases give the same pattern shape…"). The stated guarantee and limitation are withheld. Withholding them would remove the data the question asks the learner to reason over.
2. **C2.1-P2-M02/M03/M04 have no objective at the question turn.** Deliberate; their only objective is the deciding rule.
3. Objective judgement is a human reading against each question (the table is the record). A purely automatic test can only check the table is applied, not that the table is right; the reasoning per move is in this report.
4. **Real-model behaviour was not tested.** This audit concerns what the code sends.
5. The authored hints are still not sent to the Tutor (C2-022, not approved).

## Tests added (all in `tests/test_c2_answer_isolation.py`, now 270 passing)
- every table-listed objective is withheld on the question turn **and restored after the reply** (10 cases);
- withholding is targeted, not wholesale; the Tutor keeps objectives where any are not answers;
- C2.3-M05 no longer receives the located cell;
- the two exceptions are exactly C2.1-P2-M05 and C2.3-P2-M01; C2.1-M05 is wording-only protected, facts untouched;
- no unexplained coordinate in any of the 20 question-stage payloads.
