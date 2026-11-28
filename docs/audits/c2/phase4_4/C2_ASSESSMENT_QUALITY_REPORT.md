# C2 Assessment Quality Report (Phase 4.4)

Both banks were audited **read-only** (neither was modified: original `43c73759…`, candidate `cd6a5ec5…`). `tools/research/audit_c2_assessments.py`; evidence `evidence/assessment_audit.json`. Labels: **[T]** validator/test · **[S]** static script · **[J]** judgement · **[N]** not established (needs learners).

## 1. Verified properties [T][S]
| Property | Original bank | C2_BANK_V2 |
|---|---|---|
| Validator | `validate_fixed_bank(…,"C2")` PASS | `validate_c2_bank_v2` PASS (22 malformed-bank mutations rejected, Phase 4.2) |
| Mathematical correctness | every grid/key/flip recomputed by the bank validator | recomputed **independently** (`verify_c2_bank_v2.py`, Phase 4.2: 0 failures; exactly one correct option per MCQ; every distractor demonstrably wrong; MCQ3: data bits preserved in all options, exactly one fully even grid) |
| Items | 3 sets × (3 MCQ + SUB1) | same shape |
| Scoring / pass rule / SUB1 | 1 point per MCQ; SUB1 0/1/2/null; pass = ≥2 MCQ and SUB1 ≥ 1 | **identical**; SUB1 prompt, rubric, anchors and case **byte-identical** in all three sets |
| Option shuffling | per-learner shuffle with mapped key | same code path; shuffle-correctness tested (25 freezes/set/bank) |
| Authored key positions (before shuffle) | MCQ1 B/D/A, MCQ2 C/A/D, MCQ3 C/B/D (sets A/B/C) | MCQ1 B/D/A, MCQ2 C/A/D, MCQ3 B/D/A — no set repeats a position within an item |
| Answer exposed through metadata | none in the public snapshot | none (tested) |

## 2. Item-level comparison (what changed) [J]
| Slot | Original | C2_BANK_V2 | Construct change |
|---|---|---|---|
| MCQ1 | two flips in a six-bit frame → single parity check outcome | same role; Set A positions changed from 2,5 to 3,5 (removes a collision with a teaching example) | essentially unchanged |
| MCQ2 | read a received grid, **"which pair of checks fails?"** (options like "R1 and C1") | received grid → locate the single flipped cell **and** choose the receiver's action ("reverse that bit" vs "leave it, the parity bits will fix it") | adds localization **and correction** (C2.3.O04); distractors: wrong row, wrong column, right cell/wrong action |
| MCQ3 | **same-row two-flip detection outcome** (statement options) | **construct the complete parity grid** from two data rows (multi-row grid options) | different skill (C2.2 construction instead of C2.4 detection); MCQ3 is a **recognition** of a constructed grid, not free construction |
| SUB1 | three two-bit patterns, detection vs localisation | identical | none |
**Coverage (documented):** original 7 of 23 objectives (C2.1.O02; C2.3.O02, O03; C2.4.O01, O02, O04, O05), C2_BANK_V2 11 of 23 (adds C2.2.O03, O04, O05 and C2.3.O04). C2.3.O05 stays excluded; C2.2.O06 is no longer assessed directly (an implicit gap). **More coverage is not evidence of a better assessment.**

## 3. Measured structure [S]
| Measure | Original | C2_BANK_V2 |
|---|---|---|
| Mean MCQ stem length (words) | 24.7 | 40.3 (MCQ3 stems are 62 words: they state the construction procedure) |
| Option format | all statements | MCQ3 = four 3×4 grids (rendered as aligned grids; browser-verified in Phase 4.2/4.3) |
| Key uniquely the longest option | 0 of 9 | 0 of 9 |
| MCQ2 length pattern | four equal 3-word options | three 8-word options and one 14-word option; the **long one is always a distractor** ("…leave it, because the parity bits will fix it") — a possible length cue toward the other three; unverified [J] |
| Original MCQ3 | key equals the longest option in ties (14 words) in every set; one 5-word outlier | n/a (grids of equal length) |
| Overlap of MCQ3 with SUB1 | MCQ3 (same-row detection) restates one of SUB1's three patterns → partly redundant evidence for C2.4.O02 | none: MCQ3 measures C2.2 construction |

## 4. Quality questions and where they stand
| Question | Status |
|---|---|
| Clarity | stems are unambiguous in text [J]; V2's long MCQ3 stems add reading load; learner comprehension [N] |
| Objective alignment | each MCQ maps to the objectives above by role [J]; alignment judged by one author, no external review [N] |
| Correct answers and distractor falsity | verified mathematically [T] |
| Distractor plausibility | designed from named misconceptions (corner inverted, odd row/column check bits; adjacent row/column; right cell wrong action) and recomputed by the verifier; **plausibility to learners is unknown** [N] |
| Ambiguity | none found by validation; MCQ2 relies on the stated single-flip premise [J] |
| Difficulty | **not established**; V2 is probably harder (multi-step construction) [J]; sets within a bank are parallel by construction, **equivalence is not** [N] |
| MCQ3 grid recognition | renders and selects correctly (Phase 4.2/4.3 browser); a learner could pass MCQ3 by checking each group rather than constructing — it is recognition [J] |
| SUB1 scoring consistency | identical in both banks; the Judge's consistency is **uncalibrated** (C2-013; see the calibration report) [N] |
| Item-level comparability | **not possible**: different MCQ2/MCQ3 construct, item text and format; only MCQ1 and SUB1 are shared; totals are not comparable without a stated equating method |

## 5. What I did not do
No change to any bank, scoring, threshold, number of questions or SUB1. No claim that V2 is better or that higher difficulty is better quality. No learner data.
## 6. Status
Static quality audit **done**; empirical quality (difficulty, discrimination, distractor behaviour, reliability) **not established** — requires learner data under an approved protocol.
