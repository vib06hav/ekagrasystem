# C2 V4 Hint Final Approval (all 44 levels)

**V4 is INACTIVE** (`ACTIVE_CONTRACT_ID["C2"]` is still V3). This records the wording the owner approved in Phase 4.2 and its verification. Approval itself is the owner's decision recorded in the Phase 4.2 instruction; nothing here activates V4.
**Labels:** **[V]** verified by an automated test · **[J]** judgement (reviewer = me; no second reviewer).

## 1. Totals
| | Count |
|---|---|
| Levels | 44 over 20 P2 moves |
| Authored, verbatim and unchanged | **10** |
| Derived (new), owner-approved | **34** (32 unchanged since Phase 4.1 + 2 revised in Phase 4.2) |
| P1 / P3 moves with a ladder | 0 |
V4 canonical contract hash after Phase 4.2: `d18b3a6e6250a38534bf5ef311c9ac1a62068273643a5aa699073842b2362d18` (Phase 4.1: `410761e4…`; it changes because of the two wordings and the C2-029 fix, both approved/required in Phase 4.2).

## 2. Changes made in Phase 4.2
| Move | Level | Before | After |
|---|---|---|---|
| C2.4-P2-M01 | L1 | Recall the C2.1 rule: how many flips made the single overall check fail? | Think back to how changing one bit affects the overall parity. What happens when more than one bit changes? |
| C2.4-P2-M05 | L2 | Now, for each case, ask whether the failed groups alone would let you name the two changed cells. | Compare the different arrangements that produced the same failed groups. What does that tell you about the information available to the receiver? |
Both are applied in `tools/research/build_c2_contract_v4.py` and the rebuilt `controlled_c2_contracts_v4.json`; no other wording changed. The other 32 derived hints were approved as written.

