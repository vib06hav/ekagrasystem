# C2 Content Integrity — Final Report

## Verdict
**Content audit complete — validation gaps remain.** C2's **authored V4 content is mathematically correct and cross-modally consistent** (independently verified, and read back from the browser DOM), and a permanent validation framework now guards it. The **default V3 still carries one critical and ten high fact-selection defects** (immutable; fixed in V4). **Pedagogical and conceptual quality, real-model Tutor/Judge behaviour and learner comprehension are not validated.**

## The screenshot defect — what it was
| Symptom | Cause (evidence) | Status |
|---|---|---|
| Visual `C2.1 · Checking groups · Single vs double` compared two alternative one-bit flips | the **legacy facts-driven card** in the **stale Docker dev build** (no `controlled_c2_visuals.py`, no `c2_grid`, no V3 file in the container); in V2/V3 the facts of C2.1-P3-M02 are two one-flip cases (`100101`, `001101`) | the working tree renders One flip (`100101`, FAIL) vs Two flips (`111111`, PASS) [browser]; the container is stale and was not rebuilt |
| Text called `100101` an even-parity original | **generated Tutor text** — the authored contract is correct (`101101`, four 1s); wrong facts (two one-flip cases) plus a "one flip vs two flips" action invite the confusion (inference; no provider was called) | `verify_claims()` rejects the claim; permanent regression tests; no runtime guard on live output (proposal) |

## Results
| # | Item | Result |
|---|---|---|
| 1 | C2 moves audited | **60** (P1/P2/P3 × C2.1–C2.4 × 5), for each of V2, V3, V4; both assessment banks (3 sets each) |
| 2 | Moves passed (V4) | **60/60 with no critical/high finding** (56 clean PASS, 4 WARN); V3: 44 PASS, 5 WARN, 11 KNOWN-DEFECT; V2: 45, 5, 10 |
| 3 | Moves with critical defects | V4 **0**; V3 **1** (C2.1-P3-M02, the screenshot's move; same in V2) |
| 4 | Moves with high-severity defects | V4 **0**; V3 **10** (C2.1-P1-M02/M04, P2-M02/M04, P3-M03/M04; C2.3-P1/P2/P3-M01; C2.3-P2-M02) |
| 5 | Medium findings | **10** (4 sequencing: corner/'defer intersection' forward references; 6 language/conceptual: terminology drift, odd-parity assertion, dense C2.1-M05 and C2.4-M05, abstract C2.3-P2-M05, 'detects' before defined) |
| 6 | Low findings | **3** |
| 7 | Mathematical correctness | **No error in any authored text, fixed case, visual panel, table or assessment item** [independent math]: 186 frames, 267 grids, 24 tables, 12 fixed-case groups, 45 ones-claims, 63 pass/fail claims, 6 flip transformations, 54 grids and 132 coordinates in text; exhaustive 66-pair detection; pair-count enumeration |
| 8 | Cross-modal consistency | V4: **0** inconsistencies; rendered DOM of all 60 moves re-derived with **0 problems** [browser]; V3: only the registered fact-selection defects |
| 9 | Pedagogical sequencing | one-error assumption explicit before localization; intersection method not before C2.3-M03 (O-3 preserved); non-uniqueness demonstrated before it is asked (V4); forward references to the corner/intersection are medium |
| 10 | P1/P2/P3 consistency | identical example sets and rules across pedagogies; P3 non-interactive (20/20) |
| 11 | Tutor/Judge alignment | facts identical after the reply and a subset at the question stage in 60/60 moves; V4 clean; V3/V2 have the registered defects; real-model behaviour not tested |
| 12 | Assessment alignment | both banks recomputed (0 findings); every assessed objective is taught in all three pedagogies; coverage 7/23 (original), 11/23 (V2); unchanged |
| 13 | Language accessibility | longest sentence 43 words; max 133 learner-facing words; classification by reading: none incorrect, none ambiguous, 2 groups too dense — **not** a comprehension result |
| 14 | Screenshot defect and permanent fix | see above; fix = detector + regression tests + descriptor-structure guard; no content change was needed |
| 15 | Other critical/high | CI-IMM-001…012 in V2/V3 (C2-026/029 foreign case 001101, text cases missing from facts, intersection method in C2.3-M01 facts, R2C3 at C2.3-P2-M02) — all fixed in V4, open in V3 |
| 16 | Automated validator coverage | one command; 10 layers; 50 tests; exit code contract; see the framework report |
| 17 | Regression tests added | 50 (validator) + 9 (browser) = **59**, including 13 contract mutations, 6 rejected + 5 accepted claim phrasings, visual/table/grid mutations, hint and P3 leakage, exit-code and registry tests |
| 18 | Browser verification | 60 V4 moves × 2 stages at two viewports re-derived from the DOM; 10 key visuals × 6 variants for overflow; 60 screenshots; no console errors |
| 19 | Files modified | **none of the existing files** (every Phase 4.4 file is byte-identical) |
| 19 | Files created | `tools/research/c2_content_integrity.py`, `tools/research/c2_known_immutable.json`, `tests/test_c2_content_integrity.py`, `tests/test_c2_content_browser.py`, `docs/audits/c2/content_integrity/` (14 reports + evidence: per-version move tables, inventory, coverage, language, tokens, JSON report, 60 screenshots, hashes) |
| 20 | V2/V3/bank integrity | V2 `c174aee4…`, V3 `e16748d6…`, original bank `43c73759…`, C2_BANK_V2 `cd6a5ec5…`: unchanged |
| 21 | New V4 hash | **none** — V4 unchanged: file `dfb9dc347cc99489fba81a2ef4fc10714c180d54f3f5126761cdd850697b8153`, canonical `75765cdffb847479b2ed619092dfc802e77d2a324773b7acaa43afdc5d5a2a53` |
| — | Full suite (PostgreSQL-gated tests on, disposable DB) | **2336 passed, 12 skipped, 10 xfailed, 0 failed** (+3 tests added afterwards, all passing: the 59 new tests re-run → 59 passed); original e2e **8 passed**; live suite **34 passed** |

## Human review still required (22)
1. An expert in error-detecting codes: conceptual wording of C2.1-M05, C2.3-M03/M05, C2.4-M05. 2. A learning scientist: sequencing, load, SOLO fit, the abstract P2 questions. 3. **Two blind reviewers** for the 44 hints (kit exists). 4. A beginner readability test (the language report is not one). 5. Real-model Tutor/Judge runs (approval gate from Phase 4.4 still open). 6. Owner decisions: rebuild the dev image; V3 vs V4 vs V3.1 for the default; whether to guard live Tutor output with `verify_claims()`.

## Final status
**C2 content integrity: authored V4 content independently verified correct and internally consistent; default V3 has registered, V4-fixed defects; semantic/pedagogical validation, real-model behaviour and learner comprehension remain unvalidated.** Defaults unchanged (V3 + original bank); V4 and C2_BANK_V2 inactive; nothing committed, staged or pushed; no provider call; Docker on 18090 untouched; Phase 5 not started.
