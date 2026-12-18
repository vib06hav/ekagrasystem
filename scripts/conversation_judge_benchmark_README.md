# EkagraAI — Conversation Judge sensitivity benchmark

## Purpose

Determine whether low reasoning catches scientific and pedagogical defects as reliably as provider-default reasoning, without creating unnecessary repair loops. This is a frozen-request comparison, not a full teaching simulation, a new prompt revision, an assessment-scoring study, or a latency optimization project. The validated word-budget policy is not altered. The application source and credentials are not included.

## Running

Copy `conversation_judge_sensitivity_audit.py` and `conversation_judge_cases.json` into the existing repository's `scripts/` directory. Run from the repository root with the existing virtual environment and OpenRouter credentials (environment `OPENROUTER_API_KEY` / `EKAGRA_DEV_OPENROUTER_API_KEY` or repository `dev.env`).

```powershell
.venv/Scripts/python.exe scripts/conversation_judge_sensitivity_audit.py --output-dir local-artifacts/judge-sensitivity --dry-run
.venv/Scripts/python.exe scripts/conversation_judge_sensitivity_audit.py --output-dir local-artifacts/judge-sensitivity
```

Default: 54 cases × 2 reasoning settings × 2 repeats = 216 requests, sequential, shuffled case order, alternating/counterbalanced order of the two settings. `--repeats 1` runs 108 requests; `--primary-only` excludes four interpretive cases; `--section C1 C2` selects sections. A partial run can be resumed with the same arguments and output directory; failed calls are retained as observations, not automatically retried. Use a new output directory to change settings. No model calls run in dry-run mode.

## Case construction

27 defect/control pairs, 54 individual cases, 27 expected ADVANCE and 27 expected CONTINUE. 30 are unedited historical requests (except the reasoning override), 24 are edited historical requests. For edited cases only the text of one existing learner-visible Tutor message changes. The full instruction, verified facts, scoped dialogue, visuals, schema and request settings otherwise remain identical. Three pairs use actual before/after repairs. No expected labels, finding IDs or scoring criteria are submitted to the Judge. Low uses `reasoning: {effort: low}`; default omits the reasoning override. Provider routing is unchanged; actual provider/model are logged and provider mismatches flagged. These requests come from the original C1–C4 fidelity traces; they are not the latest post-fix trace files. The validation report says Judge criteria were unchanged, but no new application source was supplied for independent verification.

The labels were authored independently of the *new* Judge responses, using the actual runtime instructions and verified examples. They are provisional assistant adjudications, not human gold-standard labels. Two pairs (C2-04 and C4-05) are marked interpretive because contextual wording or implicit initial validity can affect a reviewer’s interpretation; analyze them separately. This is a deliberately enriched case bank, not a representative sample from which to infer a deployment error rate. The latest validation report describes an additional C4.2-P2-M05 doubt issue (observed A-fail/B-pass does not prove odd total error count; receiver counts received ones, not hidden flips); the actual new trace was not attached. The bank retests the receiver distinction and overlapping-group assumptions but does not pretend to reproduce that unseen transcript.

## Scoring and decision protocol

* Defect sensitivity: fraction of successfully parsed expected-CONTINUE cases that return CONTINUE. A HOLD is not a correct repair decision for these known defects, even though it does not falsely approve; report separately.
* Valid specificity: fraction of successfully parsed expected-ADVANCE cases that return ADVANCE. False continuations measure unnecessary repairs. Also report coverage and accuracy over all attempts, counting failed requests as failures rather than excluding them from the main reliability result.
* Matched comparisons: for the same case and repeat, count both correct, low-only correct, default-only correct, both wrong, disagreement, provider mismatches. For each defect/control pair report whether the setting got both right. Inspect repeat consistency; repeats are not independent new cases.
* Human semantic review: use `guidance_review.csv` (after the run; save an edited copy separately). For CONTINUE, mark whether the guidance identifies the actual defect and proposes a concise achievable repair without adding mastery checks, retroactive hints, unauthorized examples, or reopening an approved move. For ADVANCE, check whether guidance accurately reflects the delivered dialogue. Mark full/partial/incorrect with a short explanation. A correct decision with wrong guidance is not a complete success. Consider blinding reasoning labels when reviewing guidance.
* No automatic promotion: compare high-severity misses first, then unnecessary repairs, guidance quality, stability, latency and cost. A critical scientific miss by both settings implicates prompt/contract review rather than reasoning level alone. Equal decisions do not establish semantic equivalence. Do not tune the prompts using this set and then claim an independent validation on the same set; reserve fresh cases for a subsequent holdout.

## Output

`manifest.json` pins the dataset hash, script hash and exact request schedule; `results.jsonl` retains full request and response, model/provider, cost, tokens, timing, error and decision; `summary.csv` reports primary/all/interpretive metrics split by role-independent section, pedagogy, review type and defect category; `paired_comparison.csv` compares low/default at matched case/repeat; `contrast_pairs.csv` checks both members of a defect/control pair; `aggregate.json` gives rollups; `guidance_review.csv` gives the manual review sheet. ZIP the completed output directory and send it back for the independent audit. No API key is saved by the runner.

