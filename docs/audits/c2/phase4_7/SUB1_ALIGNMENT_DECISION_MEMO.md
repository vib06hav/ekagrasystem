# SUB1 Alignment — Decision Memo (Objective E)

Labels: **[SRC]** read in the repository · **[AUTO]** automated check · **[INF]** inferred · **[HUMAN]** needs expert ruling · **[MODEL]** depends on real Tutor behaviour · **[OWNER]** your decision.
Nothing was modified: SUB1, both banks and all contracts are byte-identical to the start of the phase.

## 0. Corrections to what I told you in Phase 4.6 (read first)
The Phase 4.6 report said SUB1's top band may require something V3-P2 never teaches, and that SUB1 is identical across all sets. Three of those statements were wrong:
1. **SUB1 differs between Sets A, B and C** (different grids and flipped cells); it is identical **between the two banks for each set letter**, and the **rubric** is identical across sets. [AUTO — `evidence/bank_item_diff.json`]
2. The "gap" I reported concerned a *demonstration* (the same four failed groups also fit R1C2+R2C1), which the rubric does **not** require. [SRC]
3. In P2 the authored `Fallback` is not what the learner is "left without": the Tutor is instructed to supply the explanation after any reply. [SRC]
The corrected analysis follows. (Errata appended to the Phase 4.6 files.)

## 1. Exactly what SUB1's highest band requires  [SRC — `C2.json` / `c2_assessment_bank_v2_candidate.json`, `private.subjective_resolved.contract`]
Score **2** requires **all** of:
* **(a)** correct analysis of **all three** independent two-bit cases (same row, same column, different rows *and* columns): which complete rows/columns **fail** and which affected row/column **still passes**;
* **(b)** a statement that **all three** patterns are **detected**;
* **(c)** an explanation that **detection does not guarantee unique localisation or correction of both flipped cells**.
Score **1**: at least two of the three analysed correctly and corruption recognised as detected; the limitation **may be omitted or incomplete**. Score **0**: no usable analysis, or a material invalidator (e.g. "two-bit errors are always missed", "automatically corrected", "same row ⇒ that row fails").
Full-credit blockers: fewer than three patterns right; confusing a passing affected group with the failing orthogonal ones; claiming unique localisation/correction. `null` = grading ambiguity → **review hold, not zero**.
The rubric is the same text in every set and in both banks. Only the grid/cells differ.
**Maps to authored objectives:** the contract's target evidence ("distinguishes detection from guaranteed localization or correction") = **C2.4.O04** ("Distinguish detecting corruption from uniquely locating and correcting both changed cells") and **C2.4.O05** ("Full 2D parity does not generally guarantee unique correction of arbitrary two-bit corruption"); (a)/(b) = **C2.4.O01–O02**.
**Where it matters for the existing pass rule:** `passed = MCQ points ≥ 2 and subjective ≥ 1` [SRC `assessment_grading.py`]. Band 2 versus band 1 — i.e. exactly criterion (c) — **does not affect pass/fail**; it affects only the raw 0/1/2 score.

## 2. Is it taught, in each configuration?  [SRC + AUTO]
| Rubric element | Where taught (every pathway has it unless noted) |
|---|---|
| (a) same row: row passes, two columns fail | C2.4-M02 (P1 stated, P2 asked then explained, P3 "Same row R1C1,R1C2…" in M02) |
| (a) same column: column passes, two rows fail | C2.4-M03 (P1, P2); P3 in M02 |
| (a) different rows & columns: two rows and two columns fail | C2.4-M04 (P1, P2); P3-M03 |
| (b) all three detected | P1/P2 M02–M05; P3 M02–M04 |
| **(c) detection ≠ unique localisation/correction (the *principle*)** | **C2.4-M05 in P1, P2 and P3, in V3 and in V4** (V3-P1-M05 "Detection does not guarantee unique localization/correction of both"; V3-P2-M05 same in its explanation; V3-P3-M05 "does not generally locate and correct both uniquely"). The Tutor receives it as required concepts O04/O05 and as the `limitation` fact. |
| (c) a *worked demonstration* that the same failed groups fit another pair (R1C2+R2C1) | **V4 only**: P1-M04, P2-M04 (+M05), P3-M03 (fact `non_uniqueness_demo`). **V3: nowhere.** |
So: the **rubric's requirement (the principle) is taught in all six pathways (V3/V4 × P1/P2/P3)**; V4 additionally *shows why*. In V3 the principle is stated but never demonstrated.

