# C2 Phase 4 — Implementation Report

*Baseline: branch `integration/c1-master-console`, HEAD `224e86a` (Phase 3 commit present). Nothing committed, staged, pushed or merged. No migration against any existing database, no Docker rebuild, no secrets touched, no provider called. The Docker dev site on port 18090 was neither used nor modified (it is still listening, started by Docker, not by me).*
**Labels:** **[V]** verified by test/measurement · **[J]** judgement · **[U]** needs a real model or learners.

## 1. Summary
| Priority | Outcome |
|---|---|
| P1 C2-022 hint delivery | **Implemented as candidate contract V4 (inactive).** Root cause found; a 2–3 level ladder for all 20 P2 moves; deterministic state; 123 tests incl. a real-engine multi-turn run. **Needs approval to activate** because it changes P2 interaction counts. |
| P2 C2.4-P2-M05 evidence | **Leak confirmed** (the case evidence lets a model derive both halves of the conclusion). **Fixed in V4; remains in V3.** |
| P3 Assessment alignment | **Audited; change proposal written; nothing implemented** (approval gate). 16 of 23 objectives unassessed, including construction and correction. |
| P4 SOLO | Matrix for all 60 moves; two P2 moves ask above U→M before teaching. |
| P5 Isolation exceptions | **Both remain justified** (§4). |
| P6 60-move review | Done (§5). |
| P7 Tutor/Judge validation | Deterministic stub tests only (§6). Real-model behaviour **unverified**. |
**Decision needed:** nothing in Phase 4 is live. V3 is still the active contract; V4 and the assessment proposal wait for your approval.

## 2. Current issue register
See `C2_CURRENT_ISSUE_REGISTER.md` (every audit/Phase 3 issue re-checked against current code). New in Phase 4: **C2-026** (Tutor/Judge facts for C2.1-M02 preview M05's example), **C2-027** (V3 made Set C MCQ2 carry the C2.3 example pair as a distractor; Set A MCQ2's key equals the C2.2 example pair), **C2-028** (C2.4-M05 evidence leak).

## 3. What was implemented

### 3.1 V4 candidate contract and hint ladder (C2-022)
- `tools/research/build_c2_contract_v4.py` builds `controlled_c2_contracts_v4.json` from V3 (`--check` proves equality; V4 differs from V3 only by `hint_ladder`, `prompt_policy`, `contract_id`, `supersedes`, `status`, `v4_changes`: tested).
- `controlled_executor.CONTRACT_FILES` registers V4; **`ACTIVE_CONTRACT_ID` unchanged (V3).**
- `controlled_unified_prompts.hint_state()` + hint rules, gated by `prompt_policy.hint_ladder`. Details, tables and limits: `C2_HINT_ARCHITECTURE_REPORT.md`.
- **Moves affected (V4 only):** the 20 P2 moves (hint ladder); C2.4-P2-M05 additionally (profile p4). P1/P3: none.
- **Hint improvements:** 20 moves receive a ladder (10 with an authored hint delivered verbatim; 10 where the authored hint is withheld as answer-giving; 34 derived levels).
- **No change** to hint frequency, interaction count or timing in V2/V3 [V]: tests prove the V3 prompts contain no hint policy/rules and equal the previous prompts.

### 3.2 C2.4-P2-M05 evidence (C2-028)
**Investigation** (`evidence/c2_4_m05_derivability.json`, computed with the parity module):
| Case | Failed groups the V3 Tutor sees | Detected? | Two-flip pairs (any of 12 cells) producing exactly that pattern |
|---|---|---|---|
| same row (R1C1, R1C2) | C1, C2 | yes | 3 |
| same column (R1C1, R2C1) | R1, R2 | yes | 4 |
| different rows & columns (R1C1, R2C2) | R1, R2, C1, C2 | yes | 2 |
Over all 66 pairs: 66 detected, **0 uniquely correctable**. So the evidence the V3 Tutor receives at the question turn **is sufficient to derive both halves** of the expected conclusion (guarantee: every case has a failing group; limitation: each pattern fits several pairs). Classification: it is *not* "redundant and removable" for scaffolding in general, but at the **question turn** it is *answer-bearing*.
**Separation (V4, p4 profile):**
| Class | Content |
|---|---|
| Learner-visible premises | which cells flip in each of the three cases; the grid (visual) |
| Tutor-permitted at the question turn | case names and flipped positions (the premises), the question, the hint level 0 (none) |
| Tutor-prohibited at the question turn | per-case failed rows/columns, passing group, other groups, guarantee, limitation; the five objectives (they state or frame the answer: O02/O03/O05 state it; O04 and O06 frame "detection vs unique localization" and "guaranteed two-bit detection") |
| Judge-only | all of the above, unchanged |
After the learner's reply the full evidence returns. Guidance is not crippled: the Tutor still has the question and the three cases' positions, and V4 adds a ladder that scaffolds by *asking* ("in each case, did at least one check fail?"; "could the failed-group pattern alone name the two cells?") rather than telling. **The authored question and learning objective are unchanged.** Tests: `test_c2_4_m05_*` (2). **Visual:** unchanged and correct (the prompt-stage visual shows no outcome).

