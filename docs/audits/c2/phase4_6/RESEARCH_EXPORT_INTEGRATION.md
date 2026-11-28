# Research Export Integration (Objective C)

Labels: **[AUTO]** automated test · **[SRC]** source inspection · **[INF]** inferred.

## Erratum to the Phase 4.5 report
Phase 4.5 stated that validation traces are not in the research export because `research_export.py` does not mention `instructional_trace` or `request_payload`. **That inference was wrong.** [SRC] `build_session_export` serialises every column of `messages` and `llm_calls` through a generic `_row()`, so `Message.instructional_trace["claim_validation"]` and `LLMCall.request_payload["claim_validation"]` were *already* exported — but only as opaque nested JSON, unstructured, with full response texts, and with no configuration identity attached. This phase adds a structured, additive view; it does not replace those columns. (The Phase 4.5 reports have been annotated.)

## Design  [SRC + AUTO]
New module `runtime/tutor_validation_export.py` (pure, read-only) + a 6-line hook in `research_export.build_session_export`:

* Adds `data["tutor_claim_validation"]` **only when at least one Tutor call of the session was claim-validated.** For every historical session (and any session run with validation `off`) the key is absent, so `data` — and therefore `data_sha256` — is **byte-identical** to before. [AUTO: `test_sessions_without_validation_export_exactly_as_before`]
* Self-versioned: `schema = "ekagra.tutor_claim_validation_export.v1"`. `EXPORT_SCHEMA_VERSION` stays `"1.5"` (an existing test pins it; a bump to 1.6 is an owner decision, OPEN_ISSUES #6).
* No database migration; no change to existing keys.

### Structure
```
tutor_claim_validation: {
  schema, configuration: {pinned, configuration_id, teaching_version, contract_id, contract_sha256,
                          assessment_bank_version, assessment_bank_sha256, pin_sha256},
  calls: [ { session_id, attempt_id, llm_call_id, message_id|null, move_id, response_mode,
             contract_id_used, pilot_contract_sha256, validation_mode, validator_version,
             outcome, final_disposition, technical_hold, final_response_delivered,
             delivered_attempt_index, correction_attempts, call_status, error_class,
             started_at, completed_at, validation_ms, counts_as_learner_outcome: false,
             attempts: [ {attempt_index, role: ORIGINAL|CORRECTION_n, response_sha256, decision, stage,
                          evidence_sha256, verdict_summary, claims:[{category, attribute, verdict, critical, blocking}] } ] } ],
  notes: [...] }
```
Rows are ordered by start time (attempt ordering inside each call by `attempt_index`).

### The five distinctions the brief required  [AUTO: `test_disposition_table`, `…corrected_turn…`, `…technical_hold…`, `…observe_mode…`]
| Need | Where |
|---|---|
| Original Tutor response | `attempts[0]`, `role = ORIGINAL`, with `response_sha256` |
| Corrected Tutor response | `attempts[n]`, `role = CORRECTION_n`; `final_disposition = DELIVERED_AFTER_CORRECTION` |
| Technical hold | `final_disposition = TECHNICAL_HOLD`, `technical_hold = true`, `final_response_delivered = false`, `message_id = null` |
| Delivered without correction | `final_disposition = DELIVERED_WITHOUT_CORRECTION` |
| Observe-only validation | `validation_mode = observe`, `final_disposition = OBSERVE_ONLY` (text is never altered or withheld in observe mode) |

A call that never reached validation (e.g. malformed output) is `NOT_VALIDATED`.

## Technical holds are never learner outcomes  [AUTO]
* Every row has `counts_as_learner_outcome: false` and a separate `technical_hold` flag.
* `test_technical_hold_is_exported_as_system_event_and_creates_no_learner_outcome` drives a real session into a validation hold at the first C2 move and asserts: no assessment response, judgment or PAAS record exists after the hold; the derived transition outcomes contain nothing about C2; the session did not advance phase; the held call has no `Message`.
* The hold is an `LLMCall` status (`TECHNICAL_HOLD` / `CLAIM_VALIDATION_FAILED`), a lifecycle already used by the word-cap path and not read by scoring/SOLO code. [SRC] I did not find any consumer that treats `LLMCall` status as learner evidence; I did not audit external analysis scripts (none in this repository) — analysts must filter on `counts_as_learner_outcome`.

## Identity preserved  [AUTO]
Configuration identity (A–D, teaching version/contract id+hash, assessment bank version+hash, pin hash) is copied from the session's `research_selection` pin; for an unpinned session it is `pinned: false` with nulls — never guessed from defaults. Per call, `contract_id_used` records the contract actually used for validation.

## Privacy / content  [AUTO]
The section contains no prompt text, no response text (only SHA-256), no provider request ids, headers or credentials (asserted in test). The *existing* `messages` and `llm_calls` sections still contain full texts, `request_body_text` and `provider_request_id`; I did not change or audit them (out of scope) and did not inspect secret values. [INF] If the owner wants an export without raw prompts, that is a separate design decision.

## Not done
No export CLI/UI change; no analysis notebook; real sessions not exported (none exist); PostgreSQL export of a validation session was exercised only through the SQLite harness plus the existing PostgreSQL regression run.
