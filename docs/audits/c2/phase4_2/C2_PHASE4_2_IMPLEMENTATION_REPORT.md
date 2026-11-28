# C2 Phase 4.2 — Implementation Report

**Status: IMPLEMENTATION-COMPLETE for the seven workstreams, with the limits listed in §6. Not committed, not staged, not pushed. V3 and the original bank remain active; V4 and C2_BANK_V2 are inactive; Phase 5 not started.**
Baseline: branch `integration/c1-master-console`, HEAD `224e86a` (worktree `ekagra-c1-console`; the session's starting directory was a different, mid-merge worktree — see `C2_PHASE4_2_BASELINE.md`).

## 1. Workstreams
| | Outcome | Report |
|---|---|---|
| A. Hints | The two approved wordings applied exactly; the other 32 derived and 10 authored levels unchanged; 44 levels, P1/P3 unaffected; all hint/isolation tests pass | `C2_V4_HINT_FINAL_APPROVAL.md` |
| B. C2-029 | Audited all 60 moves (Tutor facts, Judge facts, full prompts, both stages), incl. C2.2/C2.3 P3. One new defect found and fixed **in V4 only**: C2.3-P2-M02 received the changed cell R2C3 (M03's answer) after the learner's reply. C2.2 and C2.3 P3: no contamination. Three non-contamination observations (O-1…O-3) left unchanged for the owner. **Closed for contamination.** | `C2_029_CROSS_MOVE_AUDIT.md` |
| C. C2_BANK_V2 | V2 validator, explicit versioned loading (hash-pinned, no default, no fallback), identity metadata, MCQ3 grid rendering. Inactive. | `C2_BANK_V2_VALIDATION_REPORT.md` |
| D. Verification | All 3 sets / 9 MCQs recomputed independently: 0 failures; SUB1 byte-identical | same + `evidence/bank_v2_verification.md` |
| E. Browser | 26 real-Chrome tests, 6 viewport/theme variants, 36 screenshots; **component-level, not a live session** | `C2_BROWSER_VALIDATION_REPORT.md` |
| F. Regression | 2126 passed / 12 skipped / 10 xfailed / 0 failed with PostgreSQL; 8 e2e passed; SHA-256 comparison clean | `C2_REGRESSION_AND_INTEGRITY_REPORT.md`, `C2_PHASE4_2_TEST_REPORT.md` |
| G. Protocol | 2×2 teaching-version × bank-version design, measures, comparability rules; no sample sizes | `C2_PILOT_CALIBRATION_PROTOCOL.md` |

## 2. Files changed (tracked, previously clean) 
`src/solo_harness/runtime/fixed_assessment.py` (validator, registry, loader, metadata), `templates/partials/session_main.html` (1 line: option-grid branch), `templates/partials/session/assessment_styles.html` (+4 lines CSS).
## 3. Files changed (Phase 4/4.1 untracked or modified work)
`studies/controlled_c2_contracts_v4.json` (rebuilt), `tools/research/build_c2_contract_v4.py` (two wordings), `runtime/controlled_unified_prompts.py` (V4-gated `EXACT_FIELDS`), `tests/test_c2_assessment_bank_v2_candidate.py` (one assertion superseded).
## 4. Files created
Tests: `test_c2_phase42_hints_and_cases.py`, `test_c2_phase42_assessment_bank.py`, `test_c2_phase42_browser.py`. Tools: `audit_c2_cross_move_facts.py`, `verify_c2_bank_v2.py`, `capture_c2_phase42_screens.py`. Docs: `docs/audits/c2/phase4_2/` (8 deliverables + `C2_PHASE4_2_BASELINE.md` + `evidence/`: checksums before/after, protected diff, audit tables, bank verification, hint-approval builder, 36 screenshots).
**Not touched:** the four protected files, V2, V3, the original bank, the candidate file, scoring/progression, Master Console, any database (except the disposable one), Docker.

## 5. Architectural decisions
1. Bank identity is its own axis: `C2_BANK_V1` (label I assigned to the original, which has no version field) / `C2_BANK_V2`; default `C2_BANK_V1`; unknown → error; no fallback; no contract parameter.
2. Selector = `blueprint["assessment_bank_version"]`; nothing sets it, so normal sessions cannot reach V2. An operator switch would touch protected `config.py`/`web.py` — deliberately not done.
3. The candidate is read from the package at freeze and **SHA-256-pinned**, not embedded in the compiled study (that would change study identity). The frozen attempt carries a full copy plus the hash.
4. Identity fields are written for C2 on new attempts only; older attempts carry none (= original bank).
5. C2-029 fix is a single field-level trim keyed on `(subsection, pedagogy, move)`, enabled by the existing V4 policy flag — not a change to the selection architecture.

## 6. Unresolved issues and limits
- **No live-session browser evidence** for V4 or V2-bank (V4 can't be bound without activation; the e2e harness is C1-only).
- Observations O-1 (P3 compare moves' facts omit displayed values), O-3 (C2.3-M01 `condition` names the method early) await an owner decision.
- The candidate file's `status` string is stale ("not loadable"); not edited because it is hash-pinned.
- No operator-facing selector for contract or bank version (needed before any pilot).
- Tests ran on Python 3.11 (3.12 unavailable).
- Hint quality, bank difficulty, distractor behaviour, Judge calibration and any learning effect remain **[U]**; Phase 4 items C2-005, C2-013, C2-010 (partly), C2-015 still open.
- C2.3.O05 excluded; C2.2.O06 an implicit evidence gap; candidate coverage 11/23; MCQ3 is recognition not free construction.

## 7. Final activation status
Active C2 contract: **V3**. Active/default assessment bank: **original** (`43c73759…`). **V4 inactive. C2_BANK_V2 inactive.** Disposable PostgreSQL removed.
