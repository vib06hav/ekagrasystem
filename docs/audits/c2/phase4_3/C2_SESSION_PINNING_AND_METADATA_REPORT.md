# C2 Session Pinning and Metadata Report (Phase 4.3)

**Labels:** **[T]** automated test · **[B]** real browser (live app, deterministic stub) · **[J]** judgement · **[N]** not verified.

## 1. Where the pin lives and why
`Session.runtime_config_snapshot["research_selection"]` — an existing JSON column that the engine already uses for per-session switches, written **before the session is committed** by the operator channel that creates it. No migration, no new table. It is written once; re-pinning is refused (`SESSION_ALREADY_PINNED`).

## 2. The record (`ekagra.research_selection.v1`)
| Field | Content |
|---|---|
| `configuration_id`, `configuration_label` | `A`–`D`; e.g. `Teaching: V4 | Assessment: C2_BANK_V2` |
| `experimental` | boolean |
| `teaching` | `version`, `contract_id`, `contract_sha256` (full canonical), `file_sha256`, `status`, `selected_at` |
| `assessment` | `bank_version`, `schema_version`, `bank_sha256` (full), `selected_at` |
| `operator` | `channel`, `authentication`, `credential_fingerprint` (12 hex, never the credential) |
| `environment`, `pinned_at` | e.g. `development`; ISO timestamp |
| `pin_sha256` | digest of the record: any edit makes the pin invalid (`PIN_TAMPERED`) |
**Set id and snapshot fingerprint** are per attempt and live where the assessment is frozen: `frozen_metadata_snapshot.assessment_set_id`, `frozen_package_fingerprint`, plus `research_configuration_id`.
**Elsewhere:** the engine's per-row ledger (`instructional_state.controlled_executor.contract_id` / `contract_sha256`) — every C2 row of a pinned session; the Tutor trace (`pilot_contract_sha256`, full hash); a `RESEARCH_VERSIONS_PINNED` protocol event (hashes, bank identity, configuration letter); and, for experimental choices, the hash-chained audit file.

## 3. Behaviour
| Requirement | How it is met | Evidence |
|---|---|---|
| Tutor, Judge, visuals use the pinned contract | the bound row carries `contract_id`; prompts/visuals resolve it; the global default is deliberately flipped to the opposite version during the tests | [T] A–D, all 20 moves; [B] stub echoes the hash it received |
| Assessment uses the pinned bank snapshot | `blueprint_with_pinned_bank` + `check_frozen_matches_pin` | [T] [B] |
| Later configuration changes do not affect the session | the pin is per session; other launches create other sessions; `ACTIVE_CONTRACT_ID` is never changed | [T] [B] (launch of the opposite configuration in a second browser; the first session continues on its pinned contract) |
| Resume / reload | the pin and the bound rows persist; a fresh runtime object restores them | [T] reload with new `SessionRuntime`/`AIExecutionRuntime`; [B] page reload |
| Second assessment attempt | rows of the second attempt bind to the pinned contract; the second freeze carries the same bank identity | [T] (all four configurations); [B] (second attempt after a stub-judged failed attempt) |
| Unknown or damaged pin | explicit `SelectionError`: incomplete, tampered, unregistered version, wrong configuration letter, artifact changed on disk | [T] 7 mutations + artifact change |
| A row in progress under another version | `SESSION_PIN_MISMATCH`, never silently re-targeted | [T] |
| No session without its audit trail | pin, protocol event and audit write happen before the commit; a failure rolls the session back | [T] (rollback test, audit-write failure → 503, no session) |
| Historical sessions | a session without `research_selection` is read as "no pin": `session_pin` returns `None`, nothing is invented or rewritten; contract binding of old sessions is whatever their ledger already says (V2 for pre-versioning rows, V3 afterwards) and the bank is read from their frozen snapshot | [T] 3 snapshot shapes |
| Ordinary participants | **not pinned** by this feature: the participant route is untouched; they keep the existing per-section binding to the globally active contract (V3) and the original bank. This is a deliberate scope decision (changing every ordinary session's record was not requested and carries regression risk) | [T] existing suites unchanged |

## 4. Failure codes
`UNAUTHORIZED`, `UNKNOWN_TEACHING_VERSION`, `UNKNOWN_ASSESSMENT_BANK`, `TEACHING_ARTIFACT_MISSING`, `TEACHING_HASH_MISMATCH`, `TEACHING_SCHEMA_INVALID`, `BANK_ARTIFACT_MISSING`, `BANK_HASH_MISMATCH`, `BANK_SCHEMA_INVALID`, `AUDIT_WRITE_FAILED`, `SESSION_ALREADY_PINNED`, `SESSION_PIN_MISMATCH`, `PIN_INCOMPLETE`, `PIN_TAMPERED`, `PIN_MISMATCH`. HTTP mapping: 403 unauthorized, 503 audit failure, 422 the rest.

## 5. Audit log
`<research_data_dir>/research_selection_audit.jsonl`: one JSON line per event (`ACCEPTED`, `SESSION_PINNED`, `REJECTED`) with time, outcome, failure code/reason, requested versions, operator (channel + fingerprint), environment, session id (when known), configuration letter, contract/bank ids, schemas and full hashes. **Tamper-evident, not tamper-proof [J]:** each record carries the SHA-256 of the previous line, so an edit or deletion breaks the chain (`verify_audit_chain`); someone with write access to the directory could still delete the whole file or truncate the tail, so retention/off-host copies are an operational matter. Writes are exclusive-locked and fsynced. **Fail closed:** if the write fails an experimental selection is refused; default selections need no authorization and write no audit line. Rejected experimental attempts are audited best-effort (the request is refused either way).

## 6. Not verified [N]
Concurrency of many simultaneous experimental launches on one audit file beyond the file lock; behaviour on a PostgreSQL deployment where `Session` creation races (the live runs used one operator at a time).
