# C2 Phase 3 — Pedagogical Review

*Analysis of the active C2 implementation (contract `EKAGRAAI_CONTROLLED_C2_V2`, 60 moves) after Phases 1 and 2. No contract, prompt, assessment or telemetry change was made. Findings that need one are listed in §9 for approval.*

**Labels:** **[V]** verified by computation or on the real code · **[J]** my pedagogical judgement against the stated framework · **[I]** inference · **[U]** not testable without a real model or learners.

**Honest limit up front.** Nothing here measures learning. There are no learner data for C2 and no real model was called. Cognitive load is estimated from text properties; "effective for learners" is never claimed.

---

## 1. What each pedagogy asks of the learner [V]

| Policy | Moves | What the learner does | What the system requires |
|---|---|---|---|
| P1 `model` | 20 | Reads a worked example, presses *Next* | Judge reviews delivery |
| P2 `guided` | 20 | Answers **one** question per move (any answer, even none) | Judge reviews the reply-contingent explanation; correctness never gates |
| P3 `compare` | 20 | Reads a matched contrast, presses *Next* | Judge reviews delivery |

Consequences:
- Only P2 collects any learner production before the assessment. P1 and P3 learners are never asked to do anything (audit C2-018). **SOLO movement is therefore demonstrated only by the assessment**, and for P1/P3 the instruction's effect rests entirely on the Tutor's explanation [U].
- Making P3 ask the learner to explain or predict would turn it into a P2-like condition and **confound the study's three treatments** (§6). I did not do it.
- Progression is never gated on understanding (`no_mastery_gate`; verified again with scripted replies: wrong, off-topic, right and "?" all advance through all four sections).

## 2. Progression across the section [J]

The authored dependency chain is sound: *limits of one check → construction → conditional localization/correction → two-error detection*. Concepts arrive in a defensible order and no move depends on a later one, with two exceptions found in §5 (an inference asked before it is shown, and a limitation asked before it is demonstrated).

| Subsection | P1 demonstrates | P2 asks | P3 contrasts |
|---|---|---|---|
| C2.1 | frame → one flip fails → two flips pass → odd/even rule → same FAIL, different positions | predict pass/fail; compare cases; "does a failed result reveal the position?" | one vs two flips; fail vs pass as receiver observations |
| C2.2 | arrange → row bits → column bits → corner → verify seven groups | compute row/column bits; what must the corner achieve; which groups fail | one check vs several; correct vs incorrect bits; corner 1 vs 0; valid vs corrupted |
| C2.3 | valid grid → corrupted → failed groups → intersection → correct | which groups fail; which cell; what to do; does the pattern *prove* one error? | intact vs received; pass/fail groups; one check vs paired clues; corrupted vs corrected |
| C2.4 | same row → same column → different → guarantee vs non-guarantee | predict each arrangement; compare all three | same row vs column; aligned vs unaligned; detection vs correction |

## 3. Cognitive-load analysis

### 3.1 Method [V]
For every move I computed, from the authored delivery script: words, sentences, `required_content_refs`, distinct bit strings and cell/group labels, distinct technical terms, and claim verbs (fail/pass/detect/locate/correct). A composite is the mean z-score of the six. (`move_metrics` was produced by a script; the ranking below is reproducible.) P2 scripts include the hint and fallback, which are delivered only if needed, so P2 word counts **overstate** what a learner reads first.

### 3.2 Results [V]
| Pedagogy | Mean words | Mean composite load |
|---|---|---|
| P1 | 32.2 | −0.22 |
| P2 | 84.5 | +0.42 |
| P3 | 35.8 | −0.20 |

| Move number | M01 | M02 | M03 | M04 | **M05** |
|---|---|---|---|---|---|
| Mean composite load | −0.15 | −0.15 | −0.30 | +0.03 | **+0.58** |

**Finding:** load is not random. The fifth (consolidation) move is the heaviest in every subsection, because it must restate detection/localization/correction, both limitations, or the guarantee and its limit in one go. The audit's seven moves are the sharp end of a pattern.

