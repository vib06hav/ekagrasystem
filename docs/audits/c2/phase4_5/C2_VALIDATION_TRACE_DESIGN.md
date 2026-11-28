# C2 Validation Trace Design (Workstream I)

Evidence class: **deterministic**. **No migration** — both stores are existing JSON columns.

## Where
* `LLMCall.request_payload["claim_validation"]` (full record): `mode`, `validator_version`, `attempts[]` (each: `attempt`, `response_text` (raw provider text), `response_sha256`, `decision`, `summary`, `claims[]` with category/attribute/subject/polarity/verdict/reason/evidence_refs, `blocking_claim_ids`, `evidence_sha256`, `stage`), `corrections`, `outcome`, `delivered_attempt`, `validation_ms`.
* `Message.instructional_trace["claim_validation"]` (summary): `mode`, `validator_version`, `outcome`, `corrections`, `delivered_attempt`, `raw_response_sha256`, `delivered_response_sha256`, `verdict_summary`, `evidence_sha256`, `stage`.

## Outcomes
`DELIVERED_ORIGINAL`, `DELIVERED_CORRECTED`, `OBSERVED_NOT_BLOCKED`, `REJECTED_AFTER_CORRECTION`, `REJECTED_READY_FLAG_CHANGED`, `VALIDATOR_ERROR`.

## Raw vs validated vs delivered
raw = `attempts[0].response_text`; validated = each attempt with its verdicts; delivered = `attempts[delivered_attempt]` (equals the `Message.content_text`); hashes in the message summary let analysts verify without the heavy record. Rejected turns keep the whole record on the held `LLMCall` and have no `Message`.

## Learner invisibility
`web.py` reads only `pilot_visual`, `pilot_move_id`, `subsection_id` from the trace; the new key is never rendered. A rejected turn shows the existing TECHNICAL_HOLD handling (`web.py` already branches on a held operation, used by the word-cap path); the learner is not shown validation vocabulary by this change.

## Research export
`research_export.py` was not modified and (verified by search) does not reference `instructional_trace` or `request_payload`, so the new keys are **not** in the current research export; they are queryable in the database. Adding them as export columns is an open decision for the research owner (not implemented, to keep protected research artifacts untouched).

---
## Erratum (added in Phase 4.6)
The statement above that the new trace keys are "**not** in the current research export" is **incorrect**. `research_export.build_session_export` serialises every column of `messages` and `llm_calls` generically (`_row`), so `Message.instructional_trace` and `LLMCall.request_payload` — and with them the `claim_validation` records — were already exported as opaque nested JSON. The real gap was a structured, configuration-aware view. Phase 4.6 adds one (`tutor_claim_validation`, additive); see `../phase4_6/RESEARCH_EXPORT_INTEGRATION.md`.
