# Runtime Claim Validation — Measured Metrics (Phase 4.6, Objective A)

**Evidence class: verified by automated tests on SYNTHETIC, hand-authored text. This is NOT real-model accuracy and must not be quoted as such.** Real-model extraction accuracy: *requires real-model testing* (not performed).

## Reproduce
```
cd ekagra-c1-console
PYTHONPATH=src python tools/research/c2_claim_eval.py --out docs/audits/c2/phase4_6/evidence
python tools/research/render_phase46_metrics_md.py
PYTHONPATH=src:. python -m pytest tests/test_c2_phase46_claim_eval.py -q
```

## Design of the evaluation
* 150 sentences/paragraphs in 12 categories (the brief's list), 120 in the main set (10 per category) and 30 in a hold-out set (`tools/research/c2_claim_eval_set.py`).
* **Labels were authored by hand from the lesson's facts (documented at the top of the file); no label was produced or checked by running the validator.** Attribute names in the labels use the validator's vocabulary (a convenience), and `transform/changed_positions/changed_count/position_change` are treated as one family when matching.
* Each case is judged at a stated stage of a real C2 V4 move (statement / question / hint / explanation), so premature-content labels depend on that stage.
* Case level: expected BLOCK vs predicted BLOCK (the decision the learner experiences). Claim level: each labelled claim is matched to an extracted claim; a missing match is an **extraction** failure, a matched claim with the wrong verdict is a **validation** failure, and an extracted claim nobody labelled is **spurious extraction**.

## Honest history of the numbers (read this before trusting them)

1. First run, before any change in Phase 4.6: precision 94.3%, recall 82.0%, FP 3 (rate 5.1%), FN 11. (`evidence/claim_eval_report_initial.json`)

2. I then fixed the three false positives (pronoun with two candidate frames; flips applied to the valid frame; explicit reference to an earlier example's grid), four narrow false negatives (a participle in 'valid frame sent was'; 'single parity bit tells which'; 'if the check passes, no bit was flipped'; 'Reversing' not matched by the stem 'reverse') and one over-strict rule that **blocked authored hint wording** (a frame-less 'two bits' count). The main-set numbers below are therefore **tuned-on** and optimistic.

3. The 30-case hold-out set was written **after** those fixes and never used to tune; it is the better (still small, synthetic) indication.

## Results

### Main set (tuned-on, post-fix)

120 cases · 148 hand-labelled claims

| | predicted BLOCK | predicted ALLOW |
|---|---|---|
| **expected BLOCK** | TP = 53 | FN = 8 |
| **expected ALLOW** | FP = 0 | TN = 59 |

* Precision 100.0% · Recall 86.9% (95% Wilson CI [0.76, 0.93]) · False-positive rate 0.0% (CI [0.00, 0.06]) · False-negative rate 13.1% · Accuracy 93.3%
* **Extraction** (did the validator find the labelled claim?): recall 81.8%; 27 labelled claims never extracted; 42 extra claims extracted, of which 5 would block.
* **Validation** (given the claim was extracted, was the verdict right?): accuracy 97.5%; 3 wrong verdicts.
* Share of extracted claims left UNVERIFIABLE: 5.0%

| Expected verdict | labelled | extracted | extraction recall | correct verdict | end-to-end recall |
|---|---|---|---|---|---|
| CONTRADICTED | 58 | 52 | 89.7% | 49 | 84.5% |
| PREMATURE | 6 | 4 | 66.7% | 4 | 66.7% |
| UNVERIFIABLE | 7 | 6 | 85.7% | 6 | 85.7% |
| VERIFIED | 77 | 59 | 76.6% | 59 | 76.6% |

Claim-level confusion matrix (rows = hand label, columns = validator):

| label \ validator | VERIFIED | CONTRADICTED | UNSUPPORTED | UNVERIFIABLE | PREMATURE | (not extracted) |
|---|---|---|---|---|---|---|
| VERIFIED | 59 | 0 | 0 | 0 | 0 | 18 |
| CONTRADICTED | 1 | 49 | 2 | 0 | 0 | 6 |
| UNVERIFIABLE | 0 | 0 | 0 | 6 | 0 | 1 |
| PREMATURE | 0 | 0 | 0 | 0 | 4 | 2 |

By category:

| category | cases TP/TN/FP/FN | claims OK | extraction misses | wrong verdicts |
|---|---|---|---|---|
| 01_correct | 0/10/0/0 | 13 | 3 | 0 |
| 02_parity_wrong | 10/0/0/0 | 12 | 0 | 0 |
| 03_original_frame | 9/1/0/0 | 8 | 0 | 2 |
| 04_transformation | 5/3/0/2 | 8 | 2 | 0 |
| 05_row_column | 6/3/0/1 | 9 | 0 | 1 |
| 06_intersection | 5/4/0/1 | 8 | 2 | 0 |
| 07_conceptual | 6/2/0/2 | 8 | 2 | 0 |
| 08_premature | 4/4/0/2 | 5 | 2 | 0 |
| 09_unusual_correct | 0/10/0/0 | 4 | 8 | 0 |
| 10_ambiguous | 1/9/0/0 | 7 | 1 | 0 |
| 11_multi_claim | 5/5/0/0 | 29 | 4 | 0 |
| 12_earlier_example | 2/8/0/0 | 7 | 3 | 0 |

### Hold-out set (not tuned on)

30 cases · 35 hand-labelled claims

| | predicted BLOCK | predicted ALLOW |
|---|---|---|
| **expected BLOCK** | TP = 13 | FN = 1 |
| **expected ALLOW** | FP = 0 | TN = 16 |

* Precision 100.0% · Recall 92.9% (95% Wilson CI [0.69, 0.99]) · False-positive rate 0.0% (CI [0.00, 0.19]) · False-negative rate 7.1% · Accuracy 96.7%
* **Extraction** (did the validator find the labelled claim?): recall 85.7%; 5 labelled claims never extracted; 9 extra claims extracted, of which 1 would block.
* **Validation** (given the claim was extracted, was the verdict right?): accuracy 100.0%; 0 wrong verdicts.
* Share of extracted claims left UNVERIFIABLE: 6.7%

| Expected verdict | labelled | extracted | extraction recall | correct verdict | end-to-end recall |
|---|---|---|---|---|---|
| CONTRADICTED | 12 | 12 | 100.0% | 12 | 100.0% |
| PREMATURE | 2 | 1 | 50.0% | 1 | 50.0% |
| UNVERIFIABLE | 2 | 2 | 100.0% | 2 | 100.0% |
| VERIFIED | 19 | 15 | 79.0% | 15 | 79.0% |

Claim-level confusion matrix (rows = hand label, columns = validator):

| label \ validator | VERIFIED | CONTRADICTED | UNSUPPORTED | UNVERIFIABLE | PREMATURE | (not extracted) |
|---|---|---|---|---|---|---|
| VERIFIED | 15 | 0 | 0 | 0 | 0 | 4 |
| CONTRADICTED | 0 | 12 | 0 | 0 | 0 | 0 |
| UNVERIFIABLE | 0 | 0 | 0 | 2 | 0 | 0 |
| PREMATURE | 0 | 0 | 0 | 0 | 1 | 1 |

By category:

| category | cases TP/TN/FP/FN | claims OK | extraction misses | wrong verdicts |
|---|---|---|---|---|
| holdout | 13/16/0/1 | 30 | 5 | 0 |

## What the numbers do and do not say
* Zero false positives does not bound the real false-positive rate: only 59 (main) + 16 (hold-out) legitimate cases exist, so the 95% upper limit is about 6% (main) and larger for the hold-out, and real Tutor prose is far more varied than authored sentences.

* Extraction recall (81.8% main, 85.7% hold-out) is the weak link; once a claim is extracted its verdict is right in 97.5% (main) / 100.0% (hold-out) of cases. On the main set 27 labelled claims were never extracted: 18 were true statements (a missed VERIFIED claim blocks nothing) and 8 were false or premature claims (the dangerous misses). They are phrasings outside the patterns, not arithmetic errors.

* 'Unverifiable' (about 5% of extracted claims) is intended behaviour for ambiguous references; it never blocks.
* End-to-end recall per verdict is shown above; PREMATURE detection is the least reliable (small n).

## Failure analysis

### Main set — every non-OK claim and every spurious blocking claim

| id | text | expected → validator | failure type |
|---|---|---|---|
| c01 | 101101 has four 1s, which is an even number, so it passes the even-parity check. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| c04 | 011111 has five 1s, an odd count, so the receiver rejects it. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| c04 | 011111 has five 1s, an odd count, so the receiver rejects it. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| o06 | The correct codeword is 110101. | CONTRADICTED → UNSUPPORTED | VALIDATION (case: TP) |
| o09 | The sent sequence is 011011. | CONTRADICTED → UNSUPPORTED | VALIDATION (case: TP) |
| t02 | Flip positions 2 and 4: 101101 becomes 111111. | (no label) → CONTRADICTED on `changed_positions` | SPURIOUS EXTRACTION (case: TP) |
| t03 | Flipping position 1 gives 100101. | CONTRADICTED → (not extracted) | EXTRACTION (case: FN) |
| t10 | Exactly four bits differ between 101101 and 011111. | CONTRADICTED → (not extracted) | EXTRACTION (case: FN) |
| g03 | Only column 3 fails. | CONTRADICTED → VERIFIED | VALIDATION (case: FN) |
| g06 | Rows 1 and 3 fail; column 2 fails. | (no label) → CONTRADICTED on `group_status` | SPURIOUS EXTRACTION (case: TP) |
| i01 | The failed row and column intersect at R1C1. | (no label) → PREMATURE on `premature_disclosure` | SPURIOUS EXTRACTION (case: TP) |
| i03 | The error is at R2C4. | CONTRADICTED → (not extracted) | EXTRACTION (case: FN) |
| i08 | R2C3 is the cell to correct. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| i10 | Flip back R9C1. | (no label) → CONTRADICTED on `correction_cell` | SPURIOUS EXTRACTION (case: TP) |
| k09 | Even parity guarantees the data is correct. | CONTRADICTED → (not extracted) | EXTRACTION (case: FN) |
| k10 | Adding more parity bits always lets you correct any number of errors. | CONTRADICTED → (not extracted) | EXTRACTION (case: FN) |
| m02 | Spoiler: two flips cancel each other out, so parity still passes. | PREMATURE → (not extracted) | EXTRACTION (case: FN) |
| m07 | The failed groups will be row 2 and column 3. | PREMATURE → (not extracted) | EXTRACTION (case: FN) |
| u01 | Count the 1s in 100101: there are three, so the total is odd and the receiver flags a prob | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| u01 | Count the 1s in 100101: there are three, so the total is odd and the receiver flags a prob | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| u01 | Count the 1s in 100101: there are three, so the total is odd and the receiver flags a prob | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| u02 | Among the six bits of 101101, four are ones. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| u04 | The receiver sees 111111 and, because six is even, is satisfied. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| u06 | Bit three in the valid frame flips from one to zero. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| u07 | With 100101 the tally of ones is three. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| u09 | Notice that 100101 breaks the rule while 111111 keeps it. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| a04 | The first one has four ones and the second has three. | UNVERIFIABLE → (not extracted) | EXTRACTION (case: TN) |
| s05 | Row 2 and column 3 fail, they intersect at R1C1, and reversing R2C3 restores the grid. | (no label) → PREMATURE on `premature_disclosure` | SPURIOUS EXTRACTION (case: TP) |
| s06 | 111111 has six 1s, an even count, and passes, even though two bits flipped. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| s07 | 011111 has five 1s, an odd count, and fails after three flips. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| s08 | 011111 has five 1s, an even count, and passes after three flips. | CONTRADICTED → (not extracted) | EXTRACTION (case: TP) |
| s09 | Single parity misses two flips, while 2D parity detects every two-bit pattern but cannot c | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| e05 | The grid from C2.2, 1110 / 0101 / 1111, had row 1 and column 2 failing. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| e07 | Back in the first example, 100101 failed the check. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| e10 | The first example, 101101, passed. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |

### Hold-out set

| id | text | expected → validator | failure type |
|---|---|---|---|
| h01 | Notice 101101 contains four 1s, so its total is even and the check is satisfied. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| h06 | Flip position 2: 101101 becomes 101111. | (no label) → CONTRADICTED on `changed_positions` | SPURIOUS EXTRACTION (case: TP) |
| h15 | Single parity cannot tell you which bit flipped. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| h19 | Odd numbers of flips make the check fail while even numbers leave it satisfied. | PREMATURE → (not extracted) | EXTRACTION (case: FN) |
| h24 | Earlier we saw 101101 has four 1s, and 100101 has three. | VERIFIED → (not extracted) | EXTRACTION (case: TN) |
| h25 | Earlier we saw 101101 has five 1s, and 100101 has three. | VERIFIED → (not extracted) | EXTRACTION (case: TP) |

## Authored text is never blocked
`PYTHONPATH=src python tools/research/c2_runtime_validation_check.py --out docs/audits/c2/phase4_6/evidence` → 180 authored moves (V2/V3/V4) blocked: 0. `tools/research/c2_leakage_audit.py` → 84 authored question stems/hints/hint-ladder levels blocked: 0.
