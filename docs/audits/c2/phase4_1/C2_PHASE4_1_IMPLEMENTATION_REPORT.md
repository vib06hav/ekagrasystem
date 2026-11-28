# C2 Phase 4.1 — Implementation Report

*Baseline: branch `integration/c1-master-console`, HEAD `224e86a`. Nothing committed, staged, pushed, merged, reset or stashed. No migration against any existing database (a throwaway PostgreSQL was created, migrated and removed); no Docker rebuild; no provider call. **V4 is inactive. The revised assessment bank is inactive.***
**Labels:** **[V]** verified by test · **[J]** my judgement · **[U]** needs a real model or learners.

## 1. Summary
| Item | Outcome |
|---|---|
| 1. Hint content review | Done — `C2_V4_HINT_CONTENT_REVIEW.md`. 44 levels: 10 authored (approved), **34 new, awaiting your sign-off**; 9 graded "Moderate" leakage, none "High". C2.3-M05's ladder rewritten for its reframed question. |
| 2. C2-026 | **Fixed in V4 only.** Also found and fixed the same defect for P3 (**C2-029**). |
| 3. Three dense moves | Rewritten in V4: ordered, same mathematics, no new interaction, no new move. Word counts: P1-M05 77→89, P2-M05 117→149 (of which +14 are the reframed question), P3-M04 71→70. **They are better ordered, not shorter**, and two are longer (see §4). |
| 4. Prerequisite sequencing | The concept each M05 asks about is now demonstrated first (C2.3: assumption at M03; C2.4: non-uniqueness at M04 / P3-M03), and both P2 questions were reframed to ask only what was demonstrated. |
| 5. Assessment Option A | A separately versioned candidate bank was built and mathematically verified; **not wired, not loadable by the current validator**. Proposal: `C2_ASSESSMENT_V4_PROPOSAL.md`. |
| 6. Research integrity | V2, V3, the active bank, telemetry, scoring, pins and P3 untouched; V4 changes recorded in `C2_V4_RESEARCH_CHANGE_RECORD.md`. |
**Test result:** 2032 passed, 12 skipped, 10 xfailed, 0 failed, with the PostgreSQL-gated tests running; 8 e2e passed (see the test report).

## 2. C2-026 and C2-029 — case selection [V]
**C2-026 (confirmed):** the legacy rule selected cases by substring, so **C2.1-M02 and C2.1-M04 in all three pedagogies** received M05's example frame (`alternative_one_flip_position_1`, 001101) in the Tutor facts and the Judge facts.
**C2-029 (new, found while fixing it):** the same index-based selection mis-served the P3 contrast moves. C2.1-P3-M02 (one flip vs two flips) got only the one-flip cases; C2.1-P3-M03 got only the two-flip case; C2.4-P3-M02 (same row vs same column) got only the same-row case; C2.4-P3-M03 got only the same-column case although its content is the different-rows case; C2.4-P3-M04 (the dense summary) got only the different-rows case. P3's Tutor was therefore told facts that did not match what it must contrast.
**Fix (V4 policy `exact_case_selection`):** an explicit per-(subsection, pedagogy, move) table (`EXACT_CASES` in `controlled_unified_prompts.py`) for exactly the moves that were wrong; every other move keeps the legacy selection.
| Check | Result |
|---|---|
| Tutor facts, all three pedagogies, C2.1-M02 and M04 | M02: only its own case (P3: one-flip + two-flip, its contrast); M04: the three cases compared; **no 001101** |
| Judge facts | same (the Judge prompt uses the same selector); no 001101 in any C2.1 M01–M04 Tutor or Judge prompt, replied or not |
| Authored content and visuals | the V4 authored text of M01–M04 contains no 001101; the visual model (already exact since Phase 2) contains none at either stage |
| Legitimate context kept | M05 keeps the alternative frame (its own example); C2.1-M03 and C2.4 P1/P2 selections are unchanged |
| Generic guard | for C2.1 and C2.4, every case in any move's facts must be shown by that move's own authored text or by an earlier move of the same pedagogy — passes for all 30 moves |
| V3 unchanged | the defect is pinned as the V3 behaviour (a test fails if V3 starts to differ), and V2/V3 files are byte-identical |
Not yet audited: the P3 facts of **C2.2 and C2.3** (selected by key per move number). They may have the same class of problem; I did not review them in this phase. **That is an open question, not a clean bill.**

## 3. Prerequisite sequencing [V + J]
**C2.4-P2-M05** ("what can 2D parity guarantee, and what can it not guarantee?") asked for non-uniqueness before any move showed it. **Fix: demonstrate, then ask.**
- **Demonstration (all three pedagogies, in the move that already shows the different-rows case):** P1-M04, P2-M04 (explanation after the reply) and P3-M03 now say that the same four failed groups would also appear if R1C2 and R2C1 had flipped instead, so the checks show corruption happened but not which two cells changed. The pair is **computed** by the builder (it asserts there is exactly one other pair) and is a fixed fact (`non_uniqueness_demo`).
- **Tutor and visual:** the Tutor receives the fact on those moves (V4 only); the visual adds the same sentence to the move's notes at the complete stage. **At the P2-M04 question turn the fact and the note are withheld** (profile p4 + the existing stage rule), so M04's own question is not answered by it.
- **Question reframed** (the authored hint is untouched and still withheld): from "…what can full 2D parity guarantee, and what can it not guarantee?" to "Looking back at the same-row, same-column and different-row/different-column cases: what does full 2D parity guarantee when two cells flip, and what can the failed checks alone not tell you?" It now asks the learner to recall what was just shown. **It is still one question mark and one response opportunity.**
**C2.3-P2-M05** ("do one failed row and one failed column prove exactly one bit changed?") asked the learner to evaluate an inference never demonstrated in C2 (counterexamples are reserved for C3). **Fix: reframe to the demonstrated concept.** M03 (all pedagogies) now states "The receiver sees only which groups failed, not how many cells flipped." The question became "The failed row and column pointed to R2C3, but what did we have to assume about how many cells flipped for that to be right?": a recall of the assumption that M01 and M03 made explicit. **No C3 content was pulled in.** The M05 fallback (which explains that the pattern alone does not prove the assumption) is unchanged.
**What this changes in demand [J]:** both questions go from *evaluate something unseen* to *recall something just shown* — lower than the earlier relational demand. That is the intent, but it is also a change to what P2 measures at M05: the P2 learner is no longer asked to infer the limitation unaided. The P1 and P3 conditions get the same demonstrations, so content remains equal across pedagogies. P1 and P3 M05 moves are unchanged except the P1-M05 rewrite below.

