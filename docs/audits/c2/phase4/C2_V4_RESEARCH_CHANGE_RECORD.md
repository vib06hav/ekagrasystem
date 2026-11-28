> **Superseded by `docs/audits/c2/phase4_1/C2_V4_RESEARCH_CHANGE_RECORD.md` (Phase 4.1 changed V4: hash, text edits, case selection).**

# C2 V4 (candidate) — Research Change Record

**Contract:** `EKAGRAAI_CONTROLLED_C2_V4`, contract hash `3088892205598cd6f486b4d57b0cfd382c4ae0bb4087098d5f26cfc3e98218f0`, file `controlled_c2_contracts_v4.json` (SHA-256 `2ce36d99…`), built from V3 by `tools/research/build_c2_contract_v4.py` (`--check` verifies it). **Registered but NOT active.** `ACTIVE_CONTRACT_ID["C2"]` is still V3. V2 and V3 are byte-identical to their committed versions; no session was migrated.

## Changes relative to V3 (V4 sessions only, P2 only)
| # | Change | Effect on the intervention | Comparability |
|---|---|---|---|
| 1 | **Hint ladder** (20 P2 moves, 44 levels; 10 authored hints verbatim, 10 answer-giving authored hints withheld, 34 derived levels) | Learners whose reply is wrong/unsure now receive up to 2–3 progressive hints, each on its own turn, before the explanation. **Learner turns per P2 move rise from exactly 1 to up to 3–4** for these learners; correct-first-time learners are unchanged. | P2 turn counts, dialogue length, time on task and what P2 learners see differ from V3 P2. P1/P3 unaffected, so **the P2-vs-P1/P3 contrast changes in intensity** |
| 2 | **C2.4-P2-M05 question-stage profile `p4`**: per-case outcomes withheld; all five objectives withheld on the question turn | Tutor's first turn for that move has less context; it cannot derive the guarantee or the limitation from the evidence | one move; question-turn wording may change |
| 3 | `prompt_policy.hint_ladder`, `question_stage_isolation_profile` | switches the above on | — |

## Unchanged
Move ids, counts, order, `required_content_refs`, response policies, the authored scripts, fixed cases, visuals, P1 and P3 (P3 remains non-interactive: no hint policy for any P1/P3 move, tested), the Judge's prompt and decisions, assessment content/scoring/pass rule/timing, telemetry event types and meanings, the protected files.

## Not recorded by the system (limitation)
No explicit hint-level field is written to the trace; the level is a deterministic function of the stored dialogue (learner reply count per move) and is recomputable. Adding a trace field needs a change to `ai.py` trace-writing (not done).

## Activation checklist (if approved)
Set `ACTIVE_CONTRACT_ID["C2"]` to V4 (one line) → new sessions bind to V4; sessions bound to V2/V3 stay pinned (per-session pin tested for V2→V3; the same mechanism is version-generic). Review/edit the 34 derived hint texts first. Consider recording the contract id as a covariate in analysis.
