# C2 Pilot Protocol — Revision (Phase 4.3) — a draft for owner approval, NOT executed

This revises `phase4_2/C2_PILOT_CALIBRATION_PROTOCOL.md`. Its structure (a 2 × 2 of teaching contract × assessment bank), all comparability warnings and the rule "no new participant data, consent requirement or physiological measure" are **retained**. It adds allocation, missing-data handling and an outcome hierarchy. **No pilot has been run, no participant data exist, and no sample size, effect size or power is stated or implied**: those need an explicit methodology that the project has not set.

## 1. What changed since Phase 4.2 (infrastructure only)
Teaching contract (V3 default | V4 experimental) and assessment bank (original | C2_BANK_V2 experimental) can now be selected **independently and audibly** for a *new* session in an explicitly authorized environment, and each session records both identities (full SHA-256 each, configuration letter A–D, operator channel, environment, selection timestamps). Real-learner use is a separate, unmade owner decision. The configuration letters are used below: **A** V3+original, **B** V3+C2_BANK_V2, **C** V4+original, **D** V4+C2_BANK_V2.

## 2. A. Allocation and randomization
1. **Unit:** the participant (one configuration for all of their C2 activity; never switched mid-session).
2. **Factors:** teaching version (V3, V4) and bank (original, V2) are crossed; the existing pedagogy allocation (P1/P2/P3) is **unchanged** and is not re-randomized by this protocol. Analyse the configuration *within* pedagogy.
3. **Method:** block randomization to A–D, stratified by the pedagogy the existing allocator assigns, with a fixed, recorded block size and a pre-generated sequence held by someone who does not see outcomes. Blocks are completed per stratum so that the four configurations stay balanced as enrolment proceeds. (The block size and sequence are set by the pre-registration, not here.)
4. **Recording:** the assigned configuration is written at session creation (the `research_selection` record: letter, versions, hashes, operator channel, environment, timestamps) and is the **only** source of the assignment in analysis; it is never inferred from the contract id or the bank id.
5. **Preserve P1/P2/P3:** the selector does not touch pedagogy assignment. Any imbalance of pedagogy across configurations is reported, not corrected after the fact.
6. **Incomplete sessions:** an assigned session stays in the denominator (intention-to-treat) whatever its completion state; assignment, creation time and last completed move are retained.
7. **If four cells are infeasible**, run (a) A vs C (teaching effect, original bank) first, then (b) A vs B (bank effect, V3 teaching), never A vs D alone (confounded). Item calibration of the V2 bank can use learners taught with V3 (B).
8. **Prerequisites not yet met:** an owner decision to use any experimental configuration with real learners; an approved operational procedure (who may launch, from which environment, how the audit log is retained); Judge calibration C2-013.

## 3. B. Missing-data handling (no new collection)
Define each rule before looking at data; report the amount missing per configuration and pedagogy.
| Situation | Rule |
|---|---|
| Incomplete session (left before the assessment) | Kept as assigned. Process outcomes up to the last completed move are used; assessment outcomes are missing-not-at-random by default. Primary analysis = intention-to-treat; a sensitivity analysis on completers is reported alongside |
| Unanswered MCQ | Scored as incorrect for the MCQ total (consistent with the existing scoring, which is unchanged); item-level analysis also reports the proportion unanswered |
| Unanswered / blank SUB1 | Score null (the existing 0/1/2/null scale); the pass rule is unchanged. Treated as a failed pass in ITT and as missing in the sensitivity analysis |
| Missing or failed Judge output | Not imputed. The attempt is flagged "Judge-missing"; reported counts, excluded from SUB1-based statistics, retained for MCQ-based ones; the existing technical-hold records identify the cause |
| Interrupted session (reload, reconnect, technical hold) | Resumption restores the pinned versions (tested); time-based measures are reported with and without interrupted sessions |
| Missing PAAS / NASA-TLX item **where already part of the approved protocol** | Item-level missing is not imputed; scale scores computed only under the instrument's own completeness rule; no new instrument is added |
| Configuration record missing or invalid | The session is excluded from the factorial analysis and listed (it cannot be assigned to a cell); this is a data-integrity incident, not a missing-data case |
Do not impute outcomes with model-based methods unless the pre-registration specifies them.

## 4. C. Outcomes (fixed before any data are inspected)
- **Primary (one per question, pre-specified):** (i) teaching effect — C2 assessment pass rate (≥ 2 MCQ correct **and** SUB1 ≥ 1), V4 vs V3 **within the same bank**; (ii) bank effect — the same pass rate and the MCQ total, V2 vs original **within the same teaching version**. Because the bank changes the items, outcome (ii) is a *difficulty/validity* comparison, not a learning comparison.
- **Secondary:** MCQ1/MCQ2/MCQ3 item-level accuracy per bank; SUB1 score distribution; distractor selection patterns (the stored displayed-option → key mapping traces each distractor to its documented misconception); number of turns; hint levels reached and learner replies per move (V4 P2); time on task; PAAS/NASA-TLX only if already approved.
- **Exploratory (labelled as such in every report):** SOLO-level inferences from responses, quality of the reply after each hint level, tutor-delivery fidelity (demonstration present/accurate; no early method disclosure at C2.3-M01), differences across Sets A/B/C, interactions (teaching × bank, pedagogy × teaching).
- **Rule:** no outcome is promoted, dropped or redefined after pilot data are seen. Any post-hoc analysis is reported as post-hoc.
- **Power:** none claimed. A power statement requires a pre-specified effect-size assumption and sample-size method; neither exists.

## 5. D. Experimental comparability — retained warnings
1. **V3 and V4 are different teaching interventions** (hint ladder on P2 moves; demonstrations moved earlier; reordered dense moves; case-selection fixes; the Phase 4.3 C2.3-M01 sequencing).
2. **V4 increases P2 hint support** (an intervention-intensity difference that adds learner turns).
3. **Two P2 M05 questions have lower unaided inference demand** in V4 (C2.3-P2-M05 and C2.4-P2-M05 now ask only what was demonstrated); P2 M05 responses are not comparable with V3 data.
4. **C2_BANK_V2 changes assessment content** (new MCQ2 and MCQ3, MCQ1 Set A positions); construction items are probably harder; coverage 11/23 objectives, C2.3.O05 excluded, C2.2.O06 an implicit gap; MCQ3 is recognition, not free construction.
5. **Old and new assessment attempts are not item-for-item comparable;** never pool at item level; pooled totals only after a stated equating method.
6. **Teaching version and bank version are analysed separately** and are recorded separately; neither is inferred from the other.
7. **P3 remains non-interactive** (no question, hint or required reply); no response-based measure exists for it by design.
8. **Judge calibration C2-013 remains open**: SUB1 results are uncalibrated until it is completed; this applies equally to every configuration.
9. **Real-model behaviour is unvalidated.** All Phase 4.3 live tests used a deterministic stub; tutoring quality, hint faithfulness and Judge agreement with humans are unknown.

## 6. Go / no-go before any pilot
1. Owner decision to use a named experimental configuration with real learners, in writing (**technical capability is not experimental authorization**).
2. Pre-registration of outcomes, rules in §3–§4, the randomization sequence and its holder.
3. Operational procedure for the selector: who may launch, where (the console exists only in the development environment; production has no selector UI today), audit-log retention and review.
4. Judge calibration plan (C2-013) and a human-rated subset for SUB1.
5. A real-model dry run with synthetic learners only, reviewed by the owner.
6. Ethics/consent review **only if** any new data would be collected (none is proposed).
