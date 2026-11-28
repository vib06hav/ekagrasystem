# Research Design and Analysis Readiness (Objective F)

Labels: **[SRC]** · **[AUTO]** · **[INF]** · **[OWNER]** · **[LEARNER]** needs learner data. **No statistical result, effect size or power figure appears in this document; none can honestly exist yet.**

## 1. What each configuration is intended to compare
| Cfg | Teaching | Bank | Role |
|---|---|---|---|
| A | V3 | original | **default** condition (what normal learners get) |
| B | V3 | C2_BANK_V2 | same teaching, different *measurement instrument* |
| C | V4 | original | corrected/extended teaching, default instrument |
| D | V4 | C2_BANK_V2 | both changed |
| Contrast | Isolates | Interpretation |
|---|---|---|
| C − A | V3→V4 **teaching bundle**, original bank | teaching effect, *but* original-bank Set-A replay items add pedagogy-differential noise (ASSESSMENT_EXPOSURE_ANALYSIS.md) |
| D − B | V3→V4 teaching bundle, V2 bank | the cleanest teaching contrast for "understanding" (no replay MCQs) |
| B − A, D − C | bank (instrument) | **not a learning effect**: the banks cover different objectives (MCQ2/MCQ3 differ; MCQ1 differs only in Set A; SUB1 shared per set). Report as instrument differences only |
| Pedagogy (P1/P2/P3) within each cell | worked examples vs guided questioning vs contrasting cases | the study's main factor; its allocation mechanism was **not reviewed or changed in this phase** and must be stated in the protocol [OWNER] |
**V3→V4 is a bundle, not one factor:** text differs in **10 moves** (`materials/v3_vs_v4_move_text_differences.csv`); V4 adds a **44-level hint ladder** in P2 (V3 has one authored hint per guided move), question-stage answer isolation, exact-case selection, prerequisite demonstrations (the non-uniqueness demo), sequenced condition and display-fact corrections (`prompt_policy` flags). No result can be attributed to any single one of these. [SRC]

## 2. Controlled vs varying
| Controlled (identical across cells) [SRC] | Varies |
|---|---|
| 60-move structure (5 moves × 4 subsections × 3 pedagogies); objectives per subsection; the same example cases in V3 and V4 (C2.1 and C2.2 fixed facts identical; V4 adds one fact each to C2.3 — the exactly-one-flip assumption — and C2.4 — the non-uniqueness demonstration) | teaching contract text/hints/policies (V3/V4); assessment bank; pedagogy |
| Tutor/Judge prompt skeleton, Judge schema, scoring rule (`MCQ ≥ 2 and SUB ≥ 1`), SOLO progression | the particular set (A/B/C) a learner receives (random); option order (shuffled per learner) |
| Session pinning of contract and bank for the whole session | Tutor wording (model, temperature > 0 ⇒ different text per session) |
**Must be held constant by protocol [OWNER]:** Tutor model/version and temperature, Judge model, **runtime validation mode** (observe vs enforce changes what the learner reads: enforce can replace a reply; use one mode for all arms and report it), date window (model drift), interface build.

## 3. Potential confounders (and mitigation)
| Confounder | Why it matters | Mitigation |
|---|---|---|
| V3→V4 bundle | no single-factor attribution | describe as "V4 package vs V3 package"; component analyses exploratory only |
| **Replay items (original bank Set A)** | recall instead of reasoning; differs by pedagogy (P2 was *asked* the same questions) | set as stratifier; primary analyses not driven by replay items; prefer V2 bank for understanding claims |
| **Non-equivalent banks and sets** | different objective coverage; unmeasured difficulty | never pool across banks; set/bank as model terms; no equivalence claim |
| Random, unbalanced set assignment | chance imbalance of Set A across pedagogies | report allocation table first; balancing = engine change = [OWNER] |
| Tutor non-determinism / model drift | within-arm variance, time effects | fixed model/version, log version; session-level random effect or cluster-robust SE |
| Exposure differences by pedagogy (P2 explanation depends on model compliance) | P2 learners may not get explicit statements [MODEL] | rehearsal check of delivered M05 text; coded delivery-fidelity covariate |
| Validation mode / holds / corrections | alter delivered content or delay sessions | same mode across arms; hold/correction rates reported per arm; sensitivity analysis |
| Prior knowledge / C1 performance | C2 follows C1; learners differ | record C1 outcome; adjust or stratify |
| Attempts and repeated assessment | second attempt sees a different set after failure but identical teaching examples | analyse first attempt as primary |
| Doubts, time-on-task, hint usage | opportunity to learn differs | record; exploratory covariates |
| Operator-selected options at launch (research selection) | only in controlled environments | pin is recorded; verify per session (`audit-export`) |

