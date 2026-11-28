# C2 Structured Evidence Model (Workstream B)

Evidence class: **deterministic**. Implementation: `Evidence` / `build_evidence` in `src/solo_harness/runtime/tutor_claims.py`.

## Shape
`Evidence(contract_id, contract_sha256, move_id, pedagogy, subsection, stage, convention="even", base_frame, original_grid, received_grids, cases, localized, corrected_grid, taught, protected, protected_rules, current_grids, visual_tokens, provenance)`.

* **stage** (`question | hint | explanation | statement | doubt`) is derived from the move's response policy, the number of learner replies in the move and `ready_for_judge` — not from model text.
* **taught** = tokens (frames, grid rows, cell labels) the learner can legitimately have met: earlier moves of the session's pedagogy + the current move's own text/question + the visual. **protected** = tokens that are true but not yet available: later moves, and — at question/hint stage — the move's authored answer (`Fallback:` part). Learner-supplied tokens are exempt.
* **current_grids** restricts group (row/column) claims to the *current subsection's* example; another subsection's grid is foreign evidence.

## Provenance
Each fact records `{source, kind, contract_id, contract_sha256, move_id}`; `kind ∈ authored | authored+derived | derived`. Examples: `base_frame` ← `fixed_cases.C2.1.initial_valid_complete_transmitted_frame` (authored); each C2.1 case's ones/pass are *derived* by independent arithmetic from the authored flip positions; each C2.4 two-bit case's failed groups are derived. "Unavailable" facts are simply absent: a claim needing them is UNVERIFIABLE, never VERIFIED.

## Pinning and integrity
`Evidence.digest()` (SHA-256 over contract hash, move, stage and all facts) is stored per attempt (`evidence_sha256`) so a message can be tied to the exact evidence it was judged against. Contracts are loaded through the existing registry with the *bound* contract id; V2/V3/V4 files are only read.

## Independence
Arithmetic lives in `runtime/c2_math.py`, which imports none of the fact generators, the visual builder or the offline audit. `tests/test_c2_phase45_math_independence.py` compares it against `tools/research/c2_content_integrity.py` over every 6-bit frame × 1–3 flips and every 1–2-cell grid flip.

## Limits (not yet validated)
Evidence is C2 only; C1/C3/C4 are not validated (flag has no effect there). Evidence does not model learner-supplied numbers beyond token exemption.
