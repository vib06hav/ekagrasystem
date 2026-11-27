# C2 Phase 3 — Implementation Report

*Branch `integration/c1-master-console`, HEAD `3a3da19` (Phases 1 and 2 are committed). Nothing in this phase was committed, staged, pushed or merged. No migration, environment change, Docker rebuild, or provider call. The active C2 contract and assessment bank are byte-identical to the audit baseline (`git diff 0a85c02 HEAD` on both is empty, and still empty now).*

**Labels:** **[V]** verified directly · **[J]** my judgement · **[I]** inference · **[U]** not testable without a real model or learners.

## 1. The honest summary

Phase 3's brief and its safety rules pull in opposite directions, and the result reflects that. Almost every *pedagogical* correction needs one of: a **content-contract edit**, a **live-prompt change**, or a **change to the study's pedagogy definitions**. The brief forbids the first until the C2-004 proposal is approved, and the research-validity section requires approval for the other two. So this phase:

1. **Investigated and quantified** every open pedagogical issue against the current code (not the earlier reports).
2. **Produced the mandatory C2-004 proposal**, verified on an in-memory copy of the contract, and **stopped at the approval gate**.
3. **Implemented only what needs no contract or prompt change**: a behaviour-preserving refactor, three presentation improvements, and a dormant, measured verification tool.
4. **Encoded the findings as tests**, with strict expected-failures that state the desired end state and will flip when approved work lands.
5. **Found four new issues** the earlier audit did not have.

**Nothing in this phase proves that learning improved.** No learner data and no real model output were used.

## 2. Issues addressed

| Issue | Status after Phase 3 |
|---|---|
| **C2-004** C2.3 answer leakage | **Not resolved: awaiting approval.** Fully investigated; proposal written and verified; visual layer made ready. See §3 |
| C2-005 no fact check / Judge hardening | **Advanced, not resolved.** Offline checker built and measured (dormant); nothing wired |
| C2-010 dense consolidation moves | **Partly addressed.** 5 of the 7 moves restructured (steps panels); 2 need text changes (contract) |
| P3 contrast *reasoning* (relates to C2-018; the visual contrasts themselves were closed in Phase 2 as C2-002) | **Partly addressed.** Three contrasts get a ≠ marker; the rest need authored text |
| C2-018, C2-021 | Reviewed; need design decisions (§5) |
| **New: C2-022** half of the P2 hints state their own answer; no hint ladder | Found (10 of 20); needs contract change |
| **New: C2-023** two P2 moves ask a concept before it is shown | Found (C2.3-P2-M05, C2.4-P2-M05) |
| **New: C2-024** 13 of 20 P2 moves send the answer to the Tutor at the question stage | Found; C2.3 part is C2-004 Tier 2 |
| **New: C2-025** four authored P2 questions are truncated before the Tutor sees them (C2.1-M02 loses "Why?") | Found; needs a prompt-content change |
**Fully closed this phase: 0.** Advanced: 3. New findings: 4.

## 3. C2-004: what I found and what I did

**Finding [V].** C2.2-M05 and C2.3 use the *identical* example (cell R1C2, grid 1110/0101/1111, failed R1 and C2). C2.3-P2-M02's question is answerable from memory. Beyond that, the real Tutor prompt at the question stage contains the answer (M03 gets R1C2 through both `facts` and the authored `completion_evidence`; M04 gets the correction and corrected grid). 13 of 20 P2 moves expose answer-bearing facts at that stage.

**Deliverable.** `C2_004_CONTRACT_CHANGE_PROPOSAL.md`: replace the C2.3 example with **R2C3** (0→1; received 1010/0111/1111; failed R2 and C3). It shares no failed group with the C2.2 example, is not used in C2.4, and keeps the difficulty level. Eleven moves and fourteen fields change; hash and versioning options are laid out. Verified on a copy: loader invariants, all 120 visual models, a clean fact check, and the full before/after text of every changed field (Appendix A).

**Not done, by instruction.** The contract file is untouched.

**What I could do without the contract (so it is ready the moment approval comes):**
- The Phase 2 visual builder read C2.3's cell for C2.2-M05 as well, and hard-coded "row 1 and column 2" in several notes. If the example had been changed, the two would have silently disagreed. It now reads **each subsection's own contract case**, derives the arrangements from the C2.4 contract, validates each against the arithmetic, and **generates** every note from the computed checks. This is **behaviour-preserving**: I confirmed that every affected note is byte-identical to its previous text, and all 357 Phase 2 tests passed unchanged.
- A test loads the proposed example into a copy of the contract and proves that C2.3 visuals adapt, C2.2 visuals keep R1C2, the hidden-answer guarantees still hold, and the C2.4 summary row follows.

## 4. What was implemented (code-only)