## 3. All 44 levels
Objective mapping, cognitive demand and the leakage grade are carried from the Phase 4.1 review (re-checked against the live contract: the wording column below is read from the contract, not copied). "Mathematical correctness" is **Correct** for every level [V+J]: statements about parity (a complete group fails when its number of 1s is odd; two flips of a frame keep the count's parity, etc.) were checked against the parity module in Phase 4.1; the two revised levels state no numeric or parity fact, they pose questions.

| Move | Level | Final wording | Source | Objectives | Mathematical correctness | Leakage risk | Cognitive demand | Status |
|---|---|---|---|---|---|---|---|---|
| C2.1-P2-M01 | L1 | Think about what the receiver actually holds when it runs its check. | Derived — owner-approved | O01 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.1-P2-M01 | L2 | Look at the full six-bit sequence, not only the five payload bits. | Authored (verbatim) | O01 | Correct | Moderate | apply / analyse | Unchanged (authored) |
| C2.1-P2-M02 | L1 | Think about what the even-parity rule requires of the whole frame, parity bit included. | Derived — owner-approved | O02 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.1-P2-M02 | L2 | Recount the 1s in the complete received frame, including the parity bit. | Authored (verbatim) | O02 | Correct | Low | apply / analyse | Unchanged (authored) |
| C2.1-P2-M02 | L3 | Start from the valid frame you saw earlier, change only position 3, and decide whether the number of 1s is still even. | Derived — owner-approved | O02 | Correct | Low | follow a procedure | Approved, wording unchanged from Phase 4.1 |
| C2.1-P2-M03 | L1 | Compare with the one-flip case you just worked: what did one change do to the count of 1s? | Derived — owner-approved | O02 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.1-P2-M03 | L2 | Count the 1s after both changes; consider how changing two bits affects parity. | Authored (verbatim) | O02 | Correct | Low | apply / analyse | Unchanged (authored) |
| C2.1-P2-M03 | L3 | Apply the two flips to the valid frame one at a time, counting the 1s after each. | Derived — owner-approved | O02 | Correct | Low | follow a procedure | Approved, wording unchanged from Phase 4.1 |
| C2.1-P2-M04 | L1 | Put the three cases side by side and look at how many flips each has and what its check result was. | Derived — owner-approved | O02 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.1-P2-M04 | L2 | Focus on the number of flips in each case rather than on the resulting number of 1s. | Derived — owner-approved | O02 | Correct | Moderate | apply / analyse | Approved, wording unchanged from Phase 4.1 |
| C2.1-P2-M05 | L1 | Compare the two frames: what is the same about their check results, and what is different about where they changed? | Derived — owner-approved | O03, O04, O05 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.1-P2-M05 | L2 | Think about what information a single pass/fail result carries about the frame as a whole. | Derived — owner-approved | O03, O04, O05 | Correct | Moderate | apply / analyse | Approved, wording unchanged from Phase 4.1 |
| C2.2-P2-M01 | L1 | One overall check covers all six bits at once. What would let you test only some of the data? | Derived — owner-approved | O01, O02 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.2-P2-M01 | L2 | Think about how you could organise the six data bits so that some of them belong together in smaller groups. | Derived — owner-approved | O01, O02 | Correct | Low | apply / analyse | Approved, wording unchanged from Phase 4.1 |
| C2.2-P2-M02 | L1 | Count the 1s in the row first, then decide which bit makes the complete row even. | Derived — owner-approved | O03, O05 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.2-P2-M02 | L2 | A row with an odd number of 1s needs a 1; a row with an even number needs a 0. | Authored (verbatim) | O03, O05 | Correct | Moderate | apply / analyse | Unchanged (authored) |
| C2.2-P2-M03 | L1 | Each column is read from top to bottom: count its 1s first. | Derived — owner-approved | O03, O05 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.2-P2-M03 | L2 | Count the 1s in each column and make the complete column contain an even number. | Authored (verbatim) | O03, O05 | Correct | Low | apply / analyse | Unchanged (authored) |
| C2.2-P2-M04 | L1 | Look at the bottom row and the rightmost column after the parity bits are added: are they already even? | Derived — owner-approved | O04, O05 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.2-P2-M04 | L2 | Think about which cell the bottom row and the rightmost column have in common. | Derived — owner-approved | O04, O05 | Correct | Moderate | apply / analyse | Approved, wording unchanged from Phase 4.1 |
| C2.2-P2-M05 | L1 | A receiver checks every complete row and every complete column, including the checking-bit ones. | Derived — owner-approved | O06 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.2-P2-M05 | L2 | Trace the changed cell's row and column, then check the remaining groups rather than assuming they fail. | Authored (verbatim) | O06 | Correct | Low | apply / analyse | Unchanged (authored) |
| C2.2-P2-M05 | L3 | Go through the seven groups one at a time and ask whether the changed cell is inside each. | Derived — owner-approved | O06 | Correct | Low | follow a procedure | Approved, wording unchanged from Phase 4.1 |
| C2.3-P2-M01 | L1 | Think about which checks the receiver runs, and which of them include any given cell. | Derived — owner-approved | O01 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.3-P2-M01 | L2 | Pick one cell and list every complete group it sits in. | Derived — owner-approved | O01 | Correct | Low | apply / analyse | Approved, wording unchanged from Phase 4.1 |
| C2.3-P2-M02 | L1 | The receiver runs the same even-parity check on each complete row and each complete column. | Derived — owner-approved | O01, O02 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.3-P2-M02 | L2 | Count the 1s in each complete row, then in each complete column, including the checking-bit row and column. | Authored (verbatim) | O01, O02 | Correct | Low | apply / analyse | Unchanged (authored) |
| C2.3-P2-M02 | L3 | A complete group fails when its number of 1s is odd. | Derived — owner-approved | O01, O02 | Correct | Low | follow a procedure | Approved, wording unchanged from Phase 4.1 |
| C2.3-P2-M03 | L1 | Think of a grid position as a pair: which row, and which column? | Derived — owner-approved | O02, O03, O05 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.3-P2-M03 | L2 | Use the row label and column label together to identify one grid position. | Authored (verbatim) | O02, O03, O05 | Correct | Low | apply / analyse | Unchanged (authored) |
| C2.3-P2-M04 | L1 | The receiver now believes this one cell changed in transit. What does 'changed' mean for a single bit? | Derived — owner-approved | O04 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.3-P2-M04 | L2 | Think about how to undo a change to a single bit, then recheck the groups. | Derived — owner-approved | O04 | Correct | Moderate | apply / analyse | Approved, wording unchanged from Phase 4.1 |
| C2.3-P2-M05 | L1 | Think about the situation at the start of C2.3, before the receiver ran any checks. | Derived — owner-approved | O05, O06 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.3-P2-M05 | L2 | Ask what information the receiver actually has, and what extra information the example gave it so that a single cell could be named. | Derived — owner-approved | O05, O06 | Correct | Moderate | apply / analyse | Approved, wording unchanged from Phase 4.1 |
| C2.4-P2-M01 | L1 | Think back to how changing one bit affects the overall parity. What happens when more than one bit changes? | Derived — owner-approved | O01, O03, O06 | Correct | Moderate | recall / orient | Revised in Phase 4.2 — Owner-approved replacement (Phase 4.2). Asks how one bit affects overall parity and what happens with more than one; poses a question, states no verdict about two flips. |
| C2.4-P2-M01 | L2 | Consider what two changes do to the count of 1s in the whole frame. | Derived — owner-approved | O01, O03, O06 | Correct | Low | apply / analyse | Approved, wording unchanged from Phase 4.1 |
| C2.4-P2-M02 | L1 | Decide which groups contain a flipped cell, and how many flipped cells each of those groups contains. | Derived — owner-approved | O01, O02 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.4-P2-M02 | L2 | Check the number of flips within row 1, then inspect each of the two columns separately. | Authored (verbatim) | O01, O02 | Correct | Low | apply / analyse | Unchanged (authored) |
| C2.4-P2-M03 | L1 | Decide which groups contain a flipped cell, and how many flipped cells each of those groups contains. | Derived — owner-approved | O01, O02 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.4-P2-M03 | L2 | For each group, the check depends on whether the number of flipped cells inside it is odd or even. | Derived — owner-approved | O01, O02 | Correct | Moderate | apply / analyse | Approved, wording unchanged from Phase 4.1 |
| C2.4-P2-M04 | L1 | Look at where each flipped cell sits: do the two cells share a row or a column? | Derived — owner-approved | O01, O02 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.4-P2-M04 | L2 | The two changed cells are in different rows and different columns; trace each cell's row and column. | Authored (verbatim) | O01, O02 | Correct | Low | apply / analyse | Unchanged (authored) |
| C2.4-P2-M05 | L1 | Think back over the three cases: in each one, did at least one check fail? | Derived — owner-approved | O02, O03, O04, O05, O06 | Correct | Low | recall / orient | Approved, wording unchanged from Phase 4.1 |
| C2.4-P2-M05 | L2 | Compare the different arrangements that produced the same failed groups. What does that tell you about the information available to the receiver? | Derived — owner-approved | O02, O03, O04, O05, O06 | Correct | Moderate | apply / analyse | Revised in Phase 4.2 — Owner-approved replacement (Phase 4.2). Points at the information gap (non-uniqueness) as a question; answerable because V4 demonstrates the same-failed-groups case at M04 / P3-M03. Does not state the limitation. |

## 4. Verification of the checklist [V]
| Requirement | Evidence |
|---|---|
| Each hint mathematically correct | no level states a false parity fact; the two revised levels are questions (J, plus Phase 4.1 review of the other 42) |
| Each hint addresses its move | objective mapping above; `test_c2_hint_ladder.py` |
| Later hints give more guidance | `kind` strictly orientation → reasoning → structured per move; `test_levels_are_numbered_graded_distinct_and_never_the_withheld_or_fallback_text` |
| No hint states the withheld answer | 121 Phase 4.1 leakage checks re-run (pass) + `test_a_final_hint_is_a_question_or_an_instruction_not_a_conclusion`, `test_the_two_revised_hints_ask_about_the_concept_and_do_not_state_the_withheld_conclusions` |
| No answer-bearing coordinate or bit string | `test_no_hint_level_contains_an_answer_bearing_coordinate_or_bit_string` (all 44) |
| The two revisions present exactly | `test_the_two_approved_hints_are_present_exactly_and_the_old_wording_is_gone` |
| 10 authored hints unchanged | `test_the_ten_authored_hints_are_unchanged_and_verbatim_from_v3` (verbatim substring of the V3 `exact_delivery`) |
| P1 / P3 unaffected | `test_p1_p3_and_the_older_contracts_have_no_hint_ladder`; P3 non-interactive test |
| Level counts, progression by reply count, no new response opportunity | `test_44_levels_over_20_p2_moves_with_the_phase4_shape`, `test_the_ladder_does_not_change_the_response_opportunities_or_the_move_count`; Phase 4.1 `hint_state` tests (one level per learner reply) |

## 5. Residual judgement
Ten levels are graded **Moderate**: the nine from Phase 4.1 (C2.4-P2-M01 L1 was already one of them and stays Moderate) plus C2.4-P2-M05 L2, regraded Low → Moderate for its new wording. None is High. Whether a novice reads any hint as intended, and whether the final hint reveals too much in practice, can only be learned from learners (see the pilot protocol).