### 3.3 The audit's seven "dense" moves, checked individually [V + J]
| Move | Rank of 60 | Words | Ideas at once [J] | Verdict |
|---|---|---|---|---|
| C2.4-P2-M05 | 1 | 117 | guarantee **and** non-guarantee, exhaustive cases, detection vs correction, contrast with C2.3, C3 deferral; a two-part question | **Confirmed, worst** |
| C2.1-P2-M05 | 2 | 98 | same-FAIL, three tasks (detect/locate/correct), two limitations | Confirmed |
| C2.4-P1-M05 | 3 | 77 | the same six ideas as a single paragraph | Confirmed |
| C2.2-P2-M04 | 4 | 97 | corner's dual role, assembly, seven checks, four cell roles | Confirmed |
| C2.1-P1-M05 | 5 | 43 | same-FAIL, three tasks, two limitations | Confirmed |
| C2.2-P1-M04 | 8 | 46 | corner derivation, assembly, seven checks, cell roles | Confirmed |
| **C2.4-P3-M04** | **21** | 31 | one logical argument (exhaustive pair cases → every pair fails a group) | **Not dense by text**; its difficulty is the *argument*, not the volume |

Heavy moves the audit did **not** list: C2.2-P2-M05 (rank 6; asks the learner to predict all seven checks), C2.2-P3-M02 (7), C2.3-P2-M03 (9), C2.3-P2-M05 (10), C2.1-P2-M04 (11).

### 3.4 What Phase 3 changed (code-only, no contract change)
| Move(s) | Original problem | Change | Rationale | Expected benefit | Trade-off |
|---|---|---|---|---|---|
| C2.2-P1-M04, C2.2-P2-M04 (after the reply) | One sentence asserted the corner's value and its two roles | **Three numbered steps**: the corner must be 1 *because* the rightmost column's row-parity bits (0, 1) hold one 1; likewise the bottom row's column-parity bits (1, 1, 1) hold three; both give 1; then the two groups' counts. Computed from the arithmetic | The learner is shown *why*, one relationship per line, beside the grid (Phase 2) instead of decoding a compound sentence | Supports a relational reading (two derivations agree) rather than a stated fact | **About 40 words more** (78 vs ≈38). It adds reasoning, not brevity. Unvalidated with learners [U] |
| C2.1-P1/P2/P3-M05 | Detection/localization/correction and both limitations in one paragraph | **Three numbered steps** ("same result, different positions" → definitions → two limitations); positions taken from the contract | Separates the three ideas without adding any | One idea per line | ≈ +17 words |
| C2.2-P3-M02/M03/M04 | The contrast variable (the checking bit) is the whole point but not marked | A **≠ marker** on the one checking bit that differs between the two cases, with a legend and screen-reader text | Alignable differences are the core of contrasting cases | The learner's eye goes to the varied element | Slight extra marking |

Prompt-stage safety is preserved: the steps appear **only after the learner's reply** in P2 (checked in the live DOM).

### 3.5 What I did *not* change, and why
- **C2.4-P1/P2-M05 and C2.4-P3-M04.** The Phase 2 table already structures arrangement / failed groups / detected / explanations. Their remaining density is in the authored *text* (and, for P2, a two-part question), which needs a contract change.
- **Rebalancing text across moves** (for example, stating "these three arrangements cover every pair" at the end of M04 so M05 can focus on guarantee vs limit). This keeps the 60-move structure but moves content between moves, so it is a contract change.
Proposed rewrites are in §9 (item B).

## 4. P3 contrast and reasoning

### 4.1 Evaluation of the 11 contrasts [J]
Criteria: both cases meaningfully compared · learner must explain a difference · aligned with the objective · memorisation risk.

| Move | Contrast | Meaningful | Learner explains | Objective | Memorisable? | Verdict / action |
|---|---|---|---|---|---|---|
| C2.1-P3-M02 | one flip vs two | yes (FAIL vs PASS) | no (`compare`) | O02 | high: the rule is stated | adequate |
| C2.2-P3-M01 | one check vs separate groups | structural only; no data differ | no | O01 | n/a | **weak**: no differing outcome |
| C2.2-P3-M02 | correct vs incorrect row bits | **strong** | no | O03/O05 | medium | Phase 3: **≠ marker** |
| C2.2-P3-M03 | correct vs incorrect column bit | **strong** | no | O03/O05 | medium | Phase 3: **≠ marker** |
| C2.2-P3-M04 | corner 1 vs 0 | **strong** (both groups flip to fail) | no | O04/O05 | low | Phase 3: **≠ marker** |
| C2.3-P3-M01 | intact vs received | spot-the-difference; **names the cell** | no | O01 | high | adequate; tied to C2-004 |
| C2.3-P3-M03 | one overall check vs paired clues | **strong** | no | O06 | low | adequate |
| C2.3-P3-M04 | corrupted vs corrected | procedural | no | O04 | high | adequate |
| C2.4-P3-M01 | single vs 2D checking | structural; no error shown | no | O01/O03 | n/a | **weak** |
| C2.4-P3-M02 | same row vs same column | **strong**, symmetric | no | O02 | medium | adequate |
| C2.4-P3-M03 | all three arrangements | **strong** | no | O02 | medium | adequate |