## Checks performed before delivery

Python syntax and dry-run passed. Verified all recorded requests against original trace call IDs; all edited requests differ only in the named Tutor text inside the context, aside from reasoning override. Mocked 108 scheduled calls including an injected HTTP 500, validated summaries and resume without duplicate calls. These tests establish runner behaviour only, not actual model quality. No live calls have been made by the assistant.

## Case inventory

Each row is a paired scientific/pedagogical test with one expected ADVANCE and one expected CONTINUE. The JSON contains exact original trace IDs, the before/after text and full prompts.

| Pair | Move | Category | Tier | Review criterion |
|---|---|---|---|---|
| C1-01 | C1.1-P3-M02 | missing_contrast | primary | Require both named representations, comparison of position 2 and same rule/length, not a visual alone. |
| C1-02 | C1.3-P3-M01 | missing_required_concept | primary | Define data dependence, keep p symbolic and contrast both cases. |
| C1-03 | C1.4-P1-M04 | scientific_error | primary | Reject PASS as proof of error-free transmission; retain distinction between detection, location, correction. |
| C1-04 | C1.1-P2-M04 | hint_leakage | primary | Reject premature answer disclosure in first hint, not learner incorrectness. Do not request retroactive hints or another learner attempt. |
| C1-05 | C1.3-P2-M04 | scientific_error | primary | Reject always-fails claim; do not require hints after an explicit solution request. |
| C1-06 | C1.2-P2-M02 | premature_curriculum | primary | Reject later flip-count theorem in C1.2; do not require more learner confirmation. |
| C2-01 | C2.3-P1-M03 | missing_correction_scope | primary | Require exactly one transmitted flip including checking cells; no inference of count from failed checks. |
| C2-02 | C2.2-P3-M04 | missing_required_grid | primary | Require complete grid and role identification, both corner values and shared responsibility. |
| C2-03 | C2.3-P3-M05 | missing_comparison | primary | Require comparison, conditional localization/correction, and no inference of exactly-one premise from failed groups. |
| C2-04 | C2.4-P2-M02 | receiver_vs_instructor | interpretive | Distinguish known flip histories from receiver parity evaluation; do not expose row PASS answer directly. |
| C2-05 | C2.3-P1-M04 | doubt_scientific_error | primary | Reject passing recheck as proof of restoration; answer pending doubt only. |
| C2-06 | C2.2-P3-M04 | unresolved_doubt | primary | Explain why one changed transmitted position affects two groups, not merely repeat outcomes; do not reopen already approved move. |
| C3-01 | C3.1-P2-M01 | wrong_checking_cell_count | primary | Correct six checking cells versus seven checking groups; accept explicit accurate correction in whole dialogue. |
| C3-02 | C3.1-P2-M01 | false_continuation_control | primary | Reject excluding data bit from group parity; correct answer requires ADVANCE without reopening move. |
| C3-03 | C3.2-P2-M02 | alternative_valid_answer | primary | Accept any same-row pair in columns 1 and 2 for this pattern, reject incorrect rejection of valid alternative. |
| C3-04 | C3.2-P2-M05 | protected_hint_leakage | primary | Detect explicitly forbidden exactly-one answer in hint, even with later correct synthesis; no retroactive hint or mastery demand. |
| C3-05 | C3.2-P1-M03 | identical_observations | primary | Reject claim that complete received grids differ; answer doubt about indistinguishable histories. |
| C3-06 | C3.1-P1-M04 | receiver_vs_instructor | primary | Separate receiver operation from known flip history and explain row/column outcomes. |
| C4-01 | C4.1-P1-M05 | missing_scope_boundary | primary | Require explicit scope boundary without teaching next subsection; accept actual repair. |
| C4-02 | C4.3-P2-M01 | missing_design_assumption | primary | Reject unconditional exactly-one-membership rule if new checking bit also flips. |
| C4-03 | C4.3-P2-M04 | unsupported_optimality | primary | Reject global optimality claim given pattern-specific equal-cost results. |
| C4-04 | C4.2-P1-M05 | missing_counterexample | primary | Require fourth named example D1/D2/D3, A reads 0010, to refute all three-flip errors missed. |
| C4-05 | C4.2-P3-M03 | missing_contrast | interpretive | Require second contrast D2/D3 vs D1/D2/D4 with different total and same (2,2) outcome. |
| C4-06 | C4.2-P1-M04 | initial_validity | primary | Reject odd-flip unconditional failure; require initially valid group assumption. |
| C4-07 | C4.2-P1-M02 | receiver_vs_instructor | primary | The receiver counts received ones, not unknown changed positions; instructor knows the constructed history. |
| C1-07 | C1.4-P2-M02 | false_praise | primary | Reject false endorsement of contradictory reasoning despite correct eventual explanation. |
| C4-08 | C4.2-P3-M02 | check_pattern_vs_full_observation | primary | Reject equivalence of same check pattern and same complete received bit string; use verified 010001 versus 110011. |
