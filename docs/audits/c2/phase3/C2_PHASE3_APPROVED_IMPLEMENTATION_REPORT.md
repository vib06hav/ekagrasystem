# C2 Phase 3 — Approved Changes: Implementation Report

*Branch `integration/c1-master-console`, HEAD `3a3da19`. Everything is uncommitted. Nothing was committed, staged, pushed, merged, reset, stashed or cleaned. No migration, no environment change, no Docker rebuild, no provider call.*

**Labels:** **[V]** verified (test or direct measurement) · **[J]** my judgement · **[U]** not tested.

## 1. Summary

All six approved items are implemented and tested, with **two things you should decide or know about**:

1. **Scope of answer isolation: 18 moves, not 10.** I could not map "10" to a principled set; the one explicit rule I used applies to 18 of the 20 P2 moves. Details and how to restrict it are in `C2_TUTOR_ANSWER_ISOLATION_REPORT.md` §1.
2. **Objective wording is retained for the Tutor** (as you specified). The Tutor therefore cannot state a *concrete answer value* on the question turn, but could still state a *concept* in a few moves (isolation report §8).

Everything else is as approved. The authorisation did not extend to the research design, assessment policy, telemetry schema, or shared AI architecture, and none of those changed.

## 2. Baseline recorded [V]
Branch `integration/c1-master-console`; HEAD `3a3da19`; V2 contract id `EKAGRAAI_CONTROLLED_C2_V2`, hash `11f96f6c…`, file hash `c174aee4…`; the four protected files' combined diff `2cb79585…` (306 lines) and every Master Console file checksum, written to a baseline file and compared again at the end. The uncommitted work present at the start was my earlier Phase 3 presentation changes (steps panels, ≠ marker) and tests; they are retained.

## 3. The approved items

| # | Approved item | Status | Evidence |
|---|---|---|---|
| 1 | **C2-004:** replace the repeated R1C2 example with **R2C3** | **Done** (V3) | independently re-verified below |
| 2 | Side-by-side, versioned contracts | **Done** | `C2_CONTRACT_VERSIONING_REPORT.md` |
| 3 | Withhold answer-bearing facts from the Tutor at the question stage | **Done for 18 moves** | `C2_TUTOR_ANSWER_ISOLATION_REPORT.md` |
| 4 | Restore the four truncated P2 questions | **Done** (V3) | isolation report §7; `test_c2_question_restoration.py` |
| 5 | Retain the five restructured consolidation moves | **Done** | §6 |
| 6 | Retain ≠, accompanied by plain-language explanation | **Done** | §7 |

