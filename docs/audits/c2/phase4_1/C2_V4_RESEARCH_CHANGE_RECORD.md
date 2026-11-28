# C2 V4 (candidate) — Research Change Record (Phase 4 + Phase 4.1)

**Status: V4 is registered but INACTIVE.** `ACTIVE_CONTRACT_ID["C2"]` = V3 (`EKAGRAAI_CONTROLLED_C2_V3`). V2 and V3 are byte-identical to their committed versions; no session was migrated; the active assessment bank is unchanged. This file supersedes `docs/audits/c2/phase4/C2_V4_RESEARCH_CHANGE_RECORD.md`.
| | Identity |
|---|---|
| Contract | `EKAGRAAI_CONTROLLED_C2_V4`, contract hash `410761e4b8f01a606f0ecb6431e96f682e14bf265650530fbfaaf0acaa4171d8`, file SHA-256 `61af0187cfe030103bb8a60325a0165b0ee3f94c86584169a4dab45fb985fbb6`, built by `tools/research/build_c2_contract_v4.py` (`--check` verifies) |
| Supersedes | V3 (`e81e7e6a…`; file `e16748d6…`); V2 `11f96f6c…` (file `c174aee4…`) |
| Assessment bank candidate | `C2_BANK_V2`, schema `ekagra.c2.fixed_assessment_bank.v2`, set ids `C2B2-SET-A/B/C`, file SHA-256 `cd6a5ec5be3f13156eb9b50110df0bd99a16635926e94b73b0d7f1c6822b4aad`; **inactive and not loadable by the current validator**; active bank `C2.json` `43c73759…` |

## Changes relative to V3, and their experimental effect
| # | Change | Conditions | Effect on the intervention | Comparability with V3 |
|---|---|---|---|---|
| 1 | **Hint ladder**: 44 levels on 20 P2 moves (10 authored verbatim; 34 new, pending your sign-off); 10 answer-giving authored hints withheld | P2 only | Learners with a wrong/unsure reply get up to 2–3 hints, one per turn, before the explanation: **P2 learner turns per move rise from 1 to up to 3–4** for them | P2 turn counts, dialogue length and time on task differ; changes the P2-vs-P1/P3 contrast intensity |
| 2 | **C2.4-P2-M05 profile p4**: per-case outcomes and all five objectives withheld at the question turn | P2 only, 1 move | Tutor's first turn for that move has less context | question-turn wording may differ |
| 3 | **C2-026/029 exact case selection** (C2.1-M02, M04 all pedagogies; C2.1-P3-M02/M03; C2.4-P3-M02/M03/M04) | all pedagogies | Tutor/Judge facts no longer include a later move's example, and P3 moves receive the cases they contrast | P1/P3/P2 Tutor and Judge prompts for these 12 moves differ in facts; learner-visible content unchanged |
| 4 | **Non-uniqueness demonstration** (C2.4-P1-M04, P2-M04 after the reply, P3-M03): one added sentence and note naming the other pair that fits the same failed groups | all pedagogies, equal content | **New content** (one sentence per pedagogy) relative to V3 | adds content in all three pedagogies equally |
| 5 | **Assumption demonstration** (C2.3-M03, all pedagogies): "The receiver sees only which groups failed, not how many cells flipped." | all pedagogies, equal | one added sentence | equal across pedagogies |
| 6 | **Reframed P2 questions**: C2.3-P2-M05 ("what did we have to assume…") and C2.4-P2-M05 ("what does 2D parity guarantee… what can the failed checks alone not tell you") | **P2 only** | The learner is asked to **recall what was just demonstrated** instead of evaluating something unseen: a **lower demand** and a different measurement at those two moves | P2 M05 responses are not comparable with V3 |
| 7 | **Reordered dense moves**: C2.4-P1-M05, C2.4-P2-M05, C2.4-P3-M04 | by pedagogy | Same mathematics, ordered; word counts 77→89, 117→149, 71→70 | P1/P2 slightly longer text |
| 8 | **Additional reasoning requests** from the four restored questions (C2.1-M02 "Why?", etc.) | P2 only | already in V3 (Phase 3), unchanged | — |

## Unchanged
Move ids, counts, order (60); `required_content_refs`; response policies (P1 model, P2 guided, P3 compare); P3 non-interactive (no question, hint policy or interaction added; tested); the Judge's prompt, schema and decisions; the assessment's content, scoring, pass rule, timing; telemetry event types and meanings; session pins; the four protected files; C1, C3, C4.

## Not recorded (limitation)
No explicit hint-level field is written to traces (the level is a deterministic function of the stored dialogue and recomputable). Adding it needs an `ai.py` trace change (not made).

## Activation gates (none passed)
1. Your sign-off on the 34 hints and the reframed questions. 2. Experimental approval. 3. Decision on the assessment bank (independent switch). 4. A one-line change to `ACTIVE_CONTRACT_ID["C2"]`; new sessions bind to V4, existing sessions stay pinned (the pin mechanism is version-generic). 5. Record the contract id as a covariate in analysis.
