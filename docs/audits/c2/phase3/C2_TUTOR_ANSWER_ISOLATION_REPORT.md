# C2 Tutor Answer Isolation Report

*Approved requirement: at the question stage the Tutor must not receive answer-bearing information that would let it reveal the expected answer; the Judge keeps its ground truth.*

**Labels:** **[V]** verified by a test or direct measurement · **[J]** my judgement · **[U]** not testable without a real model.

## 1. The scope: your "10" versus what I found — please read this first

Your instruction said **10** affected P2 moves. My Phase 3 report said 13 (by a short list of fact keys). A move-by-move analysis with one explicit rule gives **18 of 20**. I implemented the rule for all 18, and I want to be clear that this is more than the number you wrote.

**The rule (applied to every P2 move):** a fact is *answer-bearing* when it is the correct response to the learner's question, or lets the Tutor state that response, **and the question text does not already state it**. A premise the question itself supplies is not answer-bearing and is kept.

**Why 18, not 10.**
- Applying isolation to only some P2 moves would give the Tutor different protection on different moves of the same pedagogy, which is a research-design inconsistency in its own right **[J]**.
- The acceptance criterion is that *affected* contexts be free of answer-bearing information; any P2 move that carries it is affected by definition.
- I cannot identify which ten you meant. One plausible reading is my 13 minus the three whose exposed fact is a premise (C2.1-M04, C2.1-M05, C2.2-M05), but under the full rule C2.1-M04 and C2.2-M05 *do* carry other answer-bearing facts (the odd/even rule; the failed-group results).

**It is one table.** `c2_answer_isolation.WITHHELD` lists, per move, exactly what is withheld. Restricting the work to any subset is a deletion from that table (and its tests). **If you intended exactly ten, tell me which and I will restrict it.** The two moves left out deliberately are **C2.1-P2-M05** (its question states its own premise, "both frames fail") and **C2.3-P2-M01** (a general question; its facts contain no concrete answer).

## 2. What the Tutor receives

Isolation applies **only** on the first guided turn of an affected P2 move (`first_guided_question_turn = true`, response mode MOVE), and only for V3 sessions.

| Tutor receives (question turn) | Tutor does **not** receive (question turn) |
|---|---|
| The complete authored question (restored; see below) | The facts on the answer paths (table below) |
| Premise facts the question states or the visual shows | The authored `completion_evidence` (replaced by a neutral requirement) |
| The learning objectives, except any whose wording *is* the answer (literal overlap) | The authored `source_instructional_action` (replaced by "ask the question once; do not state the answer or the result") |
| The mathematical rules that are part of the prompt (unchanged) | Any answer-bearing visual metadata (the visual model carries none at this stage) |
| A notice that the facts are withheld on this turn | |
After the learner replies, the Tutor receives the **full** facts, requirement, and action again (it needs them to explain) **[V]**.

## 3. All 20 P2 moves (V3) [V]

"Facts chars" = serialized size of the Tutor's facts, full → question turn. `rc` = `receiver_corruption`.

