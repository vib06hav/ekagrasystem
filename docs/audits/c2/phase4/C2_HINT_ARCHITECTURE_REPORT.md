# C2 Hint Architecture Report (C2-022)

**Labels:** **[V]** verified by code or test · **[J]** my judgement · **[U]** not testable without a real model.
**Status: implemented as an INACTIVE candidate contract (`EKAGRAAI_CONTROLLED_C2_V4`). V3 remains active. Activation needs owner approval** because the ladder can add learner turns to P2 moves (§6).

## 1. Why authored hints never reached the Tutor [V]
| Possibility | Finding |
|---|---|
| Hints missing from the contract | **No.** Every P2 move's `exact_delivery` contains `Ask: … Hint: … Fallback/Follow through: …`: exactly one hint per move (20 hints). |
| Present but excluded from serialization | **Yes — by construction.** The Tutor and Judge prompts are built from `active_move` *without* `exact_delivery` (it is stripped in `active_move()`, never put in `_card()`); only the question is extracted from it (`guided_question`). The hint lives inside that string, so it was never sent. |
| Excluded intentionally for answer protection | **Partly.** The full script is withheld so the Tutor cannot recite it; this also hid 10 hints that state their answer (Phase 3 review), which is a *good* accident for those ten. |
| Unavailable due to prompt architecture | **Yes.** The Tutor prompt has **no concept of a hint**. After the learner's first reply it is told to "supply the correct explanation even when wrong or unsure"; the only multi-turn path is a clarification question. So even a delivered hint would have had no turn to be used in. |
| Does C1 differ? | C1's prompt (`v051_conversation.py`) tells the Tutor to give "a narrower cue or hint before stating the fact" for P2, and C1's gating is unchanged by this work. C2 had no equivalent. |

Consequence: today a C2 learner who answers wrongly or says "I don't know" gets the full explanation immediately. No hint is ever shown. The authored "hint only if needed" is dead text.