## 4. The three dense moves — before and after [V]
Same mathematics (checked by tests against the V3 text and the V4 text), same objectives, same response policy, no added learner interaction, move count 60.
| Move | Words before → after | What changed |
|---|---|---|
| C2.4-P1-M05 | 77 → 89 | Three numbered points in order (arrangements → detection guarantee + single-parity contrast → why detection is not location, pointing back to the demonstration at M04 and contrasting with C2.3). Longest sentence 36 → 31 words. Action and evidence rewritten to describe the three steps. |
| C2.4-P2-M05 | 117 → 149 | Reframed question (+14 words). Fallback now takes the points "First / Second / Third", with the third pointing back to the previous case. Longest sentence 60 → 50. |
| C2.4-P3-M04 | 71 → 70 | Each arrangement's outcome stated in turn, then the guarantee. Longest sentence 32 → 30. No limitation stated here (it is P3-M05's content). |
**Honest assessment:** the moves are *ordered*, with shorter sentences, but **two of them are longer in total** because the content that M05 used to have to *introduce* is now referenced, while the demonstration itself moved into M04/P3-M03 (each gained one sentence). The cognitive-load effect of that redistribution is a judgement **[J]**, untested with learners **[U]**. **Visualisation:** the existing summary table (arrangement, flipped cells, failed groups, and—after the reply—detection and "explanations that fit this pattern") is reused unchanged for P1/P2-M05 and P3-M04; the V4 improvement is the demonstration note at M04 / P3-M03 (above). I did not redesign the table.
Full before/after text of every changed field (20 distinct changed fields across 10 moves) is in `evidence/before_after.md`.

## 5. Assessment Option A
See `C2_ASSESSMENT_V4_PROPOSAL.md`. Built and verified: `src/solo_harness/studies/c2_assessment_bank_v2_candidate.json` (builder `tools/research/build_c2_assessment_bank_v2.py`, `--check`). The active `C2.json` is byte-identical (`43c73759…`). The candidate cannot be activated by accident: it is outside the v0.5 study tree, the runtime references nothing named for it, and the current validator rejects its schema and set ids (tested).

## 6. Research integrity [V]
V2 `c174aee4…` and V3 `e16748d6…` are byte-identical; active contract is V3; the active bank is unchanged; scoring/pass rule/telemetry/session pins/P3 interaction conditions unchanged (the new tests check P3 has no response policy change and no `Ask`). Protected files byte-identical to the baseline recorded at the start of this phase (306-line diff; Master Console files unchanged).

## 7. Files
**New:** `controlled_c2_contracts_v4.json` (rebuilt; hash below), `c2_assessment_bank_v2_candidate.json`, `tools/research/build_c2_assessment_bank_v2.py`, `tests/test_c2_phase41_corrections.py`, `tests/test_c2_assessment_bank_v2_candidate.py`, `docs/audits/c2/phase4_1/*`.
**Modified (V4-gated, V2/V3 behaviour unchanged):** `tools/research/build_c2_contract_v4.py`, `runtime/controlled_unified_prompts.py` (exact case selection, demonstration fact), `runtime/controlled_c2_visuals.py` (V4 demonstration notes), `runtime/c2_answer_isolation.py` (profile p4 for C2.4-M04), `tests/test_c2_hint_ladder.py` (allow-list now declared per field; two assertions updated), `tests/test_c2_phase4_assessment_alignment.py`, `docs/audits/c2/phase4/evidence/propose_assessment_items.py` (revised parallelism rules).
**V4 hash:** contract `410761e4b8f01a606f0ecb6431e96f682e14bf265650530fbfaaf0acaa4171d8`; file `61af0187…`. **Candidate bank:** `cd6a5ec5…`.

## 8. Limitations and open questions
1. No real model was run: whether the reframed questions elicit better answers, whether the Tutor delivers the demonstration, and whether hints are faithful are **[U]**.
2. C2-029 may extend to C2.2/C2.3 P3 facts (unaudited).
3. The 34 hint texts and the reframed questions are mine; they need your review.
4. The P2 reframing lowers the demand at two moves; decide whether that is the measurement you want.
5. The new demonstration sentence is a content addition to six moves (P1/P2-M04, P3-M03 of C2.4; M03 of C2.3 in three pedagogies): equal across pedagogies, but it is new content relative to V3 data.
6. Phase 4's open items remain: C2-005, C2-013, C2-010 (partly), C2-015.
