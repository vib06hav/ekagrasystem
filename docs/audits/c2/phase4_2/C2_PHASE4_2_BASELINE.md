# C2 Phase 4.2 — Baseline (recorded before implementation)

**Repository location.** The prompt names branch `integration/c1-master-console`, HEAD `224e86a`. That branch is checked out in the **sibling worktree** `../ekagra-c1-console`, not in the directory the session started in (`ekagrasystem`, which is on `integration/c1-c3` @ `eb85af1`, mid-merge with 5 unmerged files and none of the V4 work). All Phase 4.2 work was therefore done in `ekagra-c1-console`. No branch was switched.

| Check | Result |
|---|---|
| Branch / HEAD | `integration/c1-master-console` / `224e86a` |
| Staged | none (`git diff --cached` empty) |
| Stashes | two pre-existing, untouched |
| Protected four files (config, engine, session.html, web.py) | combined diff **306 lines**, sha256 of the diff in `evidence/protected_four_files_baseline.diff.sha256`; copy of the diff in `evidence/protected_four_files_baseline.diff` |
| Other modified tracked files (Phase 4/4.1) | `runtime/c2_answer_isolation.py`, `controlled_c2_visuals.py`, `controlled_executor.py`, `controlled_unified_prompts.py` |
| Untracked Phase 4/4.1 files | `controlled_c2_contracts_v4.json`, `c2_assessment_bank_v2_candidate.json`, 4 test files, 2 builders, `docs/audits/c2/phase4*` |
| Untracked Master Console files | `Dockerfile.dev`, `compose.dev.yaml`, `dev.env.example`, `docs/MASTER_CONSOLE.md`, `runtime/master_console.py`, `static/css/master_console.css`, `templates/internal/`, `tests/test_master_console.py` |
| Checksums | `evidence/baseline_sha256.txt` (54 files + V3 contract). Taken **before** the first edit. V2 `c174aee4…`, V3 `e16748d6…`, active bank `43c73759…`, V4 file `61af0187…`, candidate bank `cd6a5ec5…` — all equal to the Phase 4.1 report |
| Contract identity at baseline | canonical `contract_sha256`: V2 `11f96f6c…`, V3 `e81e7e6a…` |
| Active contract / bank | V3 / `studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json` |
| Environment | No Python 3.12 venv existed; a **Python 3.11.x** venv was built in the session scratchpad (the project declares `>=3.12`, no 3.12-only syntax was hit). Docker not touched; port 18090 not touched |
| Baseline test run (before any edit, no PostgreSQL) | **2008 passed, 36 skipped, 10 xfailed, 0 failed** (146 s). The Phase 4.1 figure 2032 passed / 12 skipped equals this once the 24 PostgreSQL-gated tests run |

**Honesty notes.** (1) The two hint-wording edits to `tools/research/build_c2_contract_v4.py` were made before this document was written; the checksum file and baseline test run precede them. (2) The prompt's V4 "contract hash `410761e4…`" is the canonical `contract_sha256` of V4 as of Phase 4.1; Phase 4.2 intentionally changes V4 (hint wording, C2-029 fix), so the V4 hash changes — see the implementation report. (3) The 306-line protected diff was recorded from the working tree; I cannot independently prove it equals the Phase 4.1 starting diff other than that its line count and the Phase 4.1 report agree.
