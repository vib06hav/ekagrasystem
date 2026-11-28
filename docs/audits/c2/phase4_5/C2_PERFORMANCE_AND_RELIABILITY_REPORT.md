# C2 Performance and Reliability Report (Workstream K)

Evidence class: **deterministic measurement** on the developer machine (Apple silicon, Python venv). No provider calls.

| Measure | Result |
|---|---|
| Validation of a typical reply (extract + verify + decide), 2 000 runs | ≈ 0.13 ms mean |
| Evidence construction (one move, uncached contract) | ≈ 0.52 ms |
| 180 authored messages (V2/V3/V4 × 60), end-to-end incl. evidence | p50 0.23 ms, p95 0.43 ms, max 4.6 ms (budget 50 ms) |
| Hostile inputs (empty, 20 000-char, 5 000 digit runs, 800 repeated cells, nested parentheses, unicode bidi/full-width digits, repeated clauses) | 0 crashes; worst 12.9 ms (no catastrophic backtracking) |
| LLM calls added | **none for validation**; only a bounded correction re-ask when a reply is blocked (≤ 2 extra Tutor calls) |
| Database access added | none (evidence from the contract; the session ledger is already loaded by `reserve_tutor`) |

Raw: `evidence/runtime_validation_check.json`.

## Failure modes (tested)
* Validator exception: enforce → hold (fail closed, visible `VALIDATOR_ERROR`); observe → deliver with error traced.
* Malformed model JSON: unchanged existing INVALID_OUTPUT path (validation steps aside).
* Correction changes `ready_for_judge`: rejected.
* Correction loop exhausted: hold, bounded at 2.
* Stale-response guard and word-cap path: unchanged and still pass.

## Limits
Latency under a live provider (the dominant cost when a correction is needed: one extra provider round-trip per correction) — **not measured**. Memory/CPU under concurrency — not measured; the validator holds no global mutable state (contracts are `lru_cache`d read-only).
