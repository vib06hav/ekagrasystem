# C2 Content Quality Workflow (Workstream L)

Three layers, in the order a change should pass them. All offline, no provider.

1. **Authored-content audit** (unchanged, Phase content-integrity):
   `PYTHONPATH=src python tools/research/c2_content_integrity.py --version all --out <dir>` — independent arithmetic, cross-modal checks, known-immutable registry (V3's 11 registered defects are not new failures). Exit-code contract preserved; `tests/test_c2_content_integrity.py` still passes.
2. **Runtime-validator check** (new):
   `PYTHONPATH=src python tools/research/c2_runtime_validation_check.py --out <dir>` — every authored move of every version must pass the runtime validator (false-positive sweep), hostile-input robustness, latency budget (50 ms). Exit 1 on any false positive, crash or breach.
3. **Pytest**: `tests/test_c2_phase45_*.py` (adversarial, gating, independence, visual identity).

## When to run
* Any edit to a contract *candidate* (V4+), `controlled_c2_visuals.py`, `tutor_claims.py`, `c2_math.py`, the Tutor prompt builders, or the visual templates: layers 1–3.
* Before a pilot: layers 1–2 against the pinned versions, plus review of `claim_validation` outcomes from rehearsal sessions (non-`DELIVERED_ORIGINAL` rows are the review queue).
* A new conceptual rule or phrasing: add a case to `test_c2_phase45_claims.py` first (regression), then extend the pattern table.

## Human review queue (what machines do not settle)
`UNVERIFIABLE`/`UNSUPPORTED` non-critical claims, hint strength, tone, and any `OBSERVED_NOT_BLOCKED` rows. Label findings by evidence class (deterministic / heuristic / human review / mock-provider / real-model).