| Change | Files | Moves affected | Why |
|---|---|---|---|
| Visual builder reads each subsection's own facts; generated notes | `controlled_c2_visuals.py` | none (output identical) | Removes a latent coupling that C2-004 would have exposed |
| **Steps panel** | `controlled_c2_visuals.py`, `parity_grid.html`, `parity_grid_styles.html` | C2.2-P1-M04, C2.2-P2-M04 (after the reply), C2.1-P1/P2/P3-M05 | One idea per numbered line for the densest consolidation moves |
| **≠ marker** on the varied checking bit | same | C2.2-P3-M02, M03, M04 | Alignable differences are the heart of a contrasting-cases design |
| Model version v1 → **v2** | `controlled_c2_visuals.py` | all (record format) | Additive; v1 records still render; explicit provenance |
| Offline deterministic fact checker | `runtime/c2_fact_check.py` (new, **dormant**: a test proves nothing imports it) | none | Gives C2 a measurable verification option without changing the pipeline |
| Tests | five new/extended files | n/a | See the test report |
**Moves whose presentation changed: 8** (C2.1-P1/P2/P3-M05, C2.2-P1/P2-M04, C2.2-P3-M02/M03/M04). **Moves reviewed: 60** (density), **20** (P2 hints and questions), **11** (P3 contrasts), **7** (dense). No contract, prompt, schema, telemetry or assessment file was edited.

**Trade-off I want to be explicit about.** The steps panels add words: C2.2-M04 goes from ≈38 to 78 words in the visual, C2.1-M05 by ≈17. They add the *reasoning* ("the corner must be 1 *because*…") and structure, not brevity. Whether this lowers effective load for real learners is **[U]**. Rolling it back is one function per move.

## 5. Rationale for the decisions I did not make

| Request | Decision | Reason |
|---|---|---|
| Make P3 ask learners to explain/predict | **Not done** | It converts P3 into a P2-like condition and confounds the three treatments; a study-design decision |
| Rewrite dense moves' text, split or rebalance | **Proposed, not applied** | Needs a contract edit (blocked until C2-004 approval; one versioned change is better than many) |
| Graded hints / reword answer-giving hints | **Proposed** | Contract change; hint frequency/content is a research variable |
| Restore truncated questions | **Proposed** | Changes live prompt content |
| Withhold answer facts at the question stage | **Proposed (Tier 2/3)** | Changes what the Tutor is told |
| Wire the fact checker, add Judge critical checks | **Proposed** | Changes decision rules |
| Real-model validation | **Not done** | Explicitly not authorised |

## 6. Research implications

- **Altered:** one visual per affected move (8 moves), identically within a condition.
- **Not altered:** the 60-move structure, move IDs and counts, response policies, `required_content_refs`, hints and fallbacks, interaction counts, the Judge's rules and schema, telemetry events, the contract id and hash (a test pins both: `EKAGRAAI_CONTROLLED_C2_V2`, sha256 `11f96f6c…`).
- **Telemetry.** `pilot_visual` traces gain optional keys only (`steps` panel kind, `differs` flag, model version v2). I changed no event type or meaning. Old v1 records still render.
- **Flagged for approval** (each would materially change the intervention): C2-004 (and Tier 2/3), hint ladder, question restoration, P3 reasoning, text rebalancing, and anything touching Tutor/Judge decisions.

## 7. Remaining limitations

1. C2-004 is open; the independent-example benefit does not exist yet.
2. All Tutor-side findings are about what the code *sends*; how a real model behaves is **[U]**.
3. The steps and ≠ changes are unvalidated with learners **[U]**.
4. The checker covers 27 of 60 moves; the rest is conceptual.
5. Skip breakdown and the PostgreSQL-gated tests: see the test report. In particular, my Phase 2 report mislabelled 34 skips as "PostgreSQL-only"; the true split is **24 PostgreSQL-gated, 10 superseded-by-V3 (pre-existing), 2 intentional**.
6. The Docker dev stack (18090) still runs the old image; nothing here is visible there until it is rebuilt.

## 8. Issue register after Phase 3

**P1 open (2):** C2-004 (approval), C2-005 (verification, advanced).
**P2 open (8):** C2-010 (text rework), C2-011, C2-012, C2-013 (assessment), **C2-022, C2-023, C2-024, C2-025** (new).
**P3 open (6):** C2-015, C2-016, C2-017, C2-018, C2-020, C2-021.
*(C2-001, 002, 003, 006, 007, 008, 009, 014 and 019 were closed in Phases 1–2.)*

## 9. Decisions requested

1. **C2-004**: approve R2C3 (or alternative B) and choose the versioning option (A recommended). This unblocks items B, E, F, G of the review as one contract version.
2. **Tier 2** (C2.3 question-stage context) and **Tier 3** (the nine other P2 moves): approve or decline.
3. **C2-025**: approve restoring the four truncated questions.
4. Whether any interactive P3 variant should be considered as a *separate* study-design discussion.
5. Whether to keep or roll back the steps/≠ presentation changes after you see them.

## 10. Files

**New:** one source module (`runtime/c2_fact_check.py`), three test files (`tests/test_c2_phase3_pedagogy.py`, `tests/test_c2_fact_check.py`, `tests/test_c2_tutor_judge_context.py`), and the four documents plus an `evidence/` folder in `docs/audits/c2/phase3/`.
**Modified (6):** `runtime/controlled_c2_visuals.py`, `templates/partials/session/parity_grid.html`, `…/parity_grid_styles.html`, and the Phase 2 tests `tests/test_c2_visual_model.py`, `tests/test_c2_visual_rendering.py`, `tests/test_c2_visual_journey.py` (version string and the now-structured corner assertion only).
**Untouched:** the contract, the assessment bank, every prompt module, `ai.py`, the four protected Master Console files (byte-identical).
