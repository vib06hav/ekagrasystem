# C2 Response Gating Policy (Workstream F)

Evidence class: **deterministic** (implemented in `AIExecutionRuntime._enforce_claim_validation`, tested end-to-end with a deterministic fake provider through the real ORM runtime).

## Modes (`EKAGRA_TUTOR_CLAIM_VALIDATION`)
`enforce` (default for C2), `observe` (validate + trace, never block), `off`. Applies only to C2 Tutor MOVE/DOUBT replies; other sections and roles are untouched.

## Decision per attempt
1. Parse `V051TutorOutput`; if malformed, hand back untouched (existing INVALID_OUTPUT path).
2. Build evidence from the bound contract; extract; verify; decide.
3. **DELIVER** if no blocking claim (UNVERIFIABLE / non-critical UNSUPPORTED never block).
4. **CORRECT**: append one system message `[CLAIM_VALIDATION_FEEDBACK]` to the *same* pinned request and re-ask. Feedback names only the failing statements and generic reasons; it never states a protected value. Max `MAX_CORRECTION_ATTEMPTS = 2`.
5. Re-validate every corrected reply. If `ready_for_judge` changes between attempts → reject (a correction may not change the Tutor's completion decision).
6. **REJECT** after the bound: `ClaimValidationRejected` → `LLMCall.status = TECHNICAL_HOLD`, `error_class = CLAIM_VALIDATION_FAILED`. No `Message` is created, so nothing reaches the learner and progression state is unchanged (the existing manual-retry/staff path applies).

## Preservation / no silent modification
Every attempt's full text, SHA-256, claims, verdicts and evidence digest are stored in `LLMCall.request_payload["claim_validation"]`. Delivered text is always exactly a provider response — never edited by the server.

## Fallback decision
The spec allowed an *authored safe fallback* or a *controlled error*. Chosen: **controlled hold**. Reason: the authored `exact_delivery` text is not designed to be learner-facing prose on its own and substituting it would silently change the study stimulus; a hold is auditable and recoverable. Trade-off: availability — a model that keeps failing blocks that turn until staff retry.

## Validator defects
Unexpected exception inside validation: `enforce` → fail closed (hold, outcome `VALIDATOR_ERROR`); `observe` → deliver, trace the error.
