# Open Issues and Owner Decisions (Phase 4.7)

## A. Decisions that require your approval
| ID | Decision | Why it matters | My recommendation (not enacted) |
|---|---|---|---|
| **D7** | **Default validation mode.** The code default for C2 is **`enforce`**; an unset environment variable means enforce. Any session that reaches C2 in an environment *without* `EKAGRA_TUTOR_CLAIM_VALIDATION` set therefore runs enforce, including normal-learner sessions on the default V3 contract — with a validator that has never seen real model output | You asked that enforce not be active for normal learners. That is true only where the variable is set. I did not change the default (it is a Phase 4.5 behaviour change and you did not ask for it), but I want you to decide it consciously | Make `observe` (or `off`) the code default until real-model evidence exists, with a test; and make an *unrecognised* value fail loudly instead of silently meaning "off" (today `observed` = off) |
| D1 | Expert review scope: V4 only, or V3 too | V3 is a pilot arm (A, B) and has 11 registered defects | At least V3-vs-V4 differing moves + the defect register; full V3 if V3 stays an arm |
| D2 | Hint review scope: V4's 44 ladder levels only, or also V3's single authored hints | V3 hints are what configurations A/B deliver | Cover V4 now; decide on V3 after seeing how reviewers rate the V4 ladder |
| D3 | Reviewers and review programme (2 content experts + adjudicator; 2 hint reviewers + tie-breaker; 3–6 beginners) | Nothing in the human-review category exists | Recruit through channels independent of the project authors |
| D4 | **SUB1:** retain / clarify teaching / revise rubric / report criterion (c) separately | Memo §5 | **A + D**: retain the rubric; make (c) a blind-coded exploratory outcome; primary pass rule unaffected |
| D5 | **Original bank Set A replays three taught cases** — how to handle in the plan: stratify · analysis-time exclusion of Set A · operator-selected sets for the pilot · change set assignment (engine) · prefer V2 bank for understanding claims | Exposure memo §4; confounds pedagogy contrasts on A/C | Stratify + Sets B/C primary for original-bank MCQs + prefer V2 bank for understanding claims; no engine change unless you want balancing |
| D6 | Primary outcome (single) and secondaries | Analysis readiness §5 | SUB1 ordinal as the one primary |
| D8 | Constants for the pilot: Tutor/Judge model and version, temperature, validation mode, date window | Otherwise arms differ in more than configuration | Fix and pre-register |
| D9 | Pedagogy allocation mechanism statement (not reviewed in this phase) | Needed in the protocol | Document it from the engine and confirm |
| R-D1…R-D8 | Provider, Tutor model, Judge role, credential source, **max requests**, **spend cap**, configuration(s), runner/place/dates | Real-model rehearsal cannot start without them; I chose none | See REAL_MODEL_REHEARSAL_PROTOCOL.md §2 |
| D10 | Approval + consent procedure for beginner participants | No participant may be run without it | — |
| D11 | Whether to rebuild the dev container (pre-Phase-2 image on 18090) for any browser work on the current build | I did not touch it; the scripted-Tutor environment runs on its own port | Prefer isolated runs; rebuild only when you decide |
| D12 | Export schema version (1.5 → 1.6) for the optional validation section | Pinned by an existing test | Bump when the first real validated session is exported |

## B. Corrections to my earlier reports (so no conclusion rests on them)
| Earlier statement (Phase 4.6) | Corrected |
|---|---|
| SUB1 is identical across all sets | **No.** Identical between banks per set; the rubric is identical across sets; prompts/grids/cells differ by set |
| SUB1 top band may require something V3-P2 never teaches | **Overstated.** The rubric needs the *principle* (O04/O05), taught in all six pathways; only the *demonstration* is V4-only |
| P2 learners may never hear the explicit statement | **Misread the runtime.** The Tutor is told to explain after any reply; delivery depends on the model [MODEL] |
| Reuse: "1 item of 9" in the original bank | **Under-reported.** Set A: all three MCQs replay taught cases (functional comparison) |
| (Phase 4.5) validation traces are not in the research export | Already corrected in Phase 4.6 |

## C. Open technical items (no decision needed; not fixed)
1. Real-model extraction recall and false-positive rate: **unknown**. Synthetic hold-out: P 100%, R 92.9% (CI 0.69–0.99), 0 FP in 16 legitimate cases.
2. Free-prose leakage: 19 of 28 caught; numeric-in-words, hint-strength and paraphrased-assumption leaks are not.
3. The scripted authored-text Tutor shows specification-style prose; four P2 explanations still contain specification phrasing; it cannot answer doubts.
4. `effective_mode` now accepts case-insensitive/whitespace-padded values (`Observe`); previously only exact lowercase matched (anything else silently meant off). Unrecognised values still mean off (reported by the preflight).
5. The e2e harness `conftest.py` was refactored to parametrise the provider stand-in (`_live_app`); the existing 34 tests still pass (below).
6. SUB1 / MCQ difficulty, equivalence of sets and banks, Judge agreement with humans: all need data; the Judge is uncalibrated.
7. The existing export contains full prompts, raw responses and provider request ids; not audited here.
8. `assessment` set assignment is uniformly random; the bank's own text says "balanced".

## D. Not done on purpose
Real-model testing; real learners or participants; V4/`C2_BANK_V2` activation; global `enforce`; teaching/assessment content changes; modifications to V2/V3/V4/banks/thresholds/pedagogy allocation/60-move structure; Docker 18090; git operations.
