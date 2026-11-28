# Assessment–Content Alignment Audit (Objective F)

Read-only. Neither bank nor any contract was modified (hashes unchanged; `tests/test_c2_phase46_tools.py` also asserts the banks are byte-identical after the audit).
Labels: **[AUTO]** automated/heuristic · **[SRC]** source reading · **[HUMAN]** requires human review · **[LEARNER]** requires learner evidence.

## Reproduce
```
PYTHONPATH=src python tools/research/audit_c2_alignment_phase46.py --out docs/audits/c2/phase4_6/evidence
PYTHONPATH=src python tools/research/audit_c2_assessments.py --out docs/audits/c2/phase4_6/evidence/structural     # existing Phase 4.4 structural audit
```
Outputs: `evidence/alignment_phase46.json`, `evidence/structural/assessment_audit.json`.

## Method and its limits
For each item slot a **hand-authored list of required concepts** (K1…K8, in the script) is searched, by regular expression, in the move texts (`exact_delivery`, action, completion evidence) of every pedagogy of V3 and V4. This is a **heuristic**: it first reported a gap for K1 that did not exist (the P1 text says "Two flips change the 1-count by −2, 0 or +2" and "even counts pass"); I read the text, widened the pattern, and re-ran. Treat every remaining flag as "look here", not as a verdict. Spec text is what the *Tutor is told*; what the learner actually sees depends on the Tutor's wording. [HUMAN]

## 1. Do the two banks cover the same ground?  **No.**  [SRC + AUTO]
| Slot | Original bank | C2_BANK_V2 |
|---|---|---|
| MCQ1 | single-parity even-flip limitation (C2.1) | same role (different flipped positions in some sets) |
| MCQ2 | 2-D single-cell check **interpretation** (C2.2, C2.3): *which pair of checks fails?* | single-cell **localisation and correction** (C2.3): *which cell, what next step?* |
| MCQ3 | 2-D two-bit same-row detection (C2.4) | parity-grid **construction** (C2.2) |
| SUB1 | comparison of two-bit patterns | **byte-identical** to the original's (public and private) |

Consequences: the original bank assesses C2.4 with an MCQ and a subjective item; **V2 assesses C2.4 only through SUB1**. V2 adds construction (C2.2) and correction (C2.3) that the original does not assess. The two banks are therefore **not item-for-item or objective-for-objective equivalent**, and no statistical equivalence is established or claimed. Scores from configurations A/C (original) and B/D (V2) are not interchangeable without an equating study. [LEARNER]
(Existing structural audit lists documented objective coverage: original 7 objectives, V2 11 — documentation, not a measurement.)

## 2. Is every assessed concept taught in every pathway?  [AUTO, heuristic]
24 alignment rows per bank (slots × V3/V4 × P1/P2/P3). Findings after reading and correcting the patterns:
* **One true gap:** `K6 — a two-bit pattern is not uniquely localised` (needed by SUB1) is **not taught anywhere in V3-P2**. In V4-P2 it is taught only inside the **Fallback** of C2.4-P2-M04 (said only if the learner has not produced it). P1/P3 teach it outright. SUB1's top score band asks the learner to explain that detection does not guarantee unique localisation or correction, so a P2 learner may be assessed on something the pathway never stated. Whether the rubric strictly needs K6 or only K8 ("detection is not localisation") is an expert call. [HUMAN]
* **Fallback-only teaching in P2 (both versions):** the failed-row-and-column pattern (K2, needed by original MCQ2 and V2 MCQ2) is stated only in the C2.2-P2-M05 Fallback. A P2 learner who answers a question correctly may never hear the explicit statement; that is by design of guided questioning but means P2 and P1/P3 learners reach the assessment with different *explicit* exposure. This is a property of the research design, to be acknowledged in analysis. [INF/HUMAN]
* No concept needed by MCQ1, MCQ3 (either bank) or the other MCQ2 requirements was missing in any pathway. [AUTO]
* No assessed concept depends on a move *after* the section's end (assessment follows the whole section). Within-section ordering (does an item use something introduced later than where its subsection ends?) was not separately assessable by this method. [INF]

