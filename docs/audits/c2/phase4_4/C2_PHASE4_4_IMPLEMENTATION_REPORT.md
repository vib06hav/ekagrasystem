# C2 Phase 4.4 — Implementation Report

**Status: PREPARATION COMPLETE — REAL-MODEL VALIDATION PENDING OWNER APPROVAL.** Nothing committed, staged or pushed. No provider call was made, no credential read. Worktree `ekagra-c1-console`, branch `integration/c1-master-console`, HEAD `224e86a`.
**Label set:** [T] automated test · [S] static audit · [M] deterministic mock · [J] judgement · [H] human review (none yet) · [R] real-model (none yet) · [L] real learners (none).

## 1. Workstreams
| | Outcome |
|---|---|
| A. L-1 | **Fixed.** Root cause: the engine creates rows without session context and `initial_state` binds to the global default. A `before_insert` hook on `SubsectionProgress` (in `controlled_executor`) now binds every new C2 row to its session's pinned contract at creation; damaged pins raise; unpinned/historical sessions untouched; no migration, `engine.py` untouched, no global change. 7 tests; defect reproduced without the hook → `C2_L1_SESSION_CONSISTENCY_REPORT.md` |
| B. O-1 | Investigated all P3 moves (and all 60 moves) display-vs-facts. Two **non-derivable** gaps fixed **V4-only**: C2.3-P3-M01 (received grid + changed cell) and C2.3-P1/P3-M04 (the reversed cell). Derivable gaps (C2.2-P3-M02/M04 contrast values etc.) deliberately left, and queued for the real-model test. V4 rebuilt: file `dfb9dc34…8153`, canonical `75765cdf…2a53` → `C2_O1_P3_CONTEXT_REPORT.md` |
| C. Judge calibration (C2-013) | Reference set of 41 synthetic responses with independently derived labels (single author; no inter-rater claim), offline prompts for all 41, analysis code, approval-gated runner; 27 tooling tests. **No real-model calibration run.** → `C2_JUDGE_CALIBRATION_REPORT.md` |
| D. Synthetic dry run | 6 learner profiles, 10 scenarios (all four configurations, P1/P2/P3), hand-written replies for 8 focus moves, recording/gating runner, automatic checks; all 10 run end to end with the **deterministic mock**. **No real-model run.** → `C2_SYNTHETIC_LEARNER_DESIGN.md`, `C2_SYNTHETIC_LEARNER_DRY_RUN_REPORT.md` |
| E. Hint audit | Static audit of 44 levels + a 44-row blind-review kit; **human review and real-model behaviour outstanding** → `C2_HINT_QUALITY_AND_LEAKAGE_REPORT.md` |
| F. Assessment audit | Both banks, read-only; structural comparison; construct/difficulty not established → `C2_ASSESSMENT_QUALITY_REPORT.md` |
| G. Analysis framework | contrasts, metric availability by evidence category → `C2_RESEARCH_ANALYSIS_REPORT.md` |
| H. Execution control | manifest: 900-call cap, ≤1.6M input / ≤0.3M output tokens, scope, retry/stop policy; approval template; **STOPPED at the gate** → `C2_PROVIDER_EXECUTION_MANIFEST.md` |
| I. Security/privacy | → `C2_SECURITY_AND_DATA_INTEGRITY_REPORT.md` |
| J. Regression | 2280 passed / 12 skipped / 10 xfailed / 0 failed; 8 + 34 e2e; checksums → `C2_PHASE4_4_REGRESSION_REPORT.md` |

## 2. Files changed (existing)
`runtime/controlled_executor.py` (+L-1 hook), `runtime/controlled_unified_prompts.py` (+O-1 `DISPLAY_FACTS`), `runtime/research_versions.py` (V4 pins), `tools/research/build_c2_contract_v4.py`, `studies/controlled_c2_contracts_v4.json` (rebuilt); tests updated for declared differences: `test_c2_hint_ladder.py`, `test_c2_phase42_hints_and_cases.py`, `test_c2_phase43_o3_sequence.py`, `tests/e2e_c2/test_live_sessions.py`.
**Not touched this phase:** `config.py`, `web.py`, `engine.py`, `session.html`, `fixed_assessment.py`, Master Console files, V2, V3, original bank, candidate bank, scoring/threshold/progression, Phase 4.1–4.3 reports.
## 3. Files created
Tests: `test_c2_phase44_{l1_consistency,o1_display_facts,judge_calibration_tooling,dry_run_tooling}.py`. Tools: `judge_calibration.py`, `synthetic_learners.py`, `synthetic_dry_run.py`, `audit_c2_display_vs_facts.py`, `audit_c2_hints.py`, `audit_c2_assessments.py`. Docs: `docs/audits/c2/phase4_4/` (14 reports + `evidence/`: reference set, 41 offline prompts, scenarios, O-1/hint/assessment audits, blind-review sheet and key, approval template, mock traces (10), before/after checksums).

## 4. Decisions
1. L-1 fixed at the point of row INSERT (not by editing the engine): central, covers future row creators, fails loudly on a damaged pin.
2. O-1: add only what the Tutor cannot derive; leave derivable values so the real run can show whether they matter. The correction is V4-only and hash-recorded.
3. Calibration labels derive from an explicit rubric transcription applied to component specifications, never from Judge output; rubric ambiguities are reported, not resolved by fiat.
4. SUB1 is blind to contract and bank, so Judge calibration is not a V3-vs-V4 comparison; that comparison is only meaningful for the Conversation Judge (observed in the dry run).
5. The real-model tools refuse by construction without an owner approval bound to the manifest hash; there is no flag to bypass the gate.

## 5. Remaining blockers / open items
Owner approval of the manifest (provider, model, credential-variable name, budget); human blind review of the 44 hints and of the 41 reference labels; the real-model runs; items from earlier phases still open (C2-005, C2-010 partly, C2-015, stale candidate `status` string, no individual operator authentication, development-only selector UI, Python 3.12 validation).
