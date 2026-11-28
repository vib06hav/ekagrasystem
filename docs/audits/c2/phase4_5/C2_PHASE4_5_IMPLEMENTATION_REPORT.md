# C2 Phase 4.5 — Implementation Report

## Architecture
`Authored contract → Session pin → Evidence (per turn) → Tutor prompt → Generated reply → Claim extraction → Verification → Decision → [bounded correction] → deliver | controlled hold`.

## Files created (Phase 4.5)
| File | Purpose |
|---|---|
| `src/solo_harness/runtime/c2_math.py` | Independent parity/grid arithmetic |
| `src/solo_harness/runtime/tutor_claims.py` | Evidence model, extraction, verification, decision, correction text, audit record |
| `tools/research/c2_runtime_validation_check.py` | Offline false-positive / robustness / latency harness |
| `tests/test_c2_phase45_claims.py`, `…_runtime_gating.py`, `…_math_independence.py`, `…_visual_integrity.py` | Permanent tests |
| `docs/audits/c2/phase4_5/*` (16 reports) and `evidence/` | Documentation |

## Files modified (Phase 4.5 only)
| File | Change |
|---|---|
| `runtime/ai.py` | `ClaimValidationRejected`; `_enforce_claim_validation` (called in `execute` after the word-cap step); audit config added in `reserve_tutor` for C2; trace summary on `Message.instructional_trace`; held-call record in the exception path |
| `runtime/controlled_executor.py` | `visual_descriptor` (C2) adds `visual_identity` |
| `templates/partials/session/controlled_c11_visual.html` | obsolete C2 facts-driven fallback rejected (hidden marker) |
| `templates/partials/session/parity_grid.html` | identity data attributes on the figure |
| `tests/test_c2_visual_rendering.py` | one Phase 2 test updated to the new policy |

Not modified: V2/V3/V4 contract files, either assessment bank, `research_versions.py`, selectors/defaults, scoring/thresholds/progression, P1/P2/P3 modules, Judge, DB models/migrations, Docker files, `research_export.py`.

## Configuration
`EKAGRA_TUTOR_CLAIM_VALIDATION=enforce|observe|off` (read at `reserve_tutor`; default `enforce`, C2 only). Recorded per call in `request_payload["audit"]["c2_claim_validation"]`, so each call states which mode produced it.

## Behaviour change to be aware of
Default is **enforce**: a C2 reply that contradicts the contract is corrected or held. If the owner prefers to start in shadow, set `observe` for the first rehearsal.

## Decisions taken without asking (reversible)
Controlled hold rather than an authored substitute reply; fail-closed on validator error; rejection of the legacy C2 card for old descriptors; conceptual-rule table kept small and conservative.
