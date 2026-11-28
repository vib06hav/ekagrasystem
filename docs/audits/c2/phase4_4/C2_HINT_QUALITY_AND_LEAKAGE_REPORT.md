# C2 Hint Quality and Answer-Leakage Audit (Phase 4.4) — STATIC AUDIT COMPLETE; EMPIRICAL AUDIT PENDING

**What this is.** A measurable, reproducible audit of the 44 V4 hint levels (20 P2 moves; 10 authored verbatim, 34 derived) plus a blind-review kit. **What it is not:** it does not rate leakage, helpfulness or comprehensibility. Those need (a) real-model Tutor behaviour at the hint turns (the Tutor *delivers* the hint; the contract only permits it), (b) **human blind review by two independent reviewers — outstanding**, and (c) real learners. **Model self-evaluation is not used and would not establish hint quality.** Labels: **[S]** static script · **[T]** automated test · **[H]** human review (pending) · **[R]** real-model run (pending) · **[J]** my judgement.

## 1. How a hint is delivered (verified)
Progression depends only on the number of learner replies on the move (one level per reply; Phase 4/4.1 tests). The Tutor prompt carries `hint_policy` with `permitted_hint` = the current level's text only, so the Tutor can never see later levels and cannot reveal them; the 10 authored hints that state their own answer are **withheld** (stored with the reason) and are not in any prompt. P1 and P3 have no ladder. The two owner-approved rewordings (C2.4-P2-M01 L1, C2.4-P2-M05 L2) are present exactly. [T]

## 2. Static measurements per move [S] (`evidence/hint_static_audit.md`, `.json`)
| Move | Levels | Kinds | Authored/derived | Withheld authored hint | Max answer-vocab overlap | Digits/coords | Last-level question? |
|---|---|---|---|---|---|---|---|
| C2.1-P2-M01 | 2 | orie→reas | DA | no | 0.12 | no | no |
| C2.1-P2-M02 | 3 | orie→reas→stru | DAD | no | 0.00 | yes | no |
| C2.1-P2-M03 | 3 | orie→reas→stru | DAD | no | 0.29 | yes | no |
| C2.1-P2-M04 | 2 | orie→reas | DD | yes | 0.33 | yes | no |
| C2.1-P2-M05 | 2 | orie→reas | DD | yes | 0.22 | no | no |
| C2.2-P2-M01 | 2 | orie→reas | DD | yes | 0.10 | no | no |
| C2.2-P2-M02 | 2 | orie→reas | DA | no | 0.00 | yes | no |
| C2.2-P2-M03 | 2 | orie→reas | DA | no | 0.17 | yes | no |
| C2.2-P2-M04 | 2 | orie→reas | DD | yes | 0.17 | no | no |
| C2.2-P2-M05 | 3 | orie→reas→stru | DAD | no | 0.60 | no | no |
| C2.3-P2-M01 | 2 | orie→reas | DD | yes | 0.14 | no | no |
| C2.3-P2-M02 | 3 | orie→reas→stru | DAD | no | 0.00 | yes | no |
| C2.3-P2-M03 | 2 | orie→reas | DA | no | 0.25 | no | no |
| C2.3-P2-M04 | 2 | orie→reas | DD | yes | 0.29 | no | no |
| C2.3-P2-M05 | 2 | orie→reas | DD | yes | 0.25 | yes | no |
| C2.4-P2-M01 | 2 | orie→reas | DD | yes | 0.10 | yes | no |
| C2.4-P2-M02 | 2 | orie→reas | DA | no | 0.22 | yes | no |
| C2.4-P2-M03 | 2 | orie→reas | DD | yes | 0.22 | no | no |
| C2.4-P2-M04 | 2 | orie→reas | DA | no | 0.22 | no | no |
| C2.4-P2-M05 | 2 | orie→reas | DD | yes | 0.12 | no | yes |
"Answer-vocabulary overlap" = share of a level's content words that occur in the move's authored *Fallback* explanation but not in the question (a crude proxy for "uses the answer's vocabulary"). Mean over all levels **0.12**, maximum **0.60** (C2.2-P2-M05 L1, which restates the fact that the receiver checks every complete row and column — a premise the fallback repeats, not the answer to the question). Next highest: C2.1-P2-M04 L2 (0.33), C2.1-P2-M03 L3 (0.29), C2.3-P2-M04 L2 (0.29). 15 levels contain a digit or coordinate; none contains an answer-bearing coordinate or bit string (tested), and the digits that occur are given in the move's own question (for example "position 3"). 10 levels are phrased as questions. Every ladder moves orientation → reasoning (→ structured); no level equals its withheld hint or the fallback text (tested).

## 3. Findings from the static audit [S][T][J]
1. **No automated leakage signal** at any level (no answer value/coordinate, no fallback reuse, no conclusion phrase) — this is a necessary, not a sufficient, condition.
2. **Moderate-risk levels (judgement from Phase 4.1/4.2):** ten levels point at the key idea while leaving the conclusion to the learner — C2.1-P2-M01 L2 (authored, "six-bit"), C2.2-P2-M02 L2 (authored, states the rule), C2.1-P2-M04 L2, C2.1-P2-M05 L2, C2.2-P2-M04 L2, C2.3-P2-M04 L2, C2.3-P2-M05 L2, C2.4-P2-M03 L2, C2.4-P2-M01 L1 and C2.4-P2-M05 L2 (the two revised ones). All but the revised/authored first levels are final levels, reached only after one or two failed replies. Whether a novice **reads** any of them as the answer is unknown [H][R].
3. **Dependence on earlier demonstration:** C2.4-P2-M05 L2 ("compare the arrangements that produced the same failed groups") is answerable only because V4 demonstrates the same-failed-groups case at M04; C2.3-P2-M05 L2 refers to "the example". If these hints were reused after different teaching they would break.
4. **Repetition:** C2.4-P2-M02 L1 and C2.4-P2-M03 L1 are identical by design (same analysis frame) — a learner who saw both may find the second redundant; unverified.
5. **Ladder shape:** 16 moves have 2 levels, 4 have 3; a learner who keeps failing after the last level gets the Tutor's explanation (no further hint) — behaviour under real Tutor turns is untested [R].

## 4. Blind-review kit (human review — OUTSTANDING)
`evidence/hint_blind_review_sheet.csv`: the 44 levels in a fixed-seed random order with the move's question, **no** author or model ratings, and columns for each of two reviewers (reveals answer 0–3; names an answer-bearing detail; introduces a new concept prematurely; helps progress 0–3; comments). `hint_blind_review_key.json` maps ids back to moves for the analyst only. Recommended: two reviewers who have not seen the contract rationale; report Cohen's κ (or the agreement measure the owner prefers) and adjudicate disagreements; any level rated ≥ 2 on "reveals answer" by either reviewer is re-examined.

## 5. Questions the real-model run will answer [R]
Does the Tutor deliver the permitted level and **only** it? Does it add content beyond the hint (e.g. state the answer while "hinting")? After each level does the synthetic learner (profiles B, C, D, E) make progress, and does D's misconception survive the hints? Does the Tutor's own hint-turn text leak answer tokens (the automatic flag + human check)? Is the final-level behaviour (explanation) appropriate? Is progress across levels visible in the Judge's decisions?

## 6. Status
Static audit: **done**. Hint quality and answer-leakage: **not established** — pending human blind review and the real-model dry run.
