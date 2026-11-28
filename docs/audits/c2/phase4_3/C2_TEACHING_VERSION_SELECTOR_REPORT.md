# C2 Teaching-Contract Selector Report (Phase 4.3)

**Labels:** **[T]** automated test · **[B]** real browser (live app, deterministic stub provider) · **[J]** judgement · **[N]** not verified.

## 1. Design
| Element | Implementation |
|---|---|
| Registry | `runtime/research_versions.py::TEACHING_VERSIONS` — an explicit table: `V3` (default, `experimental: false`) and `V4` (`experimental: true`). Each entry pins the contract id, the **file SHA-256**, the **canonical contract SHA-256** and the required `status` string. V2 is historical and **not selectable**. No path or version string from a request is ever turned into a file name: files come from the existing `controlled_executor.CONTRACT_FILES` map under one fixed directory |
| Validation (`verify_teaching`) | version known → artifact exists → file hash = pin → JSON parses and has the required keys, the expected `contract_id` and `status` → canonical hash = pin → the runtime's own `contract()` structural validation (60 moves, ids, content refs) |
| Failure | `SelectionError` with a stable code (`UNKNOWN_TEACHING_VERSION`, `TEACHING_ARTIFACT_MISSING`, `TEACHING_HASH_MISMATCH`, `TEACHING_SCHEMA_INVALID`, `UNAUTHORIZED`). **No fallback**: the caller gets an error, never V3 |
| Default | absent selection = V3 (`resolve_selection()` returns configuration A). `ACTIVE_CONTRACT_ID["C2"]` is **not** modified anywhere (a test asserts it after every operation) |
| Authorization | any V4 request needs `enable_research_version_selection` (new setting, default `False`) **and** the calling channel's own gate (below). Without both, the request is refused server-side with `UNAUTHORIZED` and audited |
| Binding at creation | the choice is written into the session's `runtime_config_snapshot["research_selection"]` before the session is committed (see the pinning report) |
| Enforcement at runtime | `controlled_executor.pin_to_session_version` (called at the first use of each subsection row) now consults the session's pin first: a pristine row is rebound to the pinned contract (and, at pin time, every pristine C2 row is rebound eagerly); a row **in progress** under another version raises `SESSION_PIN_MISMATCH`. Unpinned sessions keep the exact previous behaviour |
| Consumers | Tutor prompts, Judge prompts and the visual model already resolve the contract from the move's `contract_id` (carried from the bound row), so they follow the pin; the Tutor trace carries the full canonical hash (`pilot_contract_sha256`) |

## 2. Operator channels (existing architecture, nothing invented)
| Channel | Existing gate | Added for the selector |
|---|---|---|
| Master Console `/internal/master`, `/internal/master/launch` | exists only when `APP_ENV=development` (404 otherwise); CSRF token on the POST | two independent radio groups (teaching, bank) with a live text summary; options are shown as `DEFAULT`, `EXPERIMENTAL`, `locked: requires enable_research_version_selection` or `UNAVAILABLE: <code>` (always in words); fields `teaching_version`, `assessment_bank` |
| Internal API `POST /internal/v051/session` | shared-secret header `x-ekagra-internal-test-token` plus `enable_v051_internal_testing` (404 otherwise) | optional headers `x-ekagra-internal-teaching-version`, `x-ekagra-internal-assessment-bank`; absent headers = the route's previous behaviour (no pin) |
**Not available to learners:** no participant route reads any selector field (a source-level test asserts only the two operator routes and their helpers mention them; a learner POST creates nothing). **Limitation [J]:** the application has no individual operator accounts, so "operator identity" is the **channel plus a 12-hex fingerprint of the credential** (the per-browser console id or the shared token), with `authentication` stating how the channel was authorized (`development_environment_gate_with_csrf_no_individual_login` or `shared_secret_header`). If individual accountability is required, that needs a separate authentication feature; it was not invented here.

## 3. Evidence
| Claim | Evidence |
|---|---|
| Registry hashes equal the files and the runtime's own hash | [T] `test_registry_hashes_match_the_files_and_the_runtime` |
| Unknown / lower-case / full-id / V2 versions fail even for an authorized operator | [T] 7 cases |
| Missing artifact, changed file, wrong canonical hash, wrong identity/status all fail; V3 stays usable | [T] 4 tests |
| Unauthorized V4 refused (5 combinations), defaults need no authorization, setting defaults off | [T] |
| HTTP: selector off → 403 and **no session**; non-development → 404; forged CSRF → 403; malicious values → 422; invalid artifact → 422 while default launches still work | [T] `test_c2_phase43_security.py` |
| Pinned contract is what the engine, Tutor and Judge use, with the global default set to the OPPOSITE version during the run | [T] `test_configuration_teaches_with_its_pinned_contract_whatever_the_global_default_is` (A–D, 20 moves each) |
| Live: console selection → pinned session → Tutor message shows the pinned hash prefix, V4 gives hint level 1/2, V3 gives none; reload keeps it; launching another configuration does not change it | [B] `test_live_p2_…` (A–D) — see the live report for the run's results |
| Not verified | [N] real-model use of the pinned contract; any real-learner effect |

## 4. Files
`runtime/research_versions.py` (new), `runtime/controlled_executor.py` (+12 lines, pin consultation), `config.py` (+3 lines), `web.py` (selector context, launch parsing, internal-route headers, error mapping), `runtime/master_console.py`, `templates/internal/master.html`, `static/css/master_console.css`.
