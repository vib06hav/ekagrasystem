# C2 Tutor / Judge Content Alignment Audit

**Source of truth.** Both the Tutor and the Conversation Judge receive the move's facts from the same function (`_selected_facts`); the authored `exact_delivery` text is **not** in either prompt (only the action description, the objectives, the visual descriptor and the facts are). So alignment means: do the facts the models receive match what the move teaches and displays?

## 1. Programmatic results (all 60 moves, V2/V3/V4; prompts built at the question and replied stages)
| Check | V4 | V3 | V2 |
|---|---|---|---|
| Replied stage: Tutor facts == Judge facts | 60/60 | 60/60 | 60/60 |
| Question stage: Tutor facts ⊆ Judge facts | 60/60 | 60/60 | 60/60 |
| A case the text uses is missing from the facts | 0 | C2.1-P3-M02, C2.1-P3-M03 | same |
| Facts carry evidence this pedagogy has not shown (premature/foreign) | 0 | 9 fact findings (001101 ×6, R2C3 at C2.3-P2-M02, 2 text-case omissions) + 3 sequencing (intersection method in C2.3-M01 facts) | 8 fact findings (001101 ×6, 2 omissions) + 3 sequencing |
| Displayed value invisible to the Tutor (Phase 4.4 O-1, non-derivable) | 0 (3 moves corrected) | 3 moves | 3 moves |
The V3/V2 items are CI-IMM-001…012 (immutable, registered). V4 has none.

## 2. Judge expectation vs what is taught
- **SUB1** (assessment Judge) expects: failed/passing groups for the same-row, same-column and different-rows/columns patterns, detection, and the localization limitation. All of these are taught in every pedagogy by C2.4-M02…M05 (objectives C2.4.O01, O02, O04, O05; coverage table). The non-uniqueness limitation is **demonstrated before it is asked** in V4 (C2.4-M04 / P3-M03); in V3 the limitation is stated at M05 without a prior demonstration (documented Phase 4.1 finding, CI-related, V3 immutable).
- **Conversation Judge**: moves' completion evidence matches the authored explanation; for P2 the Judge sees the answer-bearing facts at the question stage (by design) while the Tutor does not.
- **Equivalent wording:** the SUB1 contract lists legitimate alternative explanations; whether the real Judge credits unconventional wording is an empirical question (Phase 4.4 calibration, **not run**).
- **Does the Tutor reveal what the learner must infer?** Question-stage withholding for P2 is unchanged and tested (270 isolation tests); V4's C2.3-P2-M02 and C2.3-M01 trimmed facts keep the Tutor from receiving R2C3 / the intersection method early. Hint texts reveal nothing the question does not give (checked).

## 3. Mismatches reported
Only the registered V2/V3 fact-selection defects (SS-002, CI-IMM-001…012). No contradictory Tutor/Judge expectation was found in V4. **Not verified:** real-model behaviour of either model [not yet validated]; whether Judge repair guidance ever teaches something the Tutor did not (needs the dry run).