## 3. Can a learner reach the top band from the taught content alone?
* **Yes in principle, in every pathway**, provided the Tutor delivers what it is told. The elements (a)–(c) are all taught. [SRC]
* **Transfer is required:** SUB1's grid and cells differ from the taught ones (taught: R1C1+R1C2, R1C1+R2C1, R1C1+R2C2 on `1010/0101/1111`). Set C's second case (R1C1+R2C1) *is* a taught pair on a different grid; all other SUB1 cases are new positions. The general rule ("flips in one row ⇒ that row passes, the two columns fail") is taught through instances plus "because it contains two flips"; it is never stated as a bare general rule. Whether that is enough for a novice to transfer is an **expert judgement** [HUMAN].
* **P1/P3 vs P2:** P1 and P3 state (c) outright. In P2 the Tutor first asks, then (rule in the Tutor prompt: "supply the correct explanation even when wrong or unsure") explains. So P2 learners are exposed to (c) **if the model follows that rule** [MODEL]; the rehearsal should check explicitly whether the delivered C2.4-M05 text for each pathway contains the principle (add as a mandatory review item).
* **V3 vs V4:** V4 gives a stronger route to (c) (a demonstration). A V4 > V3 difference on SUB1 band 2 is therefore *predicted by design* and is part of what V4 is meant to improve — but it is also a difference that is not independent of the rubric: report it as a **teaching-content effect on the limitation criterion**, not as general SUB1 improvement.

## 4. Does the rubric assess an intended objective or an extra insight?
**An intended objective.** (c) restates C2.4.O04/O05 (and is the stated "limitation" evidence element), and the "detects every pattern" analysis restates O01–O02. The demonstration of *which* other pair fits (non-uniqueness mechanism) is **not** required by the rubric. [SRC]  What *is* extra relative to the taught text: nothing identified beyond the transfer demand above.

## 5. Options and their research consequences
| Option | What changes | Pros | Cons / consequences |
|---|---|---|---|
| **A. Retain the current rubric** | Nothing | Matches authored objectives; keeps A/B/C/D comparable; does not touch immutable banks; the existing pass rule ignores band 2 | Band-2 difference V4>V3 is a designed teaching effect and must be labelled as such; relies on the Tutor actually delivering (c) in P2 [MODEL] |
| **B. Clarify the teaching content** | A V4 revision (V3 is immutable) e.g. state the general same-row/column rule and (c) more explicitly in P2 | Reduces transfer burden and model dependence | New V4 version ⇒ expert/hint/beginner reviews of changed moves must be redone; changes two things in the V3→V4 bundle further; needs your approval; not needed if A is acceptable |
| **C. Revise the rubric** | A new bank version (the original is immutable; V2 is a candidate) and Judge re-calibration | Would fit if experts say (c) demands more than O04/O05 | Breaks comparability between banks/configurations; Judge calibration (Phase 4.4 tooling exists, uncalibrated); only justified by an expert finding that the rubric over-reaches — none exists |
| **D. Exclude (c) from the primary outcome, report it separately** | Analysis plan only | Protects the primary comparison from the V3/V4 demonstration difference; no content change | The Judge returns one 0/1/2 score and a free-text reason; separating (c) needs either a **second blind human coding** of the responses (or a changed Judge output, which is out of scope) |
**Recommendation (not enacted): A now, with D as the pre-specified analysis structure.** Primary = pass/fail by the existing rule (independent of (c)); SUB1 band as an ordinal **secondary**; criterion (c) coded **blind by a human on all (or a random sample of) responses** as an explicit exploratory outcome. Revisit B/C only if the expert review (EXPERT_REVIEW_COORDINATION.md) or the rehearsal shows (c) is not actually delivered/learnable.

## 6. Open items for this memo
* Expert ruling: is transfer from instance to rule adequate? (expert sheet, subsection-level question) [HUMAN]
* Rehearsal check: does the delivered C2.4-M05 text, in all pathways, state O04/O05? [MODEL]
* Owner: confirm A+D [OWNER].
