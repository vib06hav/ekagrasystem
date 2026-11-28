# C2 Phase 4.3 — Implementation Report

**Status: IMPLEMENTATION-COMPLETE for the ten objectives, with the limits in §6.** Technical capability only: the system can select, pin, audit and run all four configurations in an isolated test environment. **That is not experimental authorization.** Nothing committed, staged or pushed. Worktree `ekagra-c1-console`, branch `integration/c1-master-console`, HEAD `224e86a`.
**Labels used across the reports:** [T] automated test · [H] HTTP-level test · [B] real browser · [S] deterministic stub provider · [J] judgement · [N] not verified (real model / real learners).

## 1. Summary
| Workstream | Outcome |
|---|---|
| A. O-3 | Fixed in **V4 only**: C2.3-M01's facts keep "Exactly one transmitted cell has flipped" and no longer carry the row/column intersection method (taught at M03). New V4 file hash `e3ee2cb8…2b18e`, canonical `73bcfa39…b0d32`. V2/V3 byte-identical. → `C2_O3_SEQUENCE_CORRECTION.md` |
| B. Teaching selector | explicit hash-pinned registry (V3 default, V4 experimental), validation, no fallback, `ACTIVE_CONTRACT_ID` untouched → `C2_TEACHING_VERSION_SELECTOR_REPORT.md` |
| C. Bank selector | registry (original default, C2_BANK_V2), reuses Phase 4.2 loader; frozen identity + configuration id; independent of the contract → `C2_ASSESSMENT_VERSION_SELECTOR_REPORT.md` |
| D. Operator interface and authorization | independent teaching/bank radio groups in the Master Console with a text summary and DEFAULT/EXPERIMENTAL/locked/UNAVAILABLE wording; server-side gates on both operator channels; new setting `enable_research_version_selection` (default off); hash-chained audit log (fail closed) → selector reports, `C2_SECURITY_AND_FAILURE_TEST_REPORT.md` |
| E. Pinning | `Session.runtime_config_snapshot["research_selection"]` written before commit; enforced at first use of each row; eager rebinding; never re-pinnable → `C2_SESSION_PINNING_AND_METADATA_REPORT.md` |
| F. Four configurations | A–D proven at engine level (20 moves each, global default flipped, reload, second attempt) and live → `C2_FOUR_CONFIGURATION_VALIDATION.md` |
| G. Live browser | 34 live tests, real app + Chrome + stub, six viewport/theme variants → `C2_LIVE_SESSION_BROWSER_REPORT.md` |
| H. Security/failure | all 18 scenarios tested at the server → security report |
| I. Regression | 2230 passed / 12 skipped / 10 xfailed / 0 failed; 8 + 34 e2e passed; checksums clean → `C2_PHASE4_3_REGRESSION_REPORT.md`, `C2_PHASE4_3_TEST_REPORT.md` |
| J. Protocol | 2×2 retained; allocation, missing-data, outcome hierarchy, comparability warnings → `C2_PILOT_PROTOCOL_REVISION.md` |

## 2. Files changed (previously existing)
Authorized narrow edits: `src/solo_harness/config.py` (+6: one setting with comment), `src/solo_harness/web.py` (+229/−5: selector context, launch parsing, internal-route headers, error mapping, "pinned configuration" on the console page).
Other: `runtime/controlled_executor.py` (pin consultation in `pin_to_session_version`), `runtime/ai.py` (freeze uses the pinned bank), `runtime/master_console.py` (optional `selection` arguments), `runtime/controlled_unified_prompts.py` (O-3), `templates/internal/master.html`, `static/css/master_console.css`, `tools/research/build_c2_contract_v4.py`, `studies/controlled_c2_contracts_v4.json` (rebuilt), and three Phase 4.1/4.2 tests updated for the declared O-3 difference.
**Not touched:** `engine.py`, `session.html`, V2, V3, the original `C2.json`, the candidate bank, scoring/pass threshold/progression, the 60-move structure, the participant routes.
## 3. Files created
`runtime/research_versions.py`; tests `test_c2_phase43_{o3_sequence,selector,sessions,security}.py` and `tests/e2e_c2/` (conftest, `c2_support/stub_c2.py`, `test_live_sessions.py`); `docs/audits/c2/phase4_3/` (12 reports + `evidence/`: before/after checksums, config/web baseline diff, 33 screenshots).

## 4. Key decisions
1. **Pin location:** the existing `runtime_config_snapshot` JSON — no migration, no engine change. Enforcement is in `pin_to_session_version` (already the per-row binding hook) and the freeze path.
2. **Registry, not conditionals:** one table per factor with pinned file/canonical hashes; no path or id from a request becomes a file name.
3. **Fail closed, never fall back:** an invalid explicit selection is an error; defaults keep working.
4. **Ordinary participants are not pinned** and their routes are unchanged (scope and regression risk); they keep V3 and the original bank by the existing mechanism.
5. **Operator identity = channel + credential fingerprint,** because the application has no individual accounts; stated in the audit record itself.
6. **Selector lives in the existing development-only Master Console** and the existing token-protected internal API; no production UI was built.

## 5. Findings from this phase
- The live run exposed that the engine pre-creates C2 rows bound to the global default → fixed by eager rebinding at pin time; rows created later (a second attempt's) are rebound at first use (**L-1**).
- O-3 could not be seen by the Phase 4.2 token audit because the leaked sentence carries no case token; it was found by reading facts, not tokens. Other "method-before-teaching" sentences elsewhere (if any) would likewise be invisible to that audit [N].

## 6. Unresolved issues and limits
1. **No real-model validation.** Tutor/Judge behaviour, hint faithfulness, tutoring quality, SUB1 grading agreement: unknown. Needs real-model dry runs, then real learners.
2. **No individual operator authentication;** audit file is tamper-evident, not tamper-proof; selector UI is development-only; production would use the internal API.
3. **L-1:** unused, later-created rows show the global contract until first use.
4. **Python 3.12 not available;** everything ran on 3.11.
5. Not covered: complete live walks of all moves × configurations, other browsers, touch/screen readers, concurrency.
6. Still open from earlier phases: O-1 (P3 compare moves' facts omit displayed values), C2-013 Judge calibration, C2-005, C2-010 (partly), C2-015; the stale `status` string in the candidate bank file.
7. Ordinary-session pinning, and a decision on who may authorize real-learner use, are not implemented/made.

## 7. Final activation status (non-negotiable conditions)
- V3 remains the normal active teaching contract; the original bank remains the normal active/default bank.
- V4 and C2_BANK_V2 remain experimental and **inactive for normal learners**; they are reachable only in an explicitly authorized, isolated environment (development environment + selector setting, or token + setting).
- No real learner pilot, no real participant data, no real AI-provider call, no Phase 5.
- Nothing committed, staged or pushed.
**Technical capability** (this phase) and **experimental authorization** (an owner decision with real learners) are separate milestones; successful tests here are not approval to activate anything.