## 3. Do items reuse a taught example? (memorisation risk)  [AUTO]
Per item, the complete frame + flipped positions (or the complete received grid) is compared with the contract's taught cases.
| | EXACT taught case | same cell label / same flips, different data | novel |
|---|---|---|---|
| Original bank (9 items × V3/V4) | **1 item** (Set A MCQ1: frame 101101, flips 2 & 5 → 111111 — exactly the C2.1 teaching case), ×2 contracts | 3 items | 5 |
| C2_BANK_V2 | **0** | 1 (same valid frame, new flips) | 8 |
The original bank's Set A MCQ1 can be answered by recalling the taught example instead of reasoning; V2 avoids this. (Both banks claim `no_instructional_frozen_bit_strings`; for the original this is not strictly true for that one item.) [AUTO; HUMAN to judge importance]

## 4. Distractors  [AUTO for grid items; HUMAN for the rest]
* Original MCQ2 (all sets): each distractor is a *real* single-flip outcome pair (R_i + C_j) different from the keyed one; the keyed option equals the recomputed failing groups in 3/3 sets. Distractors are mathematically meaningful, not nonsense.
* V2 MCQ2 and MCQ3 use a different option format (cell + next step; candidate grids); the automatic check was not applicable. Their distractors are visibly plausible (neighbouring cells; "leave it, the parity bits will fix it") but their quality has **not** been verified by this audit. [HUMAN]
* Existing structural audit (Phase 4.4): validators pass for both banks; key-position balance and answer-cue heuristics were recorded there (e.g. original key is the longest option in 0/9 items).

## 5. Reasoning or memorisation?  [HUMAN]
The three MCQs are recognition/selection items (one correct option among four); SUB1 requires explanation scored on a 0–2 rubric — only SUB1 can show reasoning. With 3 MCQs, a learner can pass the MCQ part by recognition; the research question "does P1/P2/P3 produce understanding" is carried mostly by SUB1, which is **identical in both banks and in all sets**. Retaking a different set therefore repeats SUB1 verbatim.

## 6. Wording ambiguity / demands beyond the teaching  [HUMAN]
Not machine-judged. Flagged for the expert review: the SUB1 prompt's complexity (three cases, two requested judgments each); V2-MCQ3 requires constructing a full 3×4 grid mentally (more working than the taught C2.2 example, which used 2×3 data too — check).

## Summary of what is and is not established
* Established [AUTO]: the banks differ materially in coverage; SUB1 is shared; one original item reuses a taught case; one pathway (V3-P2 / V4-P2-Fallback-only) gives thin support for SUB1's non-uniqueness point.
* Not established: item difficulty, discrimination, reliability, equivalence of banks or of sets A/B/C, construct validity. [LEARNER]

---
## Errata (added in Phase 4.7 — three statements above were wrong or overstated)
1. **"SUB1 … identical in both banks and in all sets" / "retaking a different set repeats SUB1 verbatim" is WRONG.** What is true: for each set letter, SUB1 is byte-identical **between the two banks** (A↔A, B↔B, C↔C), and the **scoring rubric** is identical across sets. The SUB1 **prompt, grid and flipped cells differ between Sets A, B and C** (verified by direct comparison; Phase 4.7 `evidence/bank_item_diff.json`). My misreading came from the existing audit's flag `sub1_byte_identical_in_all_sets`, which compares bank vs bank per set, not set vs set.
2. **"K6 (non-uniqueness) is not taught in V3-P2 / only in a V4-P2 Fallback — SUB1's top band may need it" overstated.** SUB1's top band requires the *principle* "detection does not guarantee unique localisation or correction of both changed cells" (objectives C2.4.O04/O05), which both V3 and V4 state at C2.4-M05 in all three pedagogies and pass to the Tutor as the `limitation` fact. K6 is an *illustration* (V4 only). See `../phase4_7/SUB1_ALIGNMENT_DECISION_MEMO.md`.
3. **"P2 learners may never hear the explicit statement" misunderstood the runtime.** The authored `Fallback` text is not sent to the Tutor; the Tutor prompt instructs it, after any learner reply, to "supply the correct explanation even when wrong or unsure" using the move's required concepts and facts. Explicit P2 exposure therefore depends on model compliance, not on the learner's answer being wrong. [MODEL]
4. **Example reuse was under-reported ("1 item of 9").** Phase 4.6 compared whole grids. Because a parity item's answer depends on *which positions flipped*, not on the other bits, functional reuse is higher: in the original bank's **Set A all three MCQs replay a taught case** (flips {2,5}; cell R1C2; cells R1C1+R1C2). See `../phase4_7/ASSESSMENT_EXPOSURE_ANALYSIS.md`.
