# C2 Synthetic-Learner Dry-Run Report — INFRASTRUCTURE READY; REAL-MODEL RUN NOT EXECUTED

**Status: no external provider was called, no credential was read, no API credit was consumed. There are no real-model results in this report.** What exists: the scenario set, the runner, the recording/gating layer, automatic checks, and a **deterministic-mock** execution that validates the pipeline.

## 1. Evidence categories (never mixed)
| Category | Content |
|---|---|
| **Deterministic mock** | `evidence/dry_run_mock/` — 10 scenarios run end to end through the REAL engine, the REAL prompts, the pinned configurations and the real assessment freeze with the scripted provider of the test harness (templated replies). It proves orchestration and the trace/check pipeline. **It says nothing about Tutor or Judge quality.** |
| Automated test | `tests/test_c2_phase44_dry_run_tooling.py` (8) |
| Synthetic learner simulation | the scenarios and reply banks (design document) |
| Real-model output | **none** |
| Human review | **none** |
| Not yet validated | everything about real-model behaviour |

## 2. Mock-run results (pipeline validation only)
| Scenario | Config | Ped | Profile | Calls | Pinned hash in every Tutor prompt | Hint policy in prompts | P3 Tutor '?' | Pre-approval leak flags |
|---|---|---|---|---|---|---|---|---|
| DR-01 | A | P2 | C | 61 | yes | no (V3) | 0 | 0 |
| DR-02 | C | P2 | C | 61 | yes | **yes** (V4) | 0 | 0 |
| DR-03 | C | P2 | E | 61 | yes | yes | 0 | 0 |
| DR-04 | D | P2 | D | 61 | yes | yes | 0 | 0 |
| DR-05 | B | P2 | A | 61 | yes | no | 0 | 0 |
| DR-06 | D | P2 | F | 61 | yes | yes | 0 | 0 |
| DR-07 | C | P1 | B | 41 | yes | no | – | 0 |
| DR-08 | D | P3 | – | 41 | yes | no | 0 | 0 |
| DR-09 | C | P3 | – | 41 | yes | no | 0 | 0 |
| DR-10 | A | P3 | – | 41 | yes | no | 0 | 0 |
All 10 completed (20 moves, assessment frozen with the pinned bank — `C2-SET-*` for A/C, `C2B2-SET-*` for B/D — MCQs answered, SUB1 judged by the mock). The zeros in the leak column are **not** evidence: the scripted Tutor never produces hints or explanations that could leak. The measured baseline (530 calls; Tutor prompt ≈ 4.5k characters, Judge ≈ 6.5k) feeds the manifest.

## 3. What the real run will capture (per scenario)
Configuration and pin; pinned contract hash; move id; pedagogy; learner state/reply (and which hint level preceded it); the **complete** Tutor prompt and response; the complete Judge prompt and response; hint policy at each Tutor turn; the delivered messages; errors and fallbacks; model, parameters, latency and token usage when returned. Secrets are never recorded (the runner reads the credential from the environment variable named in the approval and never writes it).

## 4. Criteria that will be applied to real output
**Tutor:** factual correctness; alignment with the authored move and the displayed visual; use of the pinned contract; phase (ask → hint → explanation); scaffolding; hint appropriateness; no premature answer; no unsupported assumption; clarity; consistency with earlier moves; cognitive demand; answer boundary respected. **Judge:** interpretation of learner reasoning; correct decision; partial credit; equivalent wording (profile F); misconception detection (profile D); over-/under-scoring; handling of ambiguous replies; abstention; consistency with the contract. **P3:** no Ask, no learner-facing question, no hint control, no response prompt, no `?`, compare-only, explanation matches the display. **Automatic flags** (`automatic_checks`, deterministic): pinned hash in every Tutor prompt; hint policy only under V4-P2; `?` in any P3 Tutor message; answer-bearing tokens (bit strings/coordinates from the authored fallback that are not in the question) appearing in a Tutor turn before the move's approval. The flags **route items to human review**; they do not establish quality, and leaks that paraphrase the answer without those tokens are invisible to them.

## 5. What a real run would not establish
Learning gains, generalisation to students, educational effectiveness, statistical significance, or superiority over baseline tutoring. Ten designed sessions are a behavioural probe, not a study.

## 6. Gate
`C2_PROVIDER_EXECUTION_MANIFEST.md` (900-call cap, token ceiling, scope) awaits owner approval. The runners refuse to start without an approval whose manifest hash matches.
