# C2 Phase 4.3 — Regression and Research-Integrity Report

## 1. Repository and environment
Worktree `ekagra-c1-console`, branch `integration/c1-master-console`, HEAD `224e86a` (unchanged). `git diff --cached` empty; the two pre-existing stashes untouched; no commit, stage, push, merge, rebase, reset, clean or branch switch. Python **3.11** (3.12 is not installed on this machine; **no 3.12 validation is claimed**). Docker not rebuilt; the existing service on port 18090 is still listening. No provider called (scripted LLM / local stub only). No `.env` read. No existing database migrated. The disposable PostgreSQL (127.0.0.1:54329) was created for this phase, migrated to head `0010_v051_conversation_judge` from a temp working directory with a minimal environment, used for the gated tests and the live/e2e runs, then stopped and deleted (port verified closed; two leftover app processes from runs I had killed were stopped).

## 2. Test results (exact commands in the test report)
| Run | Result |
|---|---|
| Full suite, PostgreSQL-gated tests enabled (`--ignore=tests/e2e --ignore=tests/e2e_c2`) | **2230 passed, 12 skipped, 10 xfailed, 0 failed** (Phase 4.2: 2126; 105 new tests collected, total +104) |
| Original e2e (`tests/e2e`, C1 flow, disposable PostgreSQL) | **8 passed** |
| New live-session suite (`tests/e2e_c2`, real app + Chrome + stub) | **34 passed** |
Skipped (12) and expected failures (10) are the same as Phase 4.2 (superseded C1 prompt-contract tests; intentional "only guided moves have a question stage"; strict xfails encoding V3's hint findings). **0 PostgreSQL skips. No unexpected failure in the final runs.** Intermediate failures during development (3 earlier tests that pinned C2.3-M01 as unchanged; a Master Console launch regression that I fixed; test-rig mistakes) are described in the test report.

## 3. SHA-256 comparison (`evidence/baseline_sha256.txt`, 83 files, vs the live tree)
**72 of 83 identical. The 11 that differ are exactly the intended changes:** `config.py`, `web.py` (authorized, narrow), `runtime/controlled_executor.py`, `runtime/controlled_unified_prompts.py`, `runtime/master_console.py`, `static/css/master_console.css`, `templates/internal/master.html`, `controlled_c2_contracts_v4.json` (O-3), `tools/research/build_c2_contract_v4.py` (O-3), and two Phase 4.2 tests updated for the one declared O-3 difference (`test_c2_hint_ladder.py`, `test_c2_phase42_hints_and_cases.py`).
| Artefact | Result |
|---|---|
| V2 `controlled_c2_contracts.json` `c174aee4…` | **unchanged** |
| V3 `controlled_c2_contracts_v3.json` `e16748d6…` | **unchanged** |
| Original bank `C2.json` `43c73759…` | **unchanged** |
| Candidate bank `c2_assessment_bank_v2_candidate.json` `cd6a5ec5…` | **unchanged** |
| `runtime/engine.py` (`f174e6de…`) and `templates/session.html` (combined diff `9fe03a13…`) | **unchanged** (still protected; no dependency required touching them) |
| `fixed_assessment.py` (Phase 4.2 file, in the baseline list) | **unchanged** in Phase 4.3 |
| `runtime/ai.py` | was a clean tracked file, so **not** in the 83-file baseline list; Phase 4.3 changed it (+8/−1 lines in the assessment-freeze path: it passes the session's pinned bank into the existing `construct_fixed_assessment`; `git diff` shows exactly that). No scoring, pass-threshold, randomization or progression code was edited |
| Master Console tests `tests/test_master_console.py` | **unchanged** (13 pass) |
| Pre-existing `config.py`/`web.py` changes | all 150 changed lines of the baseline diff are still present; one line was extended (the console's "latest session" dict gained a `configuration` key). Phase 4.3 added +6 lines (`config.py`) and +229/−5 (`web.py`; the 5 removed are the single-line rewrite above and the call arguments) |
| V4 file / canonical hash | `e3ee2cb8badb6d1681f2df73e077499654835e7e5560b87ff94902901242b18e` / `73bcfa398947b980fc4b709228b3eb26a232aa2c8047f52c3ce0c89b139b0d32` (changed only by the approved O-3 correction; pinned in the registry) |
`evidence/after_sha256.txt` holds the post-phase hashes. No baseline checksum was missing or fabricated.

## 4. Behavioural invariants
| Invariant | Evidence |
|---|---|
| `ACTIVE_CONTRACT_ID["C2"]` is V3 | asserted by tests after every selector operation and live import |
| Original bank is the default | `resolve_selection()` → A; `DEFAULT_BANK = C2_BANK_V1`; the compiled study holds only the original bank |
| V4 / V2-bank unavailable to normal learners | no participant route reads a selector field; the selector setting defaults off; the console is development-only; refusal tests |
| Scoring, pass threshold, progression, option shuffling | unchanged code; the V2 validator checks scoring equals the original; shuffle-correctness tests still pass |
| Move count 60; P3 non-interactive | structure tests; live P3 walks |
| Existing sessions cannot change versions | engine + HTTP + live tests |

## 5. Limits
Python 3.11 only. Real models, real learners, load/concurrency and cross-browser were not exercised. The deterministic stub proves plumbing, not tutoring.