## 4. Technical holds, invalid responses and missing data — representation  [SRC + AUTO where marked]
Principle: **a system event is never a learner outcome.**
| Event | Recorded as | Treat as | Verified |
|---|---|---|---|
| Claim-validation hold (enforce) | `llm_calls` `TECHNICAL_HOLD`/`CLAIM_VALIDATION_FAILED`; export section row `technical_hold: true`, `counts_as_learner_outcome: false`, `final_response_delivered: false` | system event; **no message, no judgment, no assessment, no progression** | **[AUTO]** test drives a real hold and checks no learner outcome is created and the learner-side retry is refused |
| Validation correction | row `DELIVERED_AFTER_CORRECTION`, original and corrected hashes | system event; **delivered text differs from first generation** | [AUTO] |
| Observe flag | row `OBSERVE_ONLY` with blocking claims, text unchanged | quality indicator of the Tutor/validator; not an outcome | [AUTO] |
| Provider failure / invalid output / word-limit | `llm_calls.status` `FAILED`, `INVALID_OUTPUT`, `TECHNICAL_HOLD` (+ `error_class`) | **missing Tutor response**, retried (≤3 automatic transport retries; staff requeue) | [SRC]; I did **not** audit every consumer of these statuses — analysts must filter on `purpose`, `status`, `error_class` |
| Judge null (`REVIEW_REQUIRED`) | scoring raises "no learner score or failure may be recorded"; bank text: "null … review hold, NOT zero" | **missing score**, not 0 | [SRC] |
| Application failure after a stored provider response | `RECEIVED` + `APPLICATION_FAILURE`, recoverable | system event | [SRC] |
| Abandonment, wrong answers, low scores | sessions/assessment tables | learner outcome | — |
**Rules to pre-specify [OWNER]:** (i) session-level flags `technical_hold_ever`, `corrections_n`, `provider_failures_n`, `judge_null_n`; (ii) a session ending with an **unresolved** system hold before completing C2 is "technical-incomplete": excluded from outcome analysis, **counted and reported per arm**; (iii) differential hold/failure rates between arms are reported as a feasibility finding and as a potential bias indicator; (iv) resolved holds are included, with sensitivity analyses excluding them; (v) a missing Judge score is missing, never zero.

## 5. Primary vs exploratory outcomes  [recommendation; OWNER decides]
Because the pass rule is coarse and MCQ items are partly replay, a defensible structure is:
* **Primary (one):** SUB1 ordinal score (0/1/2; Judge-graded with a rubric identical across banks and sets; blinded to pedagogy/Tutor history by design [SRC]). Caveats: the Judge is **uncalibrated** against humans (Phase 4.4 tooling exists, no calibration run); criterion (c) is more attainable under V4 by design (SUB1 memo).
* **Secondary:** backend pass/fail (`MCQ ≥ 2 and SUB ≥ 1`) per bank; MCQ composite **stratified by set** (original-bank Set A flagged); SUB1 ≥ 1.
* **Exploratory:** criterion (c) coded blind by a human; mental-effort (PAAS) self-report; hint levels used (V4-P2); doubts asked; time on task; corrections/holds; delivery fidelity of M05; component-level V3→V4 differences.
Multiple primary outcomes would need a correction; one primary avoids it.

## 6. Analysis plan (descriptive; no numbers)
* Unit: learner (first attempt). Cluster/robust SE if Tutor session effects are large.
* SUB1: proportional-odds ordinal model with pedagogy, teaching version, bank, set (and interactions of interest) — pre-specified contrasts C−A (original) and D−B (V2), pedagogy contrasts within teaching version, Holm adjustment across pre-specified contrasts.
* MCQ composite: binomial model (3 items) with set; original-bank analysis restricted to Sets B/C as primary-for-MCQ, all sets as sensitivity.
* Pass/fail: logistic; report the gate's dependence on MCQ.
* Missing data: as §4; no imputation of Judge nulls.
* **Sample size and power are not computed**: they need an effect size and variance that do not exist. With 3 pedagogies × 4 configurations (12 cells) a pilot of realistic size supports **feasibility** conclusions (completion, hold rate, floor/ceiling, delivery fidelity, instrument behaviour) — **not** efficacy conclusions. State this in the protocol.
* Pre-registration items: the primary outcome, exclusions, mode/model constants, the set-handling rule, the stopping rule, who codes what blind.

## 7. What exists to support analysis  [AUTO]
Per-session export with pinned configuration identity and `data_sha256` (existing); `tutor_claim_validation` section with holds/corrections/modes (Phase 4.6); `c2_rehearsal_preflight.py audit-export` (identity/mode verification per session); `audit_c2_functional_exposure.py` (item replay table); item-level set recorded in assessment metadata.

## 8. Readiness verdict
**Not ready.** Analysis *structure* is drafted; it is unregistered, depends on owner decisions (primary outcome, set handling, allocation, constants), and no instrument has been validated with learners.