| Move | Withheld from the facts | Objective withheld | Facts chars |
|---|---|---|---|
| C2.1-P2-M01 | initial_valid_complete_transmitted_frame, initial_ones_count, position_roles | none | 349 → 2 |
| C2.1-P2-M02 | cases | none | 303 → 2 |
| C2.1-P2-M03 | cases | none | 167 → 2 |
| C2.1-P2-M04 | rule | none | 786 → 599 |
| C2.1-P2-M05 | *(not isolated)* | none | 646 → 646 |
| C2.2-P2-M01 | data_grid, position_roles | none | 619 → 2 |
| C2.2-P2-M02 | row_parity_bits | none | 60 → 29 |
| C2.2-P2-M03 | column_parity_bits | none | 68 → 29 |
| C2.2-P2-M04 | complete_transmitted_grid, complete_rows, complete_columns, corner_parity_bit | none | 500 → 2 |
| C2.2-P2-M05 | rc.row_results, rc.column_results, rc.failed_groups | none | 980 → 803 |
| C2.3-P2-M01 | *(not isolated)* | none | 173 → 173 |
| C2.3-P2-M02 | rc.changed_position, rc.change, rc.failed_groups, rc.all_other_groups, initial_grid | none | 217 → 68 |
| C2.3-P2-M03 | rc.changed_position, rc.change, localized_position | none | 336 → 258 |
| C2.3-P2-M04 | correction, corrected_grid | none | 222 → 131 |
| C2.3-P2-M05 | condition | none | 270 → 139 |
| C2.4-P2-M01 | single_parity_comparison | **C2.4.O03** | 122 → 42 |
| C2.4-P2-M02 | cases.*.failed_rows, .failed_columns, .passing_affected_row, .other_groups | none | 185 → 80 |
| C2.4-P2-M03 | cases.*.failed_rows, .failed_columns, .passing_affected_column, .other_groups | none | 191 → 83 |
| C2.4-P2-M04 | cases.*.failed_rows, .failed_columns, .other_groups | none | 183 → 98 |
| C2.4-P2-M05 | guarantee, limitation | none | 743 → 521 |
**What is kept, and why (premises):** the received grid in C2.3-M02/M03 (the question states it or the visual shows it); the failed groups in C2.3-M03 (the question states them); the changed cell in C2.2-M05 (the question states it); the case results in C2.1-M04 (the data the learner is asked to compare); the three arrangements' positions in C2.4 (the question names them). Withholding premises would not stop a leak and would only cripple the Tutor.

## 4. Before / after — real serialized payloads [V]

**C2.3-P2-M03** ("Which cell lies at the intersection of failed row 2 and failed column 3?")
- Facts, **before** (V2): `{"condition": …, "localized_position": "R1C2", "receiver_corruption": {"all_other_groups": "PASS", "change": "0_to_1", "changed_position": "R1C2", "failed_groups": ["R1","C2"], "received_grid": ["1110","0101","1111"]}}`
- Facts, **after** (V3): `{"condition": …, "receiver_corruption": {"all_other_groups": "PASS", "failed_groups": ["R2","C3"], "received_grid": ["1010","0111","1111"]}}` — the cell and the change are gone; the premise (failed groups) stays.
- Requirement, before: "…correct Tutor explanation of **the R1C2 intersection**, conditional assumption and checking-cell scope…" → after: "One genuine learner response opportunity; a correct explanation follows the learner's reply; a hint only if needed."
- Action, before: "Guide the learner to identify the failed row/column intersection…" → after: "Ask the authored question once and wait for the learner's reply. Do not state the answer or the result the question asks for."