### 3.1 C2-004 — R2C3, independently verified [V]
I did not take the proposal on trust. In the builder the new fixed case is **computed** from the parity arithmetic (not typed) and asserted:
- Original (valid) grid 1010/0101/1111: all seven groups even. **The C2.2 example is untouched** (`fixed_cases.C2.2` equal in V2 and V3).
- Flip R2C3 (0→1) gives **1010 / 0111 / 1111**; row ones [2, 3, 4]; column ones [2, 2, 3, 2]. Exactly **row 2** and **column 3** fail.
- One failed row and one failed column, so the intersection is **R2C3**, unique; reversing it restores the valid grid.
- No failed group in common with the C2.2 example (R1, C2), and R2C3 is not used in the C2.4 cases (R1C1, R1C2, R2C1, R2C2).
- The learner must find it themselves: V3's Tutor context withholds the cell, the failed groups (for M02), and the correction at the question stage, and the persisted visuals carry no marker at that stage (verified in the live DOM: no `is-located` before the reply).
- **No R1C2 in the new C2.3 contexts [V]:** the builder asserts no C2.3 authored text mentions R1C2 or the old grid (`1110`); a test asserts "R1C2" is absent from the whole Tutor context of C2.3-P2-M02–M04 at the question stage. (R1C2 remains where it belongs: the unchanged C2.2 example, and as one name in lists of data cells.)
- The first transmission in C2.3 is introduced as **"a NEW transmission of this grid"** (P1-M01) and "the valid grid" (P3-M01) so the learner does not mistake it for the earlier received grid.
- **Hash and versioning:** V3 hash `e81e7e6a…`; see the versioning report. The 13 changed authored text fields are listed there (my proposal's "14" double-counted one).

### 3.2 Versioned contracts and session binding [V]
The architecture needed more than a file change: a session's binding is checked against the *currently loaded* contract, a fixed-case instance is computed lazily from the *active* contract, and a second attempt binds the *then-active* version. All three were fixed (versioning report §3–4) and proven with real engine runs, including a session that crosses the version switch mid-section and a second attempt, with a negative control showing the per-session pin is what protects it.

### 3.3 Answer isolation [V]
See the isolation report. In brief: on the first guided turn of 18 P2 moves, the answer-bearing facts, the authored requirement and the authored action are withheld or neutralised, and one objective that repeated an answer verbatim is replaced. After the reply, everything is restored. The Judge is unchanged and holds the full ground truth. V2 sessions are not isolated at all.

### 3.4 Restored questions [V]
Four questions now arrive whole (including C2.1-P2-M02's **"Why?"**), verified against an independent parser of the authored text; the other 16 are unchanged; V2 and C3/C4 are unchanged.

## 6. The five consolidation moves are retained [V]
C2.1-P1/P2/P3-M05 and C2.2-P1/P2-M04 keep their numbered steps. Re-verified here:
- **Meaningful reasoning:** the C2.2-M04 steps say *why* the corner must be 1 (the rightmost column's row-parity bits 0, 1 hold one 1; the bottom row's column-parity bits 1, 1, 1 hold three) and that both derivations agree; C2.1-M05 separates "same result, different positions", the three tasks, and the two limitations.
- **Mathematically correct:** every number is computed by the parity module (asserted in tests: "(1 one)", "(3 ones)", "1111, 4 ones", "011, 2 ones"; positions 3 and 1 come from the contract).
- **Visual support:** the steps sit beside the grid or frames; at the P2 question stage no step is shown.
- **No repeated explanation:** C2.2-M04 has no separate note beside the steps; C2.1-M05 keeps one short sentence about instructor-built alternatives.
- **Cognitive load:** the steps are *longer* than the single sentences they replaced (C2.2-M04 ≈ 38 → 78 words; C2.1-M05 ≈ +17). They add reasoning and structure, not brevity. Whether this lowers effective load for real learners is **[U]**; each step is ≤ 40 words (tested).

## 7. The ≠ notation is accompanied by plain language [V]
The legend now reads **"≠ (not equal to): the checking bit that differs between the two cases"**, and the screen-reader text reads "not equal: the checking bit that differs between the two cases". Tested in markup and checked in the live DOM.

## 8. P3 stays non-interactive [V]
P3 is unchanged: all 20 moves keep `learner_response_policy = compare`; no question, answer submission, interaction or hint was added; `guided_question` is `None` for every P1/P3 move; P3 is never isolated. The only P3 change is the C2.3 example values (the same new example for all three pedagogies).

## 9. Research and telemetry [V unless noted]

**Not changed:** move ids and counts; section ids; `required_content_refs`; response policies; hint and fallback structure; interaction counts and timing; the Judge's rules, schema and decision logic; assessment content, scoring and the pass rule; telemetry event types and meanings; the shared AI provider architecture; C1, C3, C4 (and the engine, config, web and session template files).
**Changed, and research-relevant (V3 sessions only):**
| Change | Who is affected | Effect |
|---|---|---|
| New C2.3 example (R2C3) | P1, P2, P3 alike | C2.3 content differs from V2; balanced across pedagogies |
| Question-turn isolation | P2 only, 18 moves | The Tutor's first-turn context is smaller and adds a notice; may change the wording of the first question turn **[U]** |
| Whole questions | P2 only, 4 moves | The learner is asked more: C2.1-M02 now also asks "Why?"; C2.2-M02 asks about both rows; C2.3-M02 asks about the column as well; C2.4-M02 asks which columns are affected. This **adds a reasoning request** and a larger first reply |
| Steps / ≠ (retained) | 8 moves, per condition | Presentation only |
**Comparability.** V2 and V3 C2 data are not directly comparable on C2.3, on the 18 isolated question turns, and on the four restored questions. Analyses should use the contract id (recorded as `contract_id` in each progress state and as `pilot_contract_sha256` in each Tutor/Judge trace) as a covariate. A session keeps one version per subsection across attempts.
**Telemetry.** No event type or meaning changed. `pilot_visual` records are version 2 and gain optional keys only; v1 records still render. The question-turn prompt (stored with the LLM call) contains the new notice.

## 10. Deviations and discrepancies, stated plainly
1. **18 vs 10** isolated moves (above).
2. **13 vs 14** authored text fields (my proposal double-counted one).
3. `ai.py` was edited (two small spots) because it is where the lazily computed instance and the first Tutor call live; it is not a protected file and the edit is behaviour-preserving for C1 and for V2 (the 135-prompt digest and the 127-move visual-gate test prove it).
4. I changed two existing C1-area test files (`test_c1_conversation_context.py`, `test_c1_v3_targeted_guidance.py`) but **only** to evaluate C2 under its original version (V2) while keeping the **same pinned digest**; the digest itself did not change, so they now also prove V2 prompts are byte-identical to before. No C1 behaviour or C1 assertion changed.
5. The second-attempt test uses a UUID-aware JSON serializer for the SQLite test database (the stock one cannot store the engine's learner-history snapshot); test infrastructure only.

## 11. Acceptance criteria
| # | Criterion | Result |
|---|---|---|
| 1 | R2C3 replaces the repeated C2.3 example | **Met** |
| 2 | The original contract is preserved | **Met** (byte-identical) |
| 3 | The new contract is independently versioned | **Met** |
| 4 | Existing sessions remain compatible | **Met on SQLite**; not tested on PostgreSQL **[U]** |
| 5 | All affected P2 Tutor contexts free of prohibited answer-bearing information | **Met for concrete values, the authored requirement and the action**; conceptual objective wording is retained by instruction (isolation report §8) — *partially met by that definition* |
| 6 | Judge evaluation remains functional | **Met** (unchanged; full ground truth verified) |
| 7 | Four truncated questions restored | **Met** |
| 8 | Five consolidation improvements remain | **Met** |
| 9 | P3 remains non-interactive | **Met** |
| 10 | All 60 C2 moves pass regression | **Met** (suite, browser walks) |
| 11 | C1, C3, C4 unaffected | **Met** |
| 12 | Research-relevant changes documented | **Met** (§9) |

## 12. Files
**New (source):** `src/solo_harness/studies/controlled_c2_contracts_v3.json`, `src/solo_harness/runtime/c2_answer_isolation.py`, `tools/research/build_c2_contract_v3.py` (plus `runtime/c2_fact_check.py`, dormant, from the earlier Phase 3 step).
**Modified (source):** `runtime/controlled_executor.py`, `runtime/controlled_unified_prompts.py`, `runtime/ai.py`, `runtime/controlled_c2_visuals.py`, `templates/partials/session/parity_grid.html`, `…/parity_grid_styles.html`.
**New tests:** `tests/c2_study_driver.py` (helper), `test_c2_contract_versioning.py`, `test_c2_answer_isolation.py`, `test_c2_question_restoration.py` (plus the earlier `test_c2_phase3_pedagogy.py`, `test_c2_fact_check.py`, `test_c2_tutor_judge_context.py`, rewritten for V3).
**Modified tests:** `test_c2_visual_model.py`, `test_c2_visual_rendering.py`, `test_c2_visual_journey.py`, `test_c1_conversation_context.py`, `test_c1_v3_targeted_guidance.py`.
**Untouched:** the V2 contract, the assessment bank, `engine.py`, `config.py`, `web.py`, `session.html`, and every Master Console file.

## 13. Decisions requested
1. **Isolation scope:** keep the 18-move rule, or restrict to ten you name?
2. **Objective wording on the question turn:** keep as is (current), or withhold all objective text on that turn?
3. Whether the whole-question restoration's added reasoning requests (notably "Why?" in C2.1-M02) are acceptable as an intervention change.
4. When and how to commit, and whether to deploy V3 as the active version for new sessions.
