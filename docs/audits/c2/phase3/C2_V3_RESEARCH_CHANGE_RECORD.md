# C2 V3 — Research Change Record

**Contract:** `EKAGRAAI_CONTROLLED_C2_V3` (hash `e81e7e6a7300e5c9f789ab2b23d875025c0f68544b0de4deeb1ef165a4648092`) supersedes `EKAGRAAI_CONTROLLED_C2_V2` (hash `11f96f6c7f717898c44df5a6812b1caaae758770b0a2f6d64a4cbe8bc15df45a`) for **new** sessions. V2 is byte-identical and keeps serving sessions already bound to it.

## How V2 and V3 data are distinguished
`progress.instructional_state.controlled_executor.contract_id` and `.contract_sha256` per subsection; `pilot_contract_sha256` in every Tutor/Judge trace. Use the contract id as a covariate. A subsection never changes version mid-section, and a later attempt is pinned to the session's first version.

## Changes (V3 sessions only)
| # | Change | Conditions | Expected effect |
|---|---|---|---|
| 1 | C2.3 example R1C2 → R2C3 (new grid, failed groups, 13 text fields) | P1, P2, P3 | Removes repetition of the C2.2 example; C2.3 content not comparable with V2 |
| 2 | Question-turn answer isolation (18 moves) + wording-only protection (C2.1-P2-M05) + answer-stating objectives withheld | P2 only | Tutor cannot state the answer before the learner replies; first-turn wording may differ |
| 3 | **Four P2 questions delivered whole — additional reasoning requests** | P2 only | C2.1-P2-M02 now also asks **"Why?"** (an explanation request); C2.2-P2-M02 asks about a second row; C2.3-P2-M02 asks which complete column fails as well as which row; C2.4-P2-M02 asks which columns are affected. Learners are asked for more in these four moves, so longer first replies and more explanatory content are expected; compare reply length and Judge outcomes by contract version. |
| 4 | Steps panels / ≠ with plain-language legend (Phase 3 presentation, 8 moves) | by condition | Presentation only |

## Not changed
Move ids/counts/order, response policies, P3 non-interactivity (no question, answer box or hint added), hint/fallback structure, Judge schema and decisions, assessment content, scoring and pass rule, telemetry event types and meanings, C1/C3/C4, shared AI provider architecture.

## Reproducibility
V2 prompts are byte-identical to before (the pinned digest of all 135 C2–C4 Tutor prompts passes with C2 evaluated under V2). Historical V2 sessions can be replayed against the V2 file.
