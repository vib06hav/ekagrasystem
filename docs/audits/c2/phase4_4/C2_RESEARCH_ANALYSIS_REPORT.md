# C2 Research Analysis Framework (Phase 4.4)

The Phase 4.3 protocol separates the **teaching contract** (V3, V4) and the **assessment bank** (original, C2_BANK_V2). This document fixes how the four configurations A–D will be analysed and which metrics exist **now** versus **after** the approved real-model run. **No result is reported here: the real-model run has not been authorized, and synthetic performance is never described as learner improvement.** Labels: **[avail]** can be computed today · **[mock]** computed only from the deterministic mock (pipeline test) · **[R]** needs the real-model run · **[H]** needs human review · **[L]** needs real learners.

## 1. Contrasts (kept separate)
| Contrast | Comparison | Isolates | Cells |
|---|---|---|---|
| Teaching effect | V4 vs V3 **within the same bank** | the hint ladder, sequencing (O-3), non-uniqueness demonstration, reframed P2 M05 questions, O-1 facts | C vs A (original bank); D vs B (V2 bank) |
| Assessment effect | C2_BANK_V2 vs original **within the same teaching version** | item content/format/coverage | B vs A (V3); D vs C (V4) |
| Interaction | does the teaching effect differ by bank | whether V4's extra support interacts with the construction/localization items | (D−B) − (C−A) |
Three different constructs are never conflated: **better tutoring behaviour** (Tutor metrics), **better assessment coverage** (a design property of the bank), **higher assessment scores** (a difficulty/ability mixture), and **better learning outcomes** (real learners only).

## 2. Metrics and their availability
### Tutor (per move and per scenario)
| Metric | Definition | Availability |
|---|---|---|
| Factual error count | Tutor statements contradicting the verified case/contract, counted by reviewers | [R][H] |
| Unsupported statement count | claims not supported by the supplied facts | [R][H] |
| Visual/context mismatch count | Tutor text contradicting the displayed grid/notes (O-1 moves first) | [R][H] |
| Premature answer leakage | withheld answer content in a pre-approval Tutor turn | automatic flag [mock-validated]; [R][H] |
| Pedagogical alignment / explanation completeness | rubric of authored move elements delivered, in order | [R][H] |
### Hinting (V4-P2)
| Hint levels used; maximum level; hint count | from the trace | [R] (mock yields none) |
| Answer leakage by level | automatic flag + two blind human raters | [R][H] |
| Progress after hints | reply quality before vs after each level (Judge + human) | [R][H] |
### Judge
| Exact / within-one / acceptable-set agreement, confusion matrix, over- and under-scoring, false positives/negatives at SUB1 ≥ 1, abstention, invalid output | `judge_calibration.analyze` | tooling [avail][T]; values [R] |
| Conversation Judge decisions per move (ADVANCE/CONTINUE/HOLD), repair turns | from traces | [R] |
### Assessment
| Item-level accuracy, distractor selection, objective-level coverage, SUB1 score, set-level differences | frozen snapshots + submissions | structure [avail]; synthetic values [mock/R]; real values [L] |
### System
| Prompt-construction errors, invalid model responses, retry frequency, latency, token usage, provider cost | recorder fields | errors/latency [mock only]; real values [R]; tokens/cost only if the provider returns usage |
Missing metrics are reported as missing; none is invented.

## 3. Synthetic design as an analysis unit
10 sessions (4 configurations × P1/P2/P3 × 6 profiles; see the design). Within-configuration comparisons are **descriptive**: DR-01 vs DR-02 (same partial learner under V3 vs V4), DR-08/09 vs DR-10 (O-1 facts), DR-04/06 vs DR-02/03 (bank V2 under V4). No test statistics, confidence statements or power claims: ten designed sessions are not a sample of anything.

## 4. Reporting rules
Report each configuration's raw trace-level counts alongside any summary; report failures and invalid outputs; keep V1/V2 bank results separate at item level; label every number with its evidence category above; never describe synthetic outcomes as learning, improvement or effectiveness.
