# Assessment Exposure Analysis — reused teaching examples (Objective E)

Labels: **[SRC]** · **[AUTO]** deterministic comparison (`tools/research/audit_c2_functional_exposure.py` → `evidence/functional_exposure.json`; `evidence/bank_item_diff.json`) · **[INF]** · **[LEARNER]** needs learner data. Banks and contracts unchanged.

## 1. The finding is larger than reported in Phase 4.6
Phase 4.6 compared whole grids and found one exactly reused item. For parity items **the answer depends on which positions flipped, not on the surrounding bit values** (for the grid items, the failed rows/columns follow from the flipped cells alone). The correct unit of reuse is therefore the **flipped positions/cells**. Re-done that way [AUTO]:

| Original bank (contracts V3 and V4 give the same result) | MCQ1 (single-parity two-flip) | MCQ2 (single cell) | MCQ3 (two-bit same row) | SUB1 cases (3 per set) |
|---|---|---|---|---|
| **Set A** | **flips {2,5} on frame 101101 = the taught C2.1 two-flip case** (identical scenario and answer) | **flipped cell R1C2 = the taught C2.2-M05 cell** (answer "R1 and C2" is the taught answer) | **cells R1C1+R1C2 = the taught same-row pair** (same outcome) | none |
| Set B | new flips {1,4} | new cell R2C1 | new pair | none |
| Set C | new flips {2,3} | new cell R1C3 | new pair | **case 2 (R1C1+R2C1) = the taught same-column pair** (other grid, same outcome) |
| **C2_BANK_V2** | no replay (Set A changed to {3,5}) | no replay (cell-and-next-step item, new cells) | no flip scenario (grid construction) | same as original per set: Set C case 2 replays a taught pair |
So in the **original bank, Set A makes all three MCQs replays of taught cases**; no V2-bank MCQ is a replay. SUB1 is not a replay except one case in Set C (both banks).
(Stem/option wording of Set-A MCQ1 even echoes the lesson: the taught line is "…the check passes despite corruption", the keyed option is "It passes, even though the received frame is corrupted".)

## 2. How is the set chosen?  [SRC]
`engine.py` `RandomSelector` picks among the not-yet-seen forms; options within each MCQ are shuffled per learner with `secrets.SystemRandom` and recorded. There is **no balancing or stratification** by pedagogy or configuration, although the bank file's own text says sets should be "allocated independently of pedagogy; balanced across treatments". [SRC] An operator can choose the set at launch in the master console (used for QA), but ordinary assignment is random. Which set a learner got is recorded (`fixed_set_id` in the frozen metadata; `assessment_set_id` for the candidate bank).

## 3. Does it introduce an exposure or memorisation confound?  **Yes, for configurations A and C on Set A. [INF — mechanism clear, size unknown, no data]**
1. **Construct:** on those items a correct answer can come from recalling the taught result rather than applying the rule to a new case, so the MCQ composite no longer measures the same thing for Set A as for Sets B/C. The pass rule (`MCQ ≥ 2` and `SUB ≥ 1`) is **MCQ-driven for these learners**: with three replay items, recall alone can reach 2.
2. **Differential by pedagogy — the dangerous part.** The replayed cases were taught in all three pedagogies, but with different *strength of encoding*: in **P2 the learner is asked the very question** (e.g. C2.1-P2-M03: "If positions 2 and 5 both change… pass or fail?"; C2.2-P2-M05: "If R1C2 changes…"; C2.4-P2-M02: "If R1C1 and R1C2 both flip…") — **retrieval practice with feedback on the identical item**; P1 shows a worked solution; P3 shows contrasted cases. A recall advantage that varies by pedagogy would **bias exactly the comparison the study is about**, and only on Set A of the original bank.
3. **Random assignment dilutes but does not remove it:** about a third of original-bank learners get Set A, with unequal counts per pedagogy by chance. Pooled MCQ analysis would mix replay and non-replay learners.
4. **Not a V3/V4 difference:** both contracts teach the same replayed cases; it is a **bank** property. It does, however, confound **A vs B** and **C vs D** comparisons (original vs V2 bank) with a measurement-validity difference, not just a difficulty difference.
5. The effect on SUB1 is small (one case in Set C, both banks).

## 4. Recommendations for the analysis plan (owner to ratify; none enacted)
1. **Always record and report set per learner; include set as a stratification factor/covariate** in every MCQ-based analysis. Never pool MCQ scores across sets without it.
2. **Pre-specify a primary analysis that is not driven by replay items:** (i) original-bank configurations: MCQ-based outcomes on **Sets B and C only** (sensitivity: all sets with a set×pedagogy term); (ii) bank-V2 configurations: all sets (no replays); (iii) SUB1 for all.
3. **Prefer the V2 bank (B, D) for any claim about understanding**; use the original bank (A, C) as the default-bank comparator with the Set-A caveat stated. Do **not** describe A/C and B/D as measuring the same construct.
4. **Allocation:** if the owner wants Set A excluded or sets balanced across pedagogies, that is a **change to assignment (engine), a research-design decision** — not made here. Alternatives that need no code: operator-selected sets for a pilot cohort; or analysis-time exclusion.
5. Report **how many original-bank learners received Set A by pedagogy** as a design-check table before any outcome analysis.
6. A second, learner-free check is possible and cheap: expert reviewers can rate whether each item is answerable by recall alone (add as item-level question in the expert review).
7. **Do not modify the original bank** (immutable; any fix would be a new bank version needing its own approval).

## 5. What this does not show
How large the recall advantage is, whether it differs by pedagogy in practice, or whether the V2 bank is psychometrically better — all need learner data. [LEARNER]
