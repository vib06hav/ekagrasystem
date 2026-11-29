# C4 delivery verification and staff-review safeguard

Scope: controlled **C4** teaching moves only (C4.1–C4.3, P1/P2/P3). C1, C2 and C3 behaviour is unchanged.
Status: implemented and tested; **not** learner-validated. These are *delivery-quality* safeguards. Nothing here measures or gates on learner mastery.

## 1. Why a second checker exists

The semantic Conversation Judge reviews whether the Tutor *delivered* the move (required elements present, no keyword-only message, no obvious omission). Real-model
validation showed it is **not** a dependable arithmetic or leakage checker: it approved messages with wrong flip counts and wrong PASS/FAIL results, and it noticed
later-move content only occasionally. The deterministic verifier checks exactly those things, from the contract's own data. The two are complementary.

| Layer | Responsible for | Not responsible for |
|---|---|---|
| Semantic Judge (unchanged) | required explanation present, acceptable wording, completeness | arithmetic correctness |
| `c4_delivery_verifier.py` | explicit bit strings, group readings, flip counts vs membership, PASS/FAIL vs parity, detected/undetected conclusions, whole-case flip totals, explicit later-move assertions | pedagogy, completeness, natural-language understanding in general |

## 2. What the verifier checks (and how)

Source of truth: `controlled_c4_contracts.json` fixed cases (valid frame 110001; groups A={D1,D2,D3,P}, B={D2,D3,D4,Q}; Candidate A/B added groups; X/Y arrangement).
A group FAILs iff it holds an odd number of flipped positions; the case is *detected* iff any group fails.

Per Tutor message the verifier splits text into clauses, establishes **which case a clause is about** (explicit flip list, a received bit string, a `Case X` label,
"changing just X1", "D1, D2 and D3 puts …"), and then checks only the explicit claims it can interpret:

* received bit string vs the stated flips (`FRAME_VS_FLIPS`);
* a stated reading vs the group's actual bits (`GROUP_READING`) and a reading vs its own verdict, even without a case (`READING_VS_VERDICT`);
* flip counts per group (`FLIP_COUNT`), PASS/FAIL per group (`GROUP_RESULT`), detected/undetected (`DETECTION`), whole-case flip total and its parity (`TOTAL_FLIPS`, `TOTAL_PARITY`);
* **leakage** (`LATER_MOVE_CASE`, `GENERAL_UNDETECTED_RULE`, `CANDIDATES`, `CANDIDATE_B`, `XY_ARRANGEMENT`): a case, rule or arrangement whose first appearance in the contract is in a later move,
  stated *with an outcome*. Introduction indices are derived from the contract, not hard-coded.

Claim classes it distinguishes: correct claim, incorrect claim, **uninterpretable** (`NO_UNAMBIGUOUS_CASE`, recorded as `FLAG`, never converted into an accusation),
mention without assertion (questions, hypotheticals such as "would P=1 work?", general rules, quoted claims under test), valid alternative sequences (judged as their own case),
explicit later-move claims, and legitimate derivation from the active premise (not leakage). A case anchored in one Tutor message is never assumed in the next.

## 3. Decision policy (hybrid)

Applied in `AIExecutionRuntime._finalize_received` before the Judge decision is applied, for controlled C4 `MOVE_REVIEW` only:

| Semantic Judge | Verifier | Result |
|---|---|---|
| ADVANCE | PASS | normal ADVANCE |
| ADVANCE | FLAG (uninterpretable) | ADVANCE accepted, `C4_DELIVERY_VERIFICATION_UNCERTAIN` event recorded for review |
| ADVANCE | FAIL (contradiction) | **not accepted**: recorded as CONTINUE with specific guidance; event `C4_DELIVERY_VERIFICATION_CONTRADICTION` |
| ADVANCE | FAIL (leakage) | **not accepted**; event `C4_DELIVERY_VERIFICATION_LEAKAGE` |
| CONTINUE / HOLD | any | unchanged. The verifier never approves anything and never overrides a CONTINUE/HOLD |

The stored Judge call keeps both `semantic_judge_decision` and the applied `decision`, plus a `c4_delivery_verification` summary. A message whose ADVANCE was refused for a verified error is
*superseded* by the repair turn that follows it; every other message for the move stays in scope, so an uncorrected error cannot be approved.
The correction guidance quotes the offending sentence and states what must be removed or corrected.

## 4. C4 staff-review exception (delivery-quality safeguard)

The existing limit of **six** autonomous Judge reviews is unchanged. When the sixth consecutive CONTINUE (Judge-requested *or* verifier-forced) occurs on a C4 move review:

* the move is **not** approved and no further unreviewed Tutor turn is published;
* exactly one `V051_SUBSECTION_DELIVERY_EXCEPTION` is recorded via the existing `record_v051_delivery_exception`, `progress.status = "DELIVERY_EXCEPTION"`, with reason
  `C4_DELIVERY_REVIEW_REQUIRED`, move id, pedagogy, the Tutor message ids and Judge call ids, the verifier summary, and a note that no mastery judgement is involved;
* Next is refused (the subsection is no longer ACTIVE); a learner reply cannot generate further Tutor turns while the exception is open; the learner sees the existing
  "Teaching is paused … study staff review" card with the transcript and visual preserved;
* C1 keeps its own gate and reason (`JUDGE_REPAIR_LIMIT_EXHAUSTED`); C2/C3 and doubt reviews are untouched.

**Recovery.** There is currently **no staff UI** to resolve a delivery exception. Recovery is a staff/database action (re-open the subsection: `status = ACTIVE`, clear `delivery_exception`);
a fresh learner turn then resets the autonomous-review count. This is a known gap for any supervised pilot.

## 5. C4-only Tutor formatting override

The shared C1–C3 formatting block is untouched. C4 now receives `C4_FORMAT_RULES` plus a pedagogy-specific line (P1 ≈120–180 words, P2 ≈60–120 per message, P3 ≈120–180): sentences under ~30 words,
no hook or recap, bit strings in backticks, selective bolding (verdict words and the one position/group that matters), every calculation kept, and **no Key Takeaway** unless the move's own script ends with one.
The old verbose block required a hook, blanket bolding and a Key Takeaway on every move, and conflicted with the P2 no-summary premise rule.
Only the C4 rules-section hash pin changed; C1–C3 pins are unchanged. P2 question-stage answer isolation is unchanged.

## 6. Known limits (read before relying on this)

* The verifier is a **bounded pattern checker**, not natural-language understanding. It only checks claims it can attribute to a case. Wording outside its patterns is `FLAG`ged or unchecked, never failed.
* **Recall is wording-dependent.** Controlled tests show it catches most explicit wrong counts/verdicts/totals but only a minority of leakage (leakage without an outcome or case is invisible to it).
* **Stale-context false failures are the main risk.** Real Tutor text exposed several (negation, "from one flip to two", verdict-before-group, partial "within Group C" descriptions). Each was fixed and pinned by a test,
  but new phrasings can still be mis-attributed. A false FAIL costs up to six wasted Tutor turns and then a staff exception. Review `c4_delivery_verification` summaries in any pilot.
* A verifier PASS is not evidence of good teaching, and a FLAG is not evidence of an error.
