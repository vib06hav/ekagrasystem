# C2 Phase 4.4 — Regression and Integrity Report

## 1. Environment
Worktree `ekagra-c1-console`, branch `integration/c1-master-console`, HEAD `224e86a` (unchanged); `git diff --cached` empty; two pre-existing stashes untouched; no commit/stage/push/merge/rebase/reset/clean/branch switch. Python **3.11** (3.12 not installed; no 3.12 claim). A disposable PostgreSQL (127.0.0.1:54329, scratchpad) migrated to head `0010` was used for the gated tests and the live suites, then stopped and deleted (port verified closed). Docker on 18090 untouched (still listening). **No external provider was called; no credential was read.**

## 2. Results (all after the final code change)
| Run | Result |
|---|---|
| Full suite, PostgreSQL-gated tests on (`--ignore=tests/e2e --ignore=tests/e2e_c2`) | **2280 passed, 12 skipped, 10 xfailed, 0 failed** (Phase 4.3: 2230; the four new test files collect 50 tests — L-1 7, O-1 8, judge-calibration tooling 27, dry-run tooling 8 — matching the +50) |
| Original e2e (`tests/e2e`) | **8 passed** |
| Live suite (`tests/e2e_c2`, real app + Chrome + stub) | **34 passed** (the stub echoes the NEW V4 hash `75765cdf…`, which also confirms the new V4 reaches a live Tutor prompt) |
Notes: (1) the two e2e directories cannot share one pytest process (Playwright sync API clash) — run separately, as in Phase 4.3; my first attempt to run them together produced 33 errors of that kind, not product failures. (2) Skipped (12) and xfailed (10) are the same as Phase 4.3. (3) Tests that pinned C2.3-M01/M04 facts and the V4 policy dict were updated for the declared V4-only corrections (O-1); no other test was changed.

## 3. SHA-256 comparison against the verified Phase 4.3 final list (`phase4_3/evidence/after_sha256.txt`, 74 files)
**65 identical, 9 changed — all intended:** `runtime/controlled_executor.py` (L-1 `before_insert` hook), `runtime/controlled_unified_prompts.py` (O-1 `DISPLAY_FACTS`), `runtime/research_versions.py` (V4 pins only), `studies/controlled_c2_contracts_v4.json` (O-1), `tools/research/build_c2_contract_v4.py` (O-1), and four tests updated for the declared differences (`test_c2_hint_ladder.py`, `test_c2_phase42_hints_and_cases.py`, `test_c2_phase43_o3_sequence.py`, `tests/e2e_c2/test_live_sessions.py` — the V4 hash prefix).
| Artefact | Result |
|---|---|
| V2 `controlled_c2_contracts.json` | **unchanged** |
| V3 `controlled_c2_contracts_v3.json` | **unchanged** |
| Original bank `C2.json` (`43c73759…`) | **unchanged** |
| Candidate bank (`cd6a5ec5…`) | **unchanged** |
| `config.py`, `web.py`, `engine.py`, `session.html` | **unchanged** (this phase did not touch them; `engine.py` + `session.html` combined diff `9fe03a13…` as before) |
| `fixed_assessment.py`, Master Console files (`master_console.py`, `master.html`, CSS, `tests/test_master_console.py`) | **unchanged** |
| V4 | new file `dfb9dc347cc99489fba81a2ef4fc10714c180d54f3f5126761cdd850697b8153`, canonical `75765cdffb847479b2ed619092dfc802e77d2a324773b7acaa43afdc5d5a2a53` (Phase 4.3: `e3ee2cb8…` / `73bcfa39…`); builder `--check` exits 0; the change is V4-only (O-1 display facts) |
No baseline hash was missing or fabricated. `evidence/after_sha256.txt` (84 files) records the post-phase state.

## 4. Behavioural invariants (tests, unchanged by this phase)
`ACTIVE_CONTRACT_ID["C2"]` is V3 (live import); original bank is the default; V4 and C2_BANK_V2 reachable only through the authorized selector; scoring, pass threshold, progression, option shuffling, the 60-move structure and P1/P2/P3 structure unchanged (no such code edited); P3: all 20 moves `compare`, no ladder, no `?` (tests and live walks); historical sessions: unpinned sessions untouched by the L-1 hook; V2/V3 prompts unchanged (existing digests/isolation/versioning tests pass).
## 5. Limits
Python 3.11 only; no real-model validation (none of these runs measure model behaviour); single-operator live runs; the real-provider `run` modes of the calibration and dry-run tools were exercised only against a local mock server.