**C2.1-P2-M02** — facts before: the two cases with `received_frame` "100101", `ones_count` 3, `result` "FAIL" (including the *later* move's alternative, 001101); after: `{}`. Requirement before named "100101, three 1s and the FAIL result"; after: the neutral text. The question now also carries "Why?".

**C2.4-P2-M01** — facts before included `single_parity_comparison: "Single parity misses every two-bit flip pattern."`; after: only `initial_grid`. Objective **C2.4.O03** (identical wording to that sentence) is replaced by "(objective wording withheld on this turn: it states the answer to the question)".

## 5. The Judge keeps its ground truth [V]
For all 20 P2 moves the Judge prompt still carries the **full** verified facts (`verified_facts_FOR_REVIEW_NOT_PROOF`, equal to the unisolated facts), the **authored** `completion_evidence`, the question being judged, and the learner's response; its rules ("no mastery or assessment gate") are unchanged. The assessment path is untouched: the C2 bank is byte-identical, the pass rule (≥ 2 MCQ and subjective ≥ 1) passes its 12-case boundary table, and the subjective rubric's `legitimate_alternative_explanations` (equivalent wording stays acceptable) are intact. Stored data are never deleted; only the Tutor's question-turn view is filtered.

## 6. Leakage tests (`test_c2_answer_isolation.py`: 237 passed) [V]
Deterministic; no model. Comparisons use **fact paths and leaf values**, never raw text mentions (a coordinate such as R2C3 legitimately appears as one name in a list of data cells; an early test of mine that scanned raw text produced exactly that false positive and was corrected).
- The table is exactly 18 moves; every withheld path exists in the full facts (a typo cannot silently protect nothing).
- The Tutor's facts equal the full facts minus the withheld paths, including **nested** paths and list elements (`two_bit_cases.*…`).
- The requirement and action are the neutral text, contain no cell or bit string, and differ from the authored text.
- **No answer value reaches the context by any path:** every leaf on an answer path is absent from the Tutor's whole context (facts, card, notice, descriptor) unless the question states it or a kept fact legitimately contains it. **This test caught a real leak:** objective C2.4.O03 repeated an answer word for word, now handled.
- C2.3: the cell, the correction, and the superseded R1C2 are absent from M02–M04.
- Visual models and rendered markup at the question stage carry no notes and no `changed`/`located`/`corrected` flag.
- Stage boundary: after the learner's reply the Tutor gets the full facts and card (all 20 moves, both versions); a doubt turn is not isolated; the two non-isolated moves and all P1/P3 moves are untouched.
- **V2 sessions are not isolated at all** (all 20 moves).
- **Real engine:** a full V3 P2 study with a recording LLM: for every P2 move the first prompt is isolated and every later Tutor prompt carries full facts; every Judge prompt carries full facts.

## 7. Question restoration (related) [V]
`guided_question` stopped at the first `?`, so four questions reached the Tutor truncated. V3 delivers the **whole authored `Ask:` segment**, verified against an independent parser:
| Move | Now delivered (previously lost part in bold) |
|---|---|
| C2.1-P2-M02 | "If position 3 changes from 1 to 0, will the complete received frame pass or fail the even-parity check? **Why?**" |
| C2.2-P2-M02 | "For row 101, how many 1s are present, and which parity bit makes the complete row even? **Repeat for row 010.**" |
| C2.3-P2-M02 | "In the received grid 1010 / 0111 / 1111, which complete row fails first? **Which complete column fails?**" |
| C2.4-P2-M02 | "If R1C1 and R1C2 both flip, does row 1 fail? **Which columns are affected?**" |
The other 16 questions are identical to before; V2 sessions keep the old behaviour; C3 and C4 are untouched (compared against the original pattern). The full question survives to the stored message and the page's markdown renderer (a real engine run with an echoing Tutor).

## 8. Residual limitations — what isolation does **not** do
1. **Objective wording is retained, as you specified** ("learning objective" is on the Tutor's list). Only an objective that repeats a withheld fact *word for word* is replaced (one: C2.4.O03). For several moves the objective still states the **concept** the question asks for, for example C2.2.O02 ("arrange data bits in rows and columns") for C2.2-P2-M01, C2.1.O02's odd/even wording for C2.1-P2-M04, and C2.4.O02/O04/O05 for C2.4-P2-M05 **[J]**. The Tutor cannot state a *concrete value*, but could still state a *concept*. Withholding all objective wording on the question turn is a one-line change if you want it.
2. **The only authored hints are not given to the Tutor** (they live in the delivery script, which the Tutor never receives). The Tutor writes its own hints from the objective and the question, so "permitted hints" are conceptual by construction. Half of the authored hints state their own answer (C2-022), so I did not pass them.
3. **A clarifying question as the learner's first message** counts as a reply and restores full facts, as today. The engine cannot tell a clarification from an attempt.
4. **A model could still compute some answers from premises** (for example, find a failed row from a stated grid). That is what the learner is meant to do; isolation removes the *stated* answer, not the *derivable* one.
5. **Real-model behaviour is unverified [U].** Everything above concerns what the code sends. Whether a real Tutor asks good questions with less context, or whether it phrases hints well, was not tested and no provider was called.
6. The added `question_stage_notice` is a new prompt element on the question turn of 18 moves (research-relevant; see the implementation report).

---
## Addendum (final sign-off audit) — supersedes §1 and §8.1 where they differ
The owner approved the 18-move scope, the two documented exceptions, and withholding objective wording that reveals the answer. A final serialized-payload audit then found objective-wording leaks that the literal-overlap rule had missed (C2.4-P2-M05 ×3, C2.1-P2-M02/M03/M04, C2.3-P2-M05, C2.1-P2-M05) and one unnecessary coordinate (C2.3-P2-M05). They are fixed by an explicit `OBJECTIVE_WITHHELD` table, `localized_position` withheld for C2.3-P2-M05, and wording-only protection for exception C2.1-P2-M05 (its facts stay; its authored requirement and answer-stating objectives are withheld). Details, per-move results and residual limits: `C2_FINAL_TUTOR_PAYLOAD_AUDIT.md`.