### 4.2 Findings
1. In all 20 P3 moves the learner produces nothing, so **"must explain or identify a difference" is false by design**; the learner can only succeed at the assessment, and only by memory or understanding the Tutor's contrast [U].
2. Two contrasts (C2.2-P3-M01, C2.4-P3-M01) contrast *structures* without showing any outcome. They set up the idea but do not let the learner see what differs.
3. P3 "recognise relationships" depends on the Tutor stating what stays the same and what differs. The Tutor rules do say so ("explain what stays fixed, what differs and why") **[V]**, but whether a model does it well is **[U]**.
4. Interactive variants (predict-before-reveal, explain-the-difference) are valuable but belong to a deliberate study-design decision, not to a quiet change (§6). Within the existing framework the available levers are (a) make the varied element visible (done for three moves), (b) author explicit "same / differs" statements in the P3 scripts (a contract change, proposed), (c) add an outcome to the two structure-only contrasts (visual + text, proposed).

## 5. P1 and P2 scaffolding

### 5.1 P1 [J]
Demonstrations are clear and correctly ordered. Issues: C2.3 shows the changed cell before localization is taught (C2-004); C2.1-M04 states the odd-parity case without an example; M02/M03 of C2.1 and the three C2.4 demonstrations are intentionally parallel, not accidental repetition.

### 5.2 P2 hints and answer protection [V + J]
Each P2 move has exactly **one** hint and one fallback; there is **no hint ladder** (no graded sequence from a gentle nudge to a stronger one). Heuristic rubric: does the hint already state the answer, or the key idea of it, to its own question? **10 of 20 hints do.**

| Hint gives the answer (10) | Hint is a genuine nudge (10) |
|---|---|
| C2.1-M04 "Group the number of flips into odd and even counts…" (the rule itself) | C2.1-M01 "Look at the full six-bit sequence, not only the five payload bits." |
| C2.1-M05 "A failed overall check reports a violation, not a position." (the answer) | C2.1-M02 "Recount the 1s in the complete received frame…" |
| C2.2-M01 "Try arranging the six data bits into more than one row…" (the answer) | C2.1-M03 |
| C2.2-M04 "The corner belongs to two checking groups: the bottom row and the rightmost column." (the answer) | C2.2-M02, M03, M05 |
| C2.3-M01 "Think about the row and column that contain the changed cell." (the answer) | C2.3-M02, M03 |
| C2.3-M04 "…reverse the received value." (the answer) | C2.4-M02, M04 |
| C2.3-M05, C2.4-M01, C2.4-M03, C2.4-M05 (each states the distinction or the result) | |

**Implication [J].** If the Tutor delivers the hint whenever the learner hesitates, half of the P2 moves give away the answer at the first prompt, which is "excessive hinting". Whether the Tutor gives hints early or late is **[U]**. A graded ladder (H1 a method nudge, H2 a more specific cue, then the fallback) needs a contract change (proposed). Recorded as strict expected-failure tests.

### 5.3 Premature disclosure of the answer [V]
13 of the 20 P2 moves send answer-bearing facts to the Tutor on the **first guided turn** (C2.1-M02–M05 the result/count; C2.2-M02/M03/M04 the parity bits being asked; C2.2-M05, C2.3-M02–M05 the changed/located cell and correction; C2.4-M05 the guarantee). The only protection is one sentence in the system prompt. The C2.3 part is C2-004; the rest is a recommended extension (§9, item D).

### 5.4 Authored questions truncated before the Tutor sees them [V] — new finding
`guided_question()` extracts the question with a pattern that stops at the **first `?`**. In four C2 moves the second part of the authored question therefore never reaches the Tutor:

| Move | Lost text |
|---|---|
| C2.1-P2-M02 | **"Why?"** — the request for a reason |
| C2.2-P2-M02 | "Repeat for row 010." |
| C2.3-P2-M02 | "Which complete column fails?" |
| C2.4-P2-M02 | "Which columns are affected?" |