## 4. Review of the two isolation exceptions [V + J]
| | C2.3-P2-M01 | C2.1-P2-M05 |
|---|---|---|
| Question | "If exactly one transmitted cell has flipped but the receiver does not know where, which checking groups could reveal that something changed?" | "Compare two possible received frames: 100101 and 001101. Both fail the overall parity check. Does that failed result by itself reveal which position changed?" |
| Tutor context at the question turn | initial valid grid; the exactly-one condition; one objective (premise) | the two frames (the question itself states both fail); wording-only protection (neutral requirement; O03/O05 withheld) |
| Answer | its row and column | no (a failed check reports a violation, not a position) |
| Can the Tutor state the answer from context? | **No**: no result, cell or failed group is present; the requirement names the topic ("affected groups"), not a value | **No**: the facts are premises; the answer-stating objectives and requirement are withheld |
| Pedagogically necessary? | Yes: the question is general; its facts are only the premise, so there is nothing to withhold | Yes: the premise facts are what the learner compares |
| Verdict | **Justified, retained** | **Justified, retained**; the Phase 3 wording protection stays |
Residual: with the ladder (V4) neither move shows ladder text on the question turn (tested), and C2.3-M01's authored hint (which states the answer) is withheld.

## 5. Focused review of the 60 moves [J + V]
Full table (objective, SOLO, demand, words, tags, hint, gap): `C2_SOLO_ALIGNMENT_REPORT.md` §4. Findings by category:
| Category | Finding |
|---|---|
| Seven dense moves | Five restructured in Phase 3 (steps). **C2.4-P1-M05, C2.4-P2-M05 (117 words, the longest in C2) and C2.4-P3-M04 remain dense**; text rework was never approved. |
| Five restructured moves | Steps panels read well; reasoning present; no new learner requirement. |
| Eleven P3 contrast moves | Both sides are shown (Phase 2). Explicit "what stays the same / what differs" statements are authored only in some; adding them is a text change (not made). **P3 stays non-interactive.** |
| Eighteen isolated P2 moves | Question-stage payload audited in Phase 3; V4 adds scaffolding by ladder. |
| Four restored questions | C2.1-M02 now also asks "Why?"; C2.2-M02 two rows; C2.3-M02 row and column; C2.4-M02 columns. They add multi-part questions (C2-021); the hint ladder helps. |
General checks, all 60 moves: clear objective, prerequisites in order (nothing asked before taught **except** C2.3-P2-M05 and C2.4-P2-M05), a worked example or visual on every move, consistent P1/P2/P3 content, hint availability **only in P2** (V3: one, never delivered; V4: a ladder). Feedback: P2 gets an explanation after the reply (all versions); there is no per-reply correctness feedback beyond the Tutor's own (by design: no mastery gate).

## 6. Tutor and Judge validation (deterministic stubs) [V]
Not real-model behaviour. Verified at the prompt-contract level (tests named in the test report):
| Question | Result |
|---|---|
| Tutor receives sufficient conceptual context | question, premise facts, remaining objectives, rules, notice, hint state (123 + 270 tests) |
| Receives only permitted hints | exactly the current level; no other level; no withheld hint (20 moves) |
| Cannot access prohibited answers | leaf-value, coordinate, bit-string and objective checks (all 20 moves, V3 and V4) |
| No answer-bearing text in question-stage payload | verified; one V3 residual (C2.4-M05) fixed in V4 |
| Judge receives complete ground truth | full facts and authored requirement for 20 moves; no ladder text |
| Judge handles equivalent correct responses / partial credit / conceptual vs arithmetic mistakes | **Only structurally**: the rubric defines equivalent wording, a 0/1/2 anchor with partial credit, conceptual *invalidators* vs check-outcome *blockers* [V]; the scoring gate is covered by 36 boundary cases. Whether a model grades equivalent answers equally is **[U]**. |

## 7. Remaining limitations
1. Nothing in Phase 4 is active; V4 needs approval and review of 34 derived hint texts.
2. Hint-turn leakage depends on the Tutor obeying the single-level rule; facts are present on hint turns (needed to judge correctness).
3. No hint-level telemetry field.
4. Real Tutor/Judge behaviour, real learners, and the hint classification of "unsure" are unverified.
5. C2-026 (later-move preview in Tutor/Judge facts), C2-005, C2-010 (three moves), C2-013, C2-015 remain open.
6. The 10 strict-xfail tests in `test_c2_phase3_pedagogy.py` still describe V3's hint findings and remain expected failures, because V3 is unchanged (V4 addresses the same findings in the candidate: see `test_c2_hint_ladder.py`).

## 8. Research implications
See `C2_V4_RESEARCH_CHANGE_RECORD.md`. In short: V4 is a P2-only intensity change (more learner turns for struggling learners) that alters the P2-vs-P1/P3 contrast; it must be approved and recorded; assessment changes are independent of contract versions and need their own bank version.

## 9. Files
**New:** `controlled_c2_contracts_v4.json`, `tools/research/build_c2_contract_v4.py`, `tests/test_c2_hint_ladder.py`, `tests/test_c2_phase4_assessment_alignment.py`, `docs/audits/c2/phase4/*` (7 reports + evidence).
**Modified:** `runtime/controlled_executor.py` (registry entry only), `runtime/controlled_unified_prompts.py` (hint state/rules; profile lookup), `runtime/c2_answer_isolation.py` (profile p4).
**Untouched:** V2, V3, the assessment bank, the protected files, the Master Console files, C1/C3/C4.
