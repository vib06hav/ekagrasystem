# Open Issues and Decisions (Phase 4.6)

## A. Decisions that genuinely need the research owner
| # | Decision | Why it matters | My recommendation (not enacted) |
|---|---|---|---|
| 1 | **Validation mode for the first real-model session** (`observe` vs `enforce`) — `enforce` is currently the code default for C2 | Real extraction recall is unmeasured; `enforce` can hold a turn on a wrong verdict or on a premature-result rule | Start with `EKAGRA_TUTOR_CLAIM_VALIDATION=observe`; review non-`DELIVERED_ORIGINAL`/`OBSERVE_ONLY` rows; only then enforce. (Note: the default is `enforce` — it takes effect for any C2 session in any environment that does not set the variable. If you want the default to be `observe`, that is a one-line change I did not make because it alters Phase 4.5 behaviour.) |
| 2 | **Real-model replay for extraction accuracy** — provider, model, credential source, max calls, budget | Synthetic metrics are not real-model metrics | A small recorded-output replay (e.g. ≤ 100 Tutor turns across P1/P2/P3 with no real learners), run by you |
| 3 | **Provide independent reviewers** for the three review instruments | Nothing in the human-review category has been done | 2 content experts, 2 hint reviewers (+1 tie-break), 3–5 beginners |
| 4 | **Hint-stage reveal policy** — may the Tutor confirm a learner's correct partial answer with the exact result before `ready_for_judge`? | The new `protected_answers` rule treats that as premature (risk: holds on benign confirmations) | Decide from the hint-ladder design intent; until then use `observe` |
| 5 | **Assessment alignment:** is SUB1's top band meant to require "a two-bit pattern is not uniquely localised" (K6)? | V3-P2 never teaches K6 and V4-P2 states it only in a Fallback | Expert ruling; if yes, a V4 *revision* (not V3) or a rubric note is needed |
| 6 | **Export schema version:** bump `EXPORT_SCHEMA_VERSION` 1.5 → 1.6 for the new optional section? | Existing test pins 1.5; section is self-versioned | Bump when the first real validated session is exported |
| 7 | **Original bank Set A MCQ1 reuses the taught example** (frame 101101, flips 2 & 5) | Recall vs reasoning; confounds P1/P3 (which show it verbatim) | Configurations A/C use this bank unchanged (immutable); record the caveat in the analysis plan, or prefer V2 bank for comparisons of understanding |
| 8 | Whether V4 (hint ladders, case-selection corrections) and `C2_BANK_V2` become pilot conditions | Still inactive by design | Not before items 1–5 |

## B. Open technical issues (no decision needed, not fixed)
1. **Extraction recall** on synthetic hold-out is 85.7% and on the tuned main set 81.8%; free-prose leakage detection is 19/28. Both are *known limits*, not defects found in production.
2. `rule` table is small and English-only; "if X then Y" generalisations are handled only for the pass-implies-no-error pattern.
3. The browser race (BROWSER_RACE_INVESTIGATION.md) was root-caused by inspection and fixed in the test; the original failure was never reproduced.
4. `research_export` already emits full prompts/response texts and `provider_request_id` in existing sections; not audited, not changed.
5. Pre-Phase-2 (V2, `c2_grid`-less) persisted descriptors no longer render a visual (Phase 4.5 decision, still stands).
6. The Docker dev service on 18090 is a pre-Phase-2 build; no browser validation of the new visual identity attributes or of a held turn has been done (deliberately untouched).
7. A claim-validation hold needs **staff** action to retry (`authorized_requeue`); there is no operator UI text for "validation hold" beyond the generic technical-hold state. [tested: learner-side retry is refused; staff requeue succeeds]

## C. Not done on purpose
Real-model testing; real learners; V4/`C2_BANK_V2` activation; global `enforce`; teaching-content rewrite; any change to V2/V3, the two banks, thresholds, SOLO progression, pedagogy allocation or the 60-move structure; Docker/18090; git operations.

---
## Errata (added in Phase 4.7)
Decision #5 (SUB1 top band / K6) and decision #7 (reused example) rested on statements corrected in `ASSESSMENT_ALIGNMENT_AUDIT.md` (see its errata). They are superseded by `../phase4_7/SUB1_ALIGNMENT_DECISION_MEMO.md` and `../phase4_7/ASSESSMENT_EXPOSURE_ANALYSIS.md`.