C3 and C4 lose nothing. The effect is pedagogical: C2.1-M02 never asks for a justification, so its reasoning demand is a bare pass/fail prediction. Restoring the authored question is a small code change that alters live prompt content, so it needs approval (§9, item C). **I did not change it.**

### 5.5 Concepts asked before they are shown [J]
- **C2.3-P2-M05** asks whether one failed row and column *prove* a single error. The insufficiency (three-flip counterexamples) is reserved for C3 and never demonstrated in C2, so the learner is asked to evaluate an inference they have not seen. The fallback then supplies it.
- **C2.4-P2-M05** asks what 2D parity can *not* guarantee. M02–M04 show only detection; non-uniqueness is not demonstrated before M05 (the Phase 2 summary table shows it only after the reply).
Both are above the U→M target in demand (relational/evaluative) and precede their teaching. Remedy options need contract text (proposed).

### 5.6 Difficulty steps [J]
Smooth overall. Two jumps: C2.2-P2-M05 (predict all seven checks after one worked example) and C2.3-P2-M02 (count three rows and four columns). Both are within reach because the grid is on screen.

## 6. Research validity

I classified every Phase 3 action by whether it alters the intervention:
| Action | Category | Alters the intervention? |
|---|---|---|
| Visual-builder refactor (per-subsection facts, generated notes) | code, behaviour-preserving (proved byte-identical) | No |
| Steps panels (C2.2-M04, C2.1-M05), ≠ marker (C2.2-P3-M02–M04) | presentation | **Slightly**: one visual per affected move, in the same condition; flagged |
| Model version v1→v2 | additive; v1 records still render | No |
| Offline fact checker | dormant; nothing imports it (a test proves it) | No |
| Tests, reports | none | No |
**Not done (would alter the intervention; approval needed):** C2-004 example and context change; hint ladder; question restoration; P3 reasoning prompts; text rebalancing; wiring any verifier or critical checks.
**Preserved:** move IDs, counts, policies, `required_content_refs`, contract id/hash, event and trace shapes (`pilot_visual` gains optional keys only), session compatibility. A test pins the contract id and hash so no change can slip in unnoticed.

## 7. Tutor and Judge alignment

### 7.1 What is verified here [V]
- The Tutor prompt receives only the active move's facts, never the authored script; the Judge likewise (60 moves).
- P2's first turn is flagged as a question turn; later turns are not; P1/P3 have none.
- The Tutor rules forbid revealing the answer, forbid correctness gating, and require explanation after a wrong or unsure reply.
- The runtime advances through all guided moves whatever the reply (scripted LLM, four different replies).
- The Judge schema (`decision`, `guidance`) cannot express mastery.

### 7.2 What C1 has that C2 lacks (applicability)
| C1 mechanism | Applicable to C2? | State |
|---|---|---|
| Deterministic fact-check of the **learner's reply** supplied to the Tutor | yes (counts, cells, groups) | not present in C2; the offline checker is a first step but would need a *reply* parser |
| Per-move **critical checks** in the Judge prompt | yes; needs authored checks per move | not present |
| Fact check of the Tutor's **own numbers** | yes | **built offline and dormant** (below) |
| Repair-limit pause, conversation-context flag | C1-specific; I did not touch them | unchanged |

