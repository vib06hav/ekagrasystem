# C2 Phase 4.2 — Regression and Research-Integrity Report

## 1. Repository and environment
Work location: worktree `ekagra-c1-console`, branch `integration/c1-master-console`, HEAD `224e86a` (unchanged). The session's starting directory was a different worktree on `integration/c1-c3` (mid-merge, no V4 files); see `C2_PHASE4_2_BASELINE.md`. Nothing was committed, staged, pushed, merged, rebased, reset, stashed or cleaned; `git diff --cached` is empty; the two pre-existing stashes are untouched; no branch was switched.
Python 3.11 venv in the session scratchpad (no 3.12 available; project declares ≥ 3.12). Docker not rebuilt; the Docker service on port 18090 was not touched (still listening). No provider called (local scripted LLM / in-process stub only). No `.env`/`dev.env` read. No existing database migrated.

## 2. SHA-256 comparison (`evidence/baseline_sha256.txt` vs live files) [V]
Baseline taken before the first edit; compared with `shasum -c`: **every baseline entry matches except the four files this phase was meant to change.**
| Artefact | Baseline | Now | Result |
|---|---|---|---|
| `config.py`, `runtime/engine.py`, `templates/session.html`, `web.py` (protected) | in baseline list; combined 306-line diff sha `e4fb5a1c…` | identical; diff sha `e4fb5a1c…` | **unchanged** |
| V2 contract `controlled_c2_contracts.json` | `c174aee4…` | `c174aee4…` | unchanged |
| V3 contract `controlled_c2_contracts_v3.json` | `e16748d6…` (tracked, equal to HEAD blob; not in the first checksum run, added from HEAD) | `e16748d6…` | unchanged |
| Original bank `…/11_FIXED_ASSESSMENTS/C2.json` | `43c73759…` | `43c73759…` | unchanged |
| Candidate bank `c2_assessment_bank_v2_candidate.json` | `cd6a5ec5…` | `cd6a5ec5…` | unchanged (hash now also pinned in code) |
| Master Console files (`master_console.py`, CSS, `templates/internal/`, `Dockerfile.dev`, `compose.dev.yaml`, `dev.env.example`, `docs/MASTER_CONSOLE.md`, `tests/test_master_console.py`) | in baseline list | identical | unchanged |
| Other Phase 4/4.1 files (`c2_answer_isolation.py`, `controlled_c2_visuals.py`, `controlled_executor.py`) | in baseline list | identical | unchanged |
| `controlled_c2_contracts_v4.json` | `61af0187…` | `7a142c80…` | **changed on purpose** (two hint wordings, rebuilt by `build_c2_contract_v4.py`) |
| `tools/research/build_c2_contract_v4.py` | — | — | changed (the two wordings) |
| `runtime/controlled_unified_prompts.py` | — | — | changed (V4-gated `EXACT_FIELDS`, +15 lines) |
| `tests/test_c2_assessment_bank_v2_candidate.py` | — | — | changed (one assertion superseded, §4) |
Previously clean tracked files now modified: `runtime/fixed_assessment.py` (+170/−3), `templates/partials/session_main.html` (1 line), `templates/partials/session/assessment_styles.html` (+4). **No checksum was missing for a protected or research-critical file except the V3 contract in the first run, which is explained above** (it is tracked and unmodified, verified equal to HEAD, and not fabricated). `evidence/after_sha256.txt` holds the post-phase hashes.
V4 canonical `contract_sha256`: before `410761e4…` (as stated in the prompt) → after `d18b3a6e6250a38534bf5ef311c9ac1a62068273643a5aa699073842b2362d18`.

## 3. Behavioural invariants [V]
| Invariant | Evidence |
|---|---|
| Active C2 contract is V3 | `ACTIVE_CONTRACT_ID == {"C2": "EKAGRAAI_CONTROLLED_C2_V3"}` (test + live import) |
| Original bank is the only active/default bank | `resolve_bank_version("C2") == "C2_BANK_V1"`; compiled study holds only the v1 bank; no form selects V2 |
| V4 inactive, C2_BANK_V2 inactive | no code path selects either without an explicit contract binding / blueprint field; only `fixed_assessment.py` mentions the candidate file |
| V2/V3 prompts unchanged | existing 135-prompt digest, versioning (18), isolation (270), tutor/judge context (187) tests pass; `test_the_fix_is_scoped_to_one_move_in_v4_…` |
| P3 non-interactive | all P3 moves `compare`, no `Ask`, no hint ladder, no control in any P3 visual (real browser) |
| Scoring, pass rule, progression | no scoring/progression module touched; V2 bank's `scoring` is validated equal to the original's |
| 60-move structure; no new response opportunity | `test_the_ladder_does_not_change_the_response_opportunities_or_the_move_count` |

## 4. Intentional change to an existing test
Phase 4.1's `test_the_candidate_cannot_be_loaded_by_the_current_validator…` also asserted that no runtime module mentions the candidate file. Phase 4.2 wires explicit loading, so that line became: the **only** `.py` file under `src/solo_harness` that references it is `fixed_assessment.py`. The test still proves the v1 validator rejects the candidate.

## 5. Limits
Real model behaviour, real learners, a live V4 session and a live V2-bank session in a running app were not exercised (see the browser report). Python 3.11 rather than 3.12 was used. The first full run of the baseline (2008 passed) and the final run (2126 passed) were made with the same venv.
