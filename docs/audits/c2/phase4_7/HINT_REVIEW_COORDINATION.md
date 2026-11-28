# Hint Review Coordination (Objective C)

**Status: ready to execute. No review has been performed. Hint content was not modified.** Labels: [SRC] · [AUTO] · [HUMAN] · [OWNER].

## 1. Existing material inspected
| Path | Finding |
|---|---|
| `docs/audits/c2/phase4_6/HINT_REVIEW_SHEET.md` + `evidence/hint_review_key.json` | 44 levels / 20 moves in **delivered order** with a coordinator key. Two weaknesses for blind review: (1) reviewers saw **level numbers and order**, so ratings could anchor on position; (2) **no reference answer** was supplied, so "does this reveal the answer?" could not be judged consistently; and it lacked "relevance" and "preserves learner reasoning". |
| `src/solo_harness/studies/controlled_c2_contracts_v4.json` (`hint_ladder.levels`) | 44 levels confirmed [AUTO: `tests/test_c2_phase47_tools.py`]; plus **10 withheld authored hints** (`hint_ladder.withheld_authored_hint`, one on each of 10 moves) that are *not delivered* and must not be shown. |
Superseded for execution by the two-pass design below (generated: `materials/hint_review_pass1_blind_A.csv`, `…_B.csv`, `hint_review_pass2_ordered.csv`, `hint_reference_answers_for_reviewers.csv`; coordinator-only: `materials/COORDINATOR_ONLY/hint_review_coordinator_key.json`).

## 2. Design: two passes so reviewers do not know the intended progression
**Pass 1 — one hint at a time, shuffled, opaque IDs.** Each reviewer gets all 44 hints in an **independent random order** (fixed seeds recorded in the coordinator key), each identified only by a 6-character opaque ID (no level number, no move id, no order cue). For each hint the reviewer sees: the question shown to the learner, a **neutral reference answer** (the authored answer with instruction wording removed; needed only to judge leakage), and the hint text. Ratings: usefulness of direction (1–4), relevance to the question (1–3), **reveals the answer** (0 no · 1 hints at it · 2 partly states it · 3 states it), clarity (1–3), preserves learner reasoning (1–3).
**Pass 2 — ordered, after Pass 1 is submitted.** Hints in delivered order per move (level shown now) with the question: *adds useful information vs the previous hint?* · *progression appropriate?* · *final hint excessively revealing?* (last level only) · comment. Pass 2 must not be started until Pass 1 is returned and locked.
**Blinding scope (what is and is not hidden):** hidden — authored/derived source, hint "kind", rationale, withheld authored hints, move/level in Pass 1, the other reviewer's ratings. Not hidden — the question and the reference answer (reviewers must know the answer to judge leakage) and, in Pass 2, the order (necessary to judge progression). [AUTO: test asserts Pass-1 sheets contain none of those words, opaque ids, two different orders, blank rating cells, and that all 44 ids map to the key.]

## 3. Reviewers [OWNER]
Two independent hint reviewers (instructional-design or CS-education background; one should be able to recompute the parity facts) + one tie-breaker who has seen neither sheet. Pseudonymous IDs; ID key kept outside the repository (same rules as EXPERT_REVIEW_COORDINATION.md §3). Optional third perspective: a novice reviewer (does the hint help someone who does not yet know the answer?) — hint review by experts alone is biased toward "obvious".

## 4. Agreement and disagreement resolution
1. Coordinator merges Pass 1 and Pass 2 per hint. **Agreement:** usefulness and clarity within ±1; relevance within ±1; **reveals_answer identical or adjacent within {0,1} or {2,3}**; progression/final identical.
2. Report percent agreement and weighted κ for **reveals_answer** (the safety-critical scale); with 44 items κ is imprecise — report counts, not just κ.
3. Disagreements → tie-breaker rates independently, then a short joint discussion of the two reviewers and the tie-breaker; record the final label and reason in `findings_log.csv`. A disagreement on **reveals_answer across the {0,1}|{2,3} boundary is never averaged**: it is resolved by discussion or left open.
4. Findings of **reveals_answer ≥ 2**, **final hint excessively revealing = Y**, or **progression = N** become *proposals* for a V4 revision to the owner. **No hint is edited in this process**; V3 has no hint ladder (one authored hint per guided move sits inside its delivery text); the review covers the 44 V4 ladder levels only, V3's single hints are not reviewed here ([OWNER] D2), and V2/V3 are immutable.
5. Unresolved items stay open and are listed in the decision gate.

## 5. What automated checks do and do not say
Phase 4.6/4.7 leakage tests show that **no authored hint level is blocked by the validator** and that 0 of the 10 withheld authored hints is flagged [AUTO]. That is *absence of a detectable defect by a narrow tool*, **not** evidence that hints are pedagogically appropriate: the validator cannot judge hint strength, and it cannot see wording that states a rule or repair without a recognised claim (Phase 4.6 documented set h1/h2). Do not cite the automated result as hint approval.

## 6. Ready-to-run status
Materials generated and tested; coordinator procedure written; **outcome status: Evidence unavailable** until two independent reviewers return Pass 1 and Pass 2 and the tie-breaker resolves disagreements.