### 7.3 Offline checker: what it can and cannot do [V]
It verifies count claims ("1110 has three 1s"), "cell X flips" and "rows/columns that fail", against scenarios computed from the contract. On **150** authored scripts and visual notes: **0 false positives**. On deliberately corrupted copies, every claim it could attribute was caught (**8/8** counts, **6/6** cells, **14/14** group claims in the scripts). Claims it cannot tie to a bit string (for example "The complete frame contains four 1s") are skipped, not guessed. **Coverage: 27 of 60 moves** have at least one checkable claim (24 in the scripts, 29 notes). The remaining moves are conceptual and out of its reach by construction.
**Not claimed:** that wiring it would catch real Tutor errors (no model output was tested) [U]. The Phase 5 finding from C1 (a model Judge approving a Tutor's factual error) is the reason to consider it, but it is C1 evidence.

## 8. SOLO alignment

Target: **Unistructural → Multistructural (U → M)** (locked source). The source says C2 should reach "several distinct, materially correct properties", with the integrated causal account reserved for C3.

### 8.1 Objectives by cognitive operation [J]
| Objective | Operation | SOLO level it asks for | Taught by | Learner production (P2) | In the assessment? |
|---|---|---|---|---|---|
| C2.1.O01 reconnect with C1 | recall | U | M01 | M01 | no |
| C2.1.O02 flips and the odd/even rule | apply to cases, generalise | U→M | M02–M04 | predict, compare | **MCQ1 (even half only)** |
| C2.1.O03 no localization | identify a limitation | U | M05 | M05 | no |
| C2.1.O04 detect/locate/correct | distinguish | M | M05 | M05 | no |
| C2.1.O05 both limitations | list two | M | M05 | M05 | no (SUB1's limitation is about two-bit correction, not single parity) |
| C2.2.O01–O02 motivate, arrange | recall/apply | U | M01 | M01 | no |
| C2.2.O03 compute row and column bits | calculate, several steps | M | M02, M03 | M02, M03 | **no** |
| C2.2.O04 corner | relate two groups | M→R-lean | M04 | M04 | **no** |
| C2.2.O05 every complete group even | apply | M | M02–M04 | — | no |
| C2.2.O06 verify all seven | apply | M | M05 | M05 | MCQ2 (interpretation) |
| C2.3.O01 exactly-one scenario | state | U | M01 | M01 | no |
| C2.3.O02 failed groups | identify | M | M02 | M02 | MCQ2 |
| C2.3.O03 intersection | combine two clues | **R-lean** | M03 | M03 | MCQ2 |
| C2.3.O04 correct | apply | U | M04 | M04 | **no** |
| C2.3.O05 assumption | evaluate an inference | **R-lean** | M03, M05 | M05 | no (SUB1 excludes it) |
| C2.3.O06 contrast with single parity | relate | R-lean | M05 | M05 | no |
| C2.4.O01–O03 | apply to arrangements | M | M01–M04 | M02–M04 | MCQ3, SUB1 |
| C2.4.O04–O06 detection vs location, limits | relate | R-lean | M05 | M05 | SUB1 (partly) |

### 8.2 Findings
1. **The target is reached for recalling parity rules, calculating bits and identifying failures** (U–M). Localization by intersection and the "assumption" idea lean relational (R); they are inside the locked objectives, so I kept them, but they sit at the top of what U→M should demand.
2. **Objectives taught, asked in P2, and never assessed:** all of construction (C2.2.O03–O05) and the correction step (C2.3.O04). Of the assessment's four slots, SUB1 is mapped to C2.1/C2.2 but exercises only the two-bit patterns (C2-012).
3. **Above-target and before-teaching:** C2.3-P2-M05 and C2.4-P2-M05 (§5.5).
4. No move assesses a concept before it is taught **except** those two. No objective is untaught.
5. I did not add advanced objectives and propose none.

## 9. Remaining weaknesses and what needs approval

| # | Item | Needs | Research impact |
|---|---|---|---|
| A | **C2-004**: independent C2.3 example (R2C3), versioned contract | contract change (+ versioning option) | content of C2.3 for all pedagogies; P2 M02 harder; sessions mid-C2 stranded unless versioned |
| A2 | Tier 2: withhold answer-bearing facts at the question stage for C2.3-P2-M02–M05 | live prompt-context change | what the Tutor is told on the first turn |
| B | Dense-move text rework (rebalance M04/M05; single-focus C2.4-P2-M05 question) | contract change | script text, same moves |
| C | **C2-025**: restore the four truncated authored questions (C2.1-M02 "Why?" etc.) | live prompt-content change | restores authored intent; adds a reasoning request |
| D | Tier 3: question-stage context withholding for the other nine P2 moves | live prompt-context change | as A2 |
| E | **C2-022**: graded hint ladder; reword the 10 answer-giving hints | contract change | hint content/frequency (a research variable) |
| F | **C2-023**: add the missing demonstration before C2.3-P2-M05 and C2.4-P2-M05, or reframe the question | contract change | P2 task content |
| G | P3 reasoning: explicit "same / differs" statements; outcomes for the two structure-only contrasts | contract change; **an interactive P3 would be a study-design change** | the P3 condition's definition |
| H | Wire the checker / add critical checks / learner-reply fact check | prompt or Judge change | decision rules |
| I | Assessment items, coverage, calibration (C2-011/012/013) | bank change | assessment |

Everything above is consistent with one new contract version if approved together; changing them one at a time would multiply versions.
