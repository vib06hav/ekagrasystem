# Real-Model Rehearsal — Preflight Checklist (Objective D)

**Status: ready to use. Not executed against any real server by me.** Every item below says **who/what can verify it**. Tools: `tools/research/c2_rehearsal_preflight.py` (this phase), `tests/e2e_c2/test_rehearsal_canary.py` (proof that the method works), `tools/research/c2_rehearsal_report.py`.

## Principle
**A configuration file, a shell variable or a code default is not evidence of what a live session did.** The only evidence is the **export of the session itself**: every Tutor call records the mode it ran in (`validation_mode`), the contract it used, and the session's pinned identity. A rehearsal session counts only if its export passes `audit-export`.

## Known traps this checklist exists to catch  [SRC/AUTO]
| Trap | Consequence | Catch |
|---|---|---|
| Variable **unset** | code default is **enforce** → Tutor replies can be corrected or held during an "observe" rehearsal | check 1 + export audit ("every call ran in mode 'observe'") |
| Variable **mistyped** (`observed`, `observe ` with other text) | validation is silently **off** → no record, no evidence | check 1 flags an unrecognised value as FAIL; export audit flags "no tutor_claim_validation section" |
| Variable set in **your shell** but the **server was started elsewhere** (service manager, container, another terminal) | session runs in a different mode | only the export proves it; static check cannot see a running server |
| Server runs the **Docker 18090 image** | pre-Phase-2 build: no validator, no `c2_grid`, no V3/V4 files | canary export must show `validator_version`; never use 18090 |
| Research selection **disabled** / wrong configuration | session unpinned or on defaults (A) | export audit `pinned`, `configuration_id` |
| Pinned config differs from the one you meant | wrong arm rehearsed | `--expect-config`, `--expect-teaching`, `--expect-bank` |
| Provider is the **real** one during the canary | spends budget while proving the mode | R0 must use the scripted stub |

## Checklist
### A. Machine-verified (run in the same environment that starts the server)
```
PYTHONPATH=src python tools/research/c2_rehearsal_preflight.py static --expect-mode observe
```
| # | Check | Pass condition |
|---|---|---|
| 1 | Effective validation mode in this environment | `observe`, source `environment` (not `code_default`, not `environment_unrecognised`) |
| 2 | Validator version printed | matches the build you intend (`ekagra.tutor_claims.v1`) |
| 3 | Teaching contracts V2/V3/V4 identity | file + canonical hashes match the pins |
| 4 | Assessment banks (original, C2_BANK_V2) identity | file hashes match the pins |
| 5 | Default teaching contract | V3 |
| 6 | Default assessment bank | original bank |
| 7 | Research version selection default in code | OFF |
| 8 | Configuration table | A=V3+orig, B=V3+V2bank, C=V4+orig, D=V4+V2bank |
(Verified by me in this environment: unset → check 1 FAILs for an observe expectation; `observe` → all pass; `observed` → check 1 FAILs. [AUTO: `tests/test_c2_phase47_tools.py`])

### B. Export-verified (the decisive evidence) — **R0 canary, zero cost**
1. Start the server **the way you will start it for the rehearsal**, but with the provider base URL pointing at the scripted stub (`tools/research/c2_scripted_tutor_stub.py`, dummy key) — so the canary costs nothing. (An isolated reference harness exists: `tools/research/run_scripted_walkthrough_server.py`; for your real server follow the same pattern.)
2. Launch one session for the configuration you intend (master console), play 2–3 turns, export it (existing export command/endpoint).
3. ```
   PYTHONPATH=src python tools/research/c2_rehearsal_preflight.py audit-export --export <file.json> --expect-mode observe --expect-config <A|B|C|D> --expect-teaching <V3|V4> --expect-bank <C2_BANK_V1|C2_BANK_V2> --out canary_audit.json
   ```
| # | Check | Pass condition |
|---|---|---|
| 9 | Export has a `tutor_claim_validation` section | present |
| 10 | Every C2 Tutor call has a validation record | none uncovered |
| 11 | Every call ran in mode `observe` | only `observe` |
| 12 | Observe never corrected, held or withheld | 0 violations (`OBSERVE_ONLY`, 0 corrections, no hold) |
| 13 | No row counts as a learner outcome | all `counts_as_learner_outcome: false` |
| 14 | Session pinned to the intended configuration; teaching version; bank | equal to expectation |
| 15 | Validation used the pinned contract on every call | 0 mismatches |
| 16 | Single validator version | exactly one |
**Do not point the server at the real provider until the canary audit exits 0.** Then repeat the same `audit-export` on the **first real session** before continuing (the mode of a real session is checked on the real session).
[AUTO proof: `test_server_started_in_observe_mode_is_proven_by_the_export_of_its_own_session` and `test_server_started_without_the_variable_is_enforce_and_the_audit_refuses_it…` — real server process, real browser, scripted Tutor.]

### C. Manual attestations (this tool cannot verify; initial each) [OWNER]
| # | Item | Initials/date |
|---|---|---|
| 17 | The server process was started with the environment checked in A, in the place it actually runs | |
| 18 | The server is **not** the Docker 18090 service and runs the build of the worktree under test | |
| 19 | Research version selection is enabled **only** in the rehearsal environment; no normal-learner environment has it enabled | |
| 20 | **Enforce is not enabled** in any normal-learner environment (and `observe`/`enforce` choice for them is a separate decision) | |
| 21 | **No real learner data**: only the scripted persona text from `materials/rehearsal_persona_bank.csv`; no names, no emails, no physiological data | |
| 22 | Provider, model, credential source, **max requests** and **spend cap** (provider-side) are written in the run record — chosen by the owner (REAL_MODEL_REHEARSAL_PROTOCOL.md §2) | |
| 23 | The disposable/rehearsal database is not the production database; exports are stored as sensitive artefacts | |
| 24 | A stop procedure exists (who stops, how, at what count) | |

### D. After every rehearsal session
`audit-export` again with the same expectations; any FAIL → discard that session from the analysis and record why. Then `c2_rehearsal_report.py` and the human review (protocol §7).

## What this checklist cannot prove
That a long-running server was not restarted with a different environment *between* sessions (hence the per-session audit), that the provider is the one you intended (check provider-side logs yourself), or that no budget was used beyond what you capped.
