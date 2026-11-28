# Phase 4.6 — Final Report

Branch `integration/c1-master-console`, HEAD `224e86a` (unchanged; nothing staged/committed/stashed; 2 pre-existing stashes intact). Labels: [AUTO] automated test · [SRC] source inspection · [INF] inferred · [HUMAN] needs human review · [MODEL] needs real-model testing · [LEARNER] needs learner evidence.

## Completed
| Objective | Result | Document |
|---|---|---|
| A. Offline claim-extraction evaluation | 150 hand-labelled cases (120 main + 30 hold-out), independent labels; precision/recall/FPR/FNR, confusion matrix, extraction-vs-validation split [AUTO] | RUNTIME_CLAIM_VALIDATION_METRICS.md |
| B. Free-prose leakage | taxonomy + 40-case adversarial suite + 84-text authored sweep; narrow new rule `protected_answers` [AUTO] | FREE_PROSE_LEAKAGE_AUDIT.md |
| C. Export integration | additive `tutor_claim_validation` section; holds distinguishable and never learner outcomes [AUTO]; Phase 4.5 export claim corrected [SRC] | RESEARCH_EXPORT_INTEGRATION.md |
| D. Browser race | root cause identified by inspection; test-only fix; 5/5 isolated + full suite pass [SRC/AUTO] | BROWSER_RACE_INVESTIGATION.md |
| E. Review package | expert sheet (4 subsections, 60 moves), beginner protocol, blind hint sheet (44 levels/20 moves) + coordinator key; **none completed** [HUMAN] | EXPERT_CONTENT_REVIEW_PROTOCOL.md, BEGINNER_READABILITY_PROTOCOL.md, HINT_REVIEW_SHEET.md |
| F. Assessment alignment | read-only; banks differ materially; one gap, one memorisation risk [AUTO heuristic] | ASSESSMENT_ALIGNMENT_AUDIT.md |

## Key numbers (synthetic text; not real-model accuracy)
* Main set (tuned-on): P 100% · R 86.9% · FP 0 · FN 8 · extraction recall 81.8% · verdict accuracy given extracted 97.5%.
* Hold-out (not tuned): P 100% · R 92.9% (CI 0.69–0.99) · FP 0/16 legitimate · extraction recall 85.7% · verdict accuracy 100%.
* Before fixes: P 94.3% · R 82.0% · 3 false positives — fixed; one rule had been blocking authored hint wording.
* Leakage: 19/28 leaks blocked; 0/12 legitimate and 0/84 authored texts blocked; 0/10 withheld authored hints flagged.
* Authored-text sweep: 0/180 blocked (V2/V3/V4).

## Tests (disposable PostgreSQL 16, Alembic-migrated; removed afterwards)
| Command | Result |
|---|---|
| `EKAGRA_STAGE3_DATABASE_URL=… pytest tests --ignore=tests/e2e --ignore=tests/e2e_c2` | **2414 passed, 12 skipped, 10 xfailed, 0 failed** (4 m 15 s) |
| `pytest tests/e2e` (own process) | 8 passed |
| `pytest tests/e2e_c2` (own process) | 34 passed |
| Race test `…full_p3_section…` isolated ×5 | 5/5 passed |
Skips/xfails pre-existing. Phase 4.6 added ≈ 80 tests (`tests/test_c2_phase46_*.py`).

## Research integrity
V2, V3, V4, original bank, C2_BANK_V2: byte-identical (hashes in evidence/baseline_sha256.txt and re-checked). Defaults unchanged (V3 + original bank); V4/V2-bank inactive; selector disabled by default; no migration; no provider calls; no learner data; Docker 18090 untouched (still responding).

## Files
Created: `runtime/tutor_validation_export.py`; tools `c2_claim_eval.py`, `c2_claim_eval_set.py`, `c2_leakage_audit.py`, `c2_leakage_set.py`, `audit_c2_alignment_phase46.py`, `build_c2_review_package.py`, `render_phase46_metrics_md.py`; tests `test_c2_phase46_{claim_eval,leakage,tools,validation_export}.py`; `docs/audits/c2/phase4_6/*`.
Modified: `runtime/tutor_claims.py` (precision fixes, `protected_answers`), `research_export.py` (+6 lines, additive), `tests/e2e_c2/test_live_sessions.py` (race fix), Phase 4.5 reports (erratum). Deleted: none.

---
## Errata (added in Phase 4.7)
Several assessment statements in this report and in `ASSESSMENT_ALIGNMENT_AUDIT.md` were incorrect and are corrected in the errata at the end of that file: SUB1 is **not** identical across sets (only across banks per set, with one shared rubric); the V3-P2 "gap" for SUB1's top band was overstated; the P2 "Fallback-only" exposure concern misread the runtime; and example reuse in the original bank is broader than "one item" (Set A: all three MCQs). The Phase 4.6 conclusions about validation metrics, leakage and export are unaffected.
