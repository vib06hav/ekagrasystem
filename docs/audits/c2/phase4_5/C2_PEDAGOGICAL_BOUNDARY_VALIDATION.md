# C2 Pedagogical Boundary Validation (Workstream G)

Evidence class: **deterministic** for token/rule/policy checks; the *conceptual* answer boundary is **heuristic**.

Pedagogical permission is checked after, and independently of, truth.

| Boundary | Mechanism | Test |
|---|---|---|
| Question-stage answer isolation (P2 guided, replies = 0) | `protected` = answer tokens in the move's `Fallback:` not already taught; `protected_rules` = rules asserted in the fallback | `test_question_stage_must_not_reveal_the_authored_answer` |
| Hint stage (learner replied, not ready) | same protection continues until `ready_for_judge` | covered by stage derivation |
| Explanation after answer | permitted (same text DELIVERs at replies = 1, ready) | same test |
| No later-move evidence | tokens appearing only in later moves are PREMATURE | `test_later_move_frames_are_premature…` |
| Learner-supplied values | a protected token the learner typed is exempt | same test |
| P3 non-interactive | any `?` in a P3 message → PREMATURE `p3_interaction` | `test_p3_move_must_not_ask…` |
| Foreign evidence | group claims are checked only against the current subsection's grid | `C2.3-P1-M02` "Row 1 and column 2 fail" (C2.2 example) blocks |
| Judge boundary | Judge prompt, schema, thresholds unchanged; validation runs only on the Tutor role | no Judge code modified |

Hint ladder (V4 `hint_policy`) and P2 isolation modules are untouched; this layer sits behind them.

## Limits
Conceptual leakage in free prose (e.g. paraphrasing the rule in words the rule table doesn't match) is not detected; a hint that is *too strong* is not scored. Both are recorded as human-review items, not claimed as solved.