## 2. The progressive hint model (V4)
Each of the 20 P2 moves gets a `hint_ladder` of **2 or 3** levels (not a fixed three: the number follows the move's reasoning steps). Level kinds follow your model: `orientation` (recall the principle) → `reasoning` (what to examine) → `structured` (narrow the procedure, no result). Every level records `source` (`authored` verbatim or `derived`) and a `rationale`.

| Source rule | Count |
|---|---|
| Authored hint delivered **verbatim** (the 10 that Phase 3 found to be genuine nudges) | 10 levels |
| Authored hint **withheld** because it states the answer (C2.1-M04, M05; C2.2-M01, M04; C2.3-M01, M04, M05; C2.4-M01, M03, M05) — recorded in `withheld_authored_hint` with the reason | 10 moves |
| Derived levels, each with a rationale (documented educational purpose; the owner may edit text) | 34 levels (44 levels in total) |
| Moves with 2 levels / 3 levels | 16 / 4 (three levels: C2.1-M02, C2.1-M03, C2.2-M05, C2.3-M02) |

### Full ladder table (generated from the contract file)
| Move | Authored hint (V3) | L1 | L2 | L3 |
|---|---|---|---|---|
| C2.1-P2-M01 | delivered verbatim as L2 | Think about what the receiver actually holds when it runs its check. | ✎ Look at the full six-bit sequence, not only the five payload bits. | — |
| C2.1-P2-M02 | delivered verbatim as L2 | Think about what the even-parity rule requires of the whole frame, parity bit included. | ✎ Recount the 1s in the complete received frame, including the parity bit. | Start from the valid frame you saw earlier, change only position 3, and decide whether the number of 1s is still even. |
| C2.1-P2-M03 | delivered verbatim as L2 | Compare with the one-flip case you just worked: what did one change do to the count of 1s? | ✎ Count the 1s after both changes; consider how changing two bits affects parity. | Apply the two flips to the valid frame one at a time, counting the 1s after each. |
| C2.1-P2-M04 | **withheld** — states the rule the question asks the learner to discover | Put the three cases side by side and look at how many flips each has and what its check result was. | Focus on the number of flips in each case rather than on the resulting number of 1s. | — |
| C2.1-P2-M05 | **withheld** — is the answer to the question | Compare the two frames: what is the same about their check results, and what is different about where they changed? | Think about what information a single pass/fail result carries about the frame as a whole. | — |
| C2.2-P2-M01 | **withheld** — states the answer (the 2D arrangement) | One overall check covers all six bits at once. What would let you test only some of the data? | Think about how you could organise the six data bits so that some of them belong together in smaller groups. | — |
| C2.2-P2-M02 | delivered verbatim as L2 | Count the 1s in the row first, then decide which bit makes the complete row even. | ✎ A row with an odd number of 1s needs a 1; a row with an even number needs a 0. | — |
| C2.2-P2-M03 | delivered verbatim as L2 | Each column is read from top to bottom: count its 1s first. | ✎ Count the 1s in each column and make the complete column contain an even number. | — |
| C2.2-P2-M04 | **withheld** — states the answer's key idea | Look at the bottom row and the rightmost column after the parity bits are added: are they already even? | Think about which cell the bottom row and the rightmost column have in common. | — |
| C2.2-P2-M05 | delivered verbatim as L2 | A receiver checks every complete row and every complete column, including the checking-bit ones. | ✎ Trace the changed cell's row and column, then check the remaining groups rather than assuming they fail. | Go through the seven groups one at a time and ask whether the changed cell is inside each. |
| C2.3-P2-M01 | **withheld** — states the answer (the row and column) | Think about which checks the receiver runs, and which of them include any given cell. | Pick one cell and list every complete group it sits in. | — |
| C2.3-P2-M02 | delivered verbatim as L2 | The receiver runs the same even-parity check on each complete row and each complete column. | ✎ Count the 1s in each complete row, then in each complete column, including the checking-bit row and column. | A complete group fails when its number of 1s is odd. |
| C2.3-P2-M03 | delivered verbatim as L2 | Think of a grid position as a pair: which row, and which column? | ✎ Use the row label and column label together to identify one grid position. | — |
| C2.3-P2-M04 | **withheld** — states the answer (reverse the value) | The receiver now believes this one cell changed in transit. What does 'changed' mean for a single bit? | Think about how to undo a change to a single bit, then recheck the groups. | — |
| C2.3-P2-M05 | **withheld** — states the distinction the question tests | In the worked example, what was stated about how many cells flipped before the checks were run? | Compare what the checks themselves tell the receiver with what the example told you in advance. | — |
| C2.4-P2-M01 | **withheld** — gives the reasoning that leads straight to the answer | Recall the C2.1 rule: how many flips made the single overall check fail? | Consider what two changes do to the count of 1s in the whole frame. | — |
| C2.4-P2-M02 | delivered verbatim as L2 | Decide which groups contain a flipped cell, and how many flipped cells each of those groups contains. | ✎ Check the number of flips within row 1, then inspect each of the two columns separately. | — |
| C2.4-P2-M03 | **withheld** — states the per-group counts, i.e. the answer | Decide which groups contain a flipped cell, and how many flipped cells each of those groups contains. | For each group, the check depends on whether the number of flipped cells inside it is odd or even. | — |
| C2.4-P2-M04 | delivered verbatim as L2 | Look at where each flipped cell sits: do the two cells share a row or a column? | ✎ The two changed cells are in different rows and different columns; trace each cell's row and column. | — |
| C2.4-P2-M05 | **withheld** — states the distinction that is the answer | Think back over the three cases: in each one, did at least one check fail? | Now, for each case, ask whether the pattern of failed checks alone would let you name the two changed cells. | — |

✎ = authored hint, verbatim; all other levels are derived (rationale per level in the contract).

**Invention disclosure.** 34 of the 44 levels are new text. They were written to the rule "ask or point; never state the result", each with a rationale in the contract (`hint_ladder.levels[].rationale`), and checked by the tests below. They are proposals: the authored source has only one hint per move, so a ladder cannot be built from authored material alone.

## 3. Delivery logic [V]
Implemented in `controlled_unified_prompts.hint_state()` and used only when the contract's `prompt_policy.hint_ladder` is true, for P2 moves, in MOVE mode.

- **State is derived solely from the number of learner replies in this move.** It never depends on what the learner asks. Replies: 0 → `ask` (no hint); 1…n → `hint_if_needed` with level *k* = reply count; > n → `explain` (hints exhausted).
- **One level per turn.** The Tutor receives only the current level's text. Later levels and the withheld authored hint are not in the prompt (tested for all 20 moves, every level).
- **Tutor rule** (added to the system prompt only under the V4 policy): if the reply is correct, confirm and explain; if wrong/unsure/asking for help, give only the permitted hint (rephrasing allowed, no added facts), invite another try, `ready_for_judge=false`; once exhausted, explain.
- **Repeated or pleading requests cannot bypass the ladder** — each learner message advances exactly one level (tested with 1…4+ replies).
- **History is preserved** — the move's whole dialogue is already sent to the Tutor; the hint state adds counters, not state.
- **No engine change.** The hint turn reuses the existing "reply, then Tutor says not ready" path that clarification questions already use; the protected engine, `web.py`, `session.html` and `config.py` are untouched. A real-engine test (scripted Tutor) shows ask → hint 1 → hint 2 → hint 3 → explanation → move approved, with the same question open throughout.
- **Telemetry.** Nothing new is recorded; the level is a deterministic function of the stored dialogue and can be recomputed from it. (Adding an explicit `pilot_hint_level` trace field needs a change to `ai.py` trace writing; not done, see §7.)

## 4. Answer protection [V]
1. **Level text** is checked against the move's withheld answer paths (leaf values), against coordinates and bit strings the question does not itself state, and against 5-word overlap with the authored fallback explanation (so no level can be a disguised explanation). 123 tests.
2. **Conclusion-phrase checks** for the ten answer-giving moves (e.g. C2.3-M04 may not say "reverse"; C2.2-M04 may not say "corner belongs"; C2.4-M05 may not say "ambiguous").
3. **Isolation is intact**: the question-stage facts of every move except C2.4-M05 are identical to V3 (tested); C2.4-M05 is stricter (see the C2.4 section of the implementation report).
4. **Hint turns still carry the full facts** (they are after the first reply). This is deliberate: the Tutor needs the ground truth to decide whether a reply is correct; withholding it would make it mark right answers wrong. The protection on a hint turn is therefore the single-level text plus the instruction, **not** an absence of facts. **[U]** Whether a real Tutor obeys is unverified.

## 5. Tutor / Judge separation [V]
- The Judge prompt is unchanged: full facts, authored `completion_evidence`, question, learner-visible dialogue. No ladder text reaches it (tested for 20 moves). The Judge still reviews only after the Tutor sets `ready_for_judge`, which a hint turn does not.
- A learner's hint-turn replies are ordinary learner messages in the move's dialogue, visible to the Judge as such; it does not require a hint ("Do not demand … a hint if it was not needed" is unchanged).

## 6. Research impact (documented; requires approval)
| Aspect | V3 (active) | V4 (candidate) |
|---|---|---|
| Hints shown | never | to learners whose reply is wrong/unsure, one per turn |
| Learner turns in a P2 move | exactly 1 reply, then explanation | 1 to (levels+1) replies, i.e. up to **3 or 4** |
| Learners who answer correctly first time | 1 reply | 1 reply (unchanged) |
| Time on task / interaction counts | baseline | higher for struggling learners — **a P2-only change** |
| P1, P3 | none | none (no hint policy, tested) |
| Comparability with V3 | — | P2 turn counts, dialogue length and what P2 learners see are **not comparable** with V3 P2; P1/P3 unaffected |
Because it is a P2-only change in intervention intensity, it also changes the **P2 vs P1/P3 contrast** the study measures. That is why it is not active.

## 7. Limitations
1. Unverified with a real model: whether it produces hints faithful to the level, avoids leaking on hint turns, or detects "unsure" reliably.
2. The learner-reply classification (correct / unsure) is the Tutor's, not deterministic; a deterministic C2 reply check does not exist (C2-005).
3. No explicit hint-level telemetry field; levels are recomputable from the dialogue.
4. Derived hint text is mine; the authored source has one hint per move. It needs the owner's or a domain reviewer's edit before use.
5. A clarification question as the first message counts as a reply and uses up level 1.

## 8. Hint-level test results (`tests/test_c2_hint_ladder.py`: 123 passed)
Contract identity and builder (V4 file equals the builder output; V3 and V2 byte-identical; V4 differs from V3 only by the allow-list) · 20 ladders of 2–3 levels · authored levels verbatim, ten answer-giving hints withheld · no 5-word reuse of the fallback · no level reveals an answer value, coordinate or bit string (20 moves) · no level states its conclusion (10 moves) · ladder state depends only on reply count · the Tutor gets exactly the current level (20 moves × levels) · hint rules absent under V2/V3 · P1/P3 have no hint policy (40 moves) · a doubt turn has none · Judge keeps full ground truth and no ladder · real-engine multi-turn run.
