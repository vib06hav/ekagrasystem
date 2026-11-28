# C2 Pilot Calibration and Validation Protocol (draft for owner approval — NOT executed)

This is a research protocol, not a pilot. It collects nothing, activates nothing, and introduces **no new participant data, consent requirement or physiological measure**; every measure below is one the approved study already records, or is derived from existing records. Anything beyond that needs separate approval. Sample sizes and power are deliberately **not** stated: they require an explicit methodology and an effect-size assumption the project has not set.

## 1. What changed, and why it matters for comparability
| Change | Consequence for analysis |
|---|---|
| V3 → V4 teaching contract: progressive hint ladder on the 20 P2 moves (P1/P3 untouched); non-uniqueness demonstrated at C2.4-M04/P3-M03; assumption stated at C2.3-M03; three dense moves reordered; C2-026/029 case-selection fixes | V4 is a different **intervention intensity** for P2 (more hint support) and different content sequencing for all pedagogies. P2-vs-P1/P3 contrasts under V4 are not the V3 contrasts |
| Two P2 M05 questions reframed (C2.3 and C2.4) to ask only what was demonstrated | Lower unaided inference demand: a P2 learner is no longer asked to infer the limitation unaided. The P2 M05 response is **not comparable** with V3 data |
| Assessment bank V1 → C2_BANK_V2 (new MCQ2 and MCQ3, MCQ1 Set A positions, SUB1 unchanged) | Old and new attempts are **not item-for-item comparable**; construction items are probably harder; objectives assessed 7 → 11 of 23 |
| P3 | remains non-interactive in both versions |
**Teaching-contract version and assessment-bank version are separate factors and must be recorded and analysed separately.** The system now records both (the contract id/hash in the session's instructional state and trace; the bank version, schema, set id, bank SHA-256 and snapshot fingerprint in the frozen assessment metadata). Never infer one from the other.

## 2. Recommended design (to separate the two effects)
A 2 × 2 on the **same** pedagogy arms, assigned per participant (block-randomised, not by calendar), with the existing P1/P2/P3 allocation unchanged:
| | Bank V1 | Bank V2 |
|---|---|---|
| **Teaching V3** | reference cell (existing condition) | isolates the bank effect |
| **Teaching V4** | isolates the teaching effect | combined candidate |
Reading the effects: teaching effect = V4 vs V3 **within the same bank**; bank effect = V2 vs V1 **within the same teaching version**; the interaction tests whether V4's extra support changes how the new items behave. If four cells are not feasible, the minimum defensible alternatives are (a) V3+V1 vs V4+V1 (teaching effect only; no new bank until the bank has its own calibration), then (b) V3+V1 vs V3+V2 (bank effect only). Do not run V3+V1 vs V4+V2 as the only comparison: the effects are confounded. Item calibration of V2 can also use learners already taught with V3.
Prerequisites that do **not** exist yet: an operator-facing, auditable selector for contract version and bank version (today V4 needs `ACTIVE_CONTRACT_ID`, V2 needs a blueprint field; both involve changes to protected files or approval); an approved activation decision for each; Judge calibration (C2-013).

## 3. Measures
### 3.1 Hint behaviour (V4, P2 only)
- Per move: the highest hint level reached; number of learner replies before the move ended (hint progression depends only on reply count).
- Whether learners climb the ladder or stop; the distribution of final-level exposure per move.
- **Does the final hint reveal too much?** Blind-code, by two reviewers independent of the authors, the learner reply that follows each final hint: does it restate the hint's own content as the answer without reasoning (reveal), or does it contain new reasoning? Report agreement.
- Whether hints improve the next reply: Judge verdict/quality of reply n+1 versus reply n at each level (descriptive; no causal claim without a comparator).
### 3.2 Tutor behaviour (all pedagogies, from existing transcripts and traces)
- Delivery of the authored demonstration (C2.3-M03 assumption sentence; C2.4-M04/P3-M03 non-uniqueness): present, accurate, and **not before** its move.
- Withheld-answer boundary: any Tutor turn containing a withheld coordinate/value before its move (automatic token scan + human check of flagged turns).
- Sequence fidelity: moves delivered in order; no skipped or merged moves; explanations not given before the learner's reply on P2 question moves.
### 3.3 Assessment
- MCQ1/MCQ2/MCQ3 accuracy per set and per bank; item-level accuracy; **distractor selection patterns** (the recorded displayed option → mapped key lets each distractor be traced to its documented misconception); SUB1 score distribution (0/1/2/null); pass rate (≥ 2 MCQ and SUB1 ≥ 1); differences across Sets A/B/C reported **descriptively** (difficulty equivalence is not assumed).
### 3.4 Cognitive and pedagogical measures (only those already in the approved protocol)
Learner response quality (existing Judge outputs), number of turns, hint use, cognitive demand and SOLO level where the existing instruments measure them, and **NASA-TLX / PAAS mental-effort items only where they are already part of the approved protocol**. No new measure is proposed.

## 4. Analysis rules
- Analyse teaching version and bank version as separate columns; stratify by pedagogy. Never pool V1 and V2 attempts at item level; pooled totals only after a stated equating method.
- Treat V4's hint exposure as part of the intervention; report hint levels shown alongside outcomes.
- P3 is a non-interactive arm: no response-based measure exists for it by design.
- Report calibration findings as findings, not as validation of learning gains.
- Pre-register primary and secondary outcomes before any data are inspected. Stopping rules and any sample-size justification belong to that methodology and are not proposed here.

## 5. Go / no-go checklist before any pilot
1. Owner decision to activate V4 and/or bank V2 for a bounded, flagged cohort (not done).
2. An approved selector for contract and bank version recorded per session.
3. Judge calibration plan for SUB1 and the conversation Judge (C2-013 remains open).
4. A live end-to-end browser walk of a V4 session and of a V2-bank assessment (not done; see the browser report).
5. Review of the open Phase 4 items (C2-005, C2-013, C2-010 partly, C2-015) and of the observations O-1, O-3 in the C2-029 audit.
6. Ethics/consent review **only if** any new data would be collected (none is proposed).
