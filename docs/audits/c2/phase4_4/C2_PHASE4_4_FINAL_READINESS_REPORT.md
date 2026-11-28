# C2 Phase 4.4 — Final Readiness Report

## Decision
**Preparation complete — real-model validation pending owner approval.** This is not a finding that Ekagra AI is research-ready. It is a finding that the system is **ready for a controlled real-model validation** once the owner approves the manifest.

## Milestones
| Milestone | Status |
|---|---|
| Session consistency (L-1) | **Passed** [T] — rows are born on the pinned contract (7 tests; the defect reproduced without the fix; live suite 34/34) |
| P3 context completeness (O-1) | **Passed (static + test)** for the two non-derivable gaps (fixed V4-only); **derivable gaps pending real-model observation** [R] |
| Judge calibration preparation | **Passed** — 41-item synthetic reference set, independent rubric-derived labels, offline prompts, analysis, gated runner [T][M] |
| Judge real-model calibration | **Pending owner approval** [R]; human review of labels **outstanding** [H] — C2-013 remains open |
| Synthetic learner scenarios | **Passed (design + mock execution)** — 6 profiles, 10 scenarios, all four configurations and P1/P2/P3 |
| Hint quality audit | **Static audit done; blind human review and real-model behaviour pending** [H][R] — hint quality and leakage are **not established** |
| Assessment quality audit | **Static audit done**; difficulty/construct validity **not established** [L] |
| Real-model dry-run preparation | **Passed** — runner, recorder, call cap, automatic checks, manifest |
| Real-model dry-run execution | **Pending owner approval** — no call has been made |
| Research readiness | **Pending** |
| Real-learner pilot authorization | **Not granted** |

## The three levels (not to be confused)
- **Level 1 — software correctness:** supported by the test evidence (2280 + 8 + 34 passing; selector, pinning, L-1, O-1).
- **Level 2 — model behaviour:** **not yet shown.** Every "Tutor/Judge" artefact so far is a deterministic mock or a static check. Passing Level 1 does not prove Level 2.
- **Level 3 — educational validation:** **not started.** Passing Level 2 would not prove Level 3. No real-learner pilot may begin without a separate explicit owner decision and any applicable institutional approval.

## Exact owner approval required next
Provide, in a message (not by editing a file I wrote): **(1)** provider and OpenAI-compatible base URL; **(2)** model identifier (and version if any); **(3)** the *name* of the environment variable that will hold the key; **(4)** maximum calls (proposed 900); **(5)** maximum budget in USD (using the manifest's token ceilings of 1.6M input / 0.3M output and the provider's prices); **(6)** the scope (all 10 scenarios + the 41-item calibration, or a named subset); **(7)** confirmation that the provider's data-handling terms are acceptable for synthetic course content. Then create `docs/audits/c2/phase4_4/evidence/approval.json` from `approval_template.json` with `approved: true` and `manifest_sha256` = the SHA-256 of `C2_PROVIDER_EXECUTION_MANIFEST.md` (currently `0f8c4821f97bd42c4d8034e33bd1d0c96ac7cd19771234d711f6ab11543eef71`; any edit to the manifest changes it and invalidates an approval). I will execute exactly the approved scope, stop at the cap, and not retry silently.
In parallel (no provider needed): two independent blind reviewers for the hint sheet and the calibration labels.
