# C2 Phase 4.5 — Final Readiness

## Status: IMPLEMENTATION COMPLETE for the deterministic scope; **not** validated against a real model.

## Acceptance
| Requirement | Status | Evidence class |
|---|---|---|
| Central runtime validation between generation and persistence | Done (`_enforce_claim_validation`) | deterministic |
| Session-pinned evidence with provenance | Done (C2) | deterministic |
| Claim classes C1–C6 and six outcomes | Done | deterministic |
| Deterministic validators incl. permanent `100101` regression | Done | deterministic |
| Extraction separate from verification; ambiguity → UNVERIFIABLE | Done; **coverage is pattern-based** | heuristic |
| Risk-based gating, bounded correction (≤2), no silent edit, controlled hold | Done | mock-provider |
| Pedagogical/answer boundary, P3 non-interactive, no foreign/later evidence | Done for tokens/rules/policy; free-prose leakage not covered | deterministic / heuristic |
| Visual version integrity | Server identity + legacy C2 fallback rejected; **no browser/Docker check; no global build id** | deterministic |
| Per-message trace without migration | Done | deterministic |
| Adversarial + performance tests | Done | deterministic / mock-provider |
| Offline workflow integrated with the existing audit | Done; existing audit unchanged | deterministic |
| Learner sees no validation machinery | Verified by code path (only `pilot_visual` rendered) | deterministic |
| No progression on validation failure | Tested (hold, no Message) | mock-provider |

## Protected-state check (end of phase)
V2, V3, V4, C2_BANK_V2, original bank: byte-identical to baseline (187/189 baseline checksums match; the 2 differing are `ai.py` and `controlled_executor.py`, intentionally changed). Defaults unchanged (V3 + original bank); V4 not activated. HEAD `224e86a`; nothing staged/committed/stashed; 2 pre-existing stashes intact. Docker 18090 untouched (still responding). No migrations. No provider calls.

## Limitations / risks
1. Never run on real model output; extraction recall and false-positive rate on real prose are unknown. Recommend `observe` mode for the first rehearsal.
2. Default is `enforce`: a persistently wrong model stalls that turn (staff retry).
3. Rule table is small; unknown misconceptions pass.
4. Sessions persisted before Phase 2 lose their (obsolete) visual on replay.
5. Validation record is not in the research export.
6. One flaky e2e (test race) observed once.
7. C1/C3/C4 not covered.

## Recommended next milestone
Owner decision on provider use for a **recorded-output replay** (small, budgeted) to measure extraction recall/false positives, run a pilot rehearsal in `observe`, review the non-`DELIVERED_ORIGINAL` queue, then switch to `enforce`. Rebuild the dev container (separate, approved step) before any browser validation of the identity attributes.

---
## Erratum (added in Phase 4.6)
Limitation 5 ("validation record is not in the research export") was based on a wrong inference: the generic exporter already includes the `messages` and `llm_calls` JSON columns that hold the records. What was missing was a *structured* view with configuration identity — added in Phase 4.6 (`../phase4_6/RESEARCH_EXPORT_INTEGRATION.md`). Limitation 6 (flaky e2e) has a root-cause investigation in `../phase4_6/BROWSER_RACE_INVESTIGATION.md`.
