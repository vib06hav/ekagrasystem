# Free-Prose Answer Leakage Audit (Objective B)

Label legend used throughout: **[AUTO]** verified by automated tests · **[SRC]** verified by source inspection · **[INF]** inferred · **[HUMAN]** requires human review · **[MODEL]** requires real-model testing · **[LEARNER]** requires learner evidence.

## Reproduce
```
cd ekagra-c1-console
PYTHONPATH=src python tools/research/c2_leakage_audit.py --out docs/audits/c2/phase4_6/evidence
PYTHONPATH=src:. python -m pytest tests/test_c2_phase46_leakage.py -q
```
Cases: `tools/research/c2_leakage_set.py` (hand-authored; labels are first-principles judgements, not validator output). Tests: `tests/test_c2_phase46_leakage.py`.

## What "leakage" means here
Text that gives the learner the result a guided (P2) question asks them to work out, or content a *later* move teaches, before the point the design allows. Legitimate teaching (P1 worked examples, P2 explanation after an answer, P3 comparisons) is **not** leakage and must never be blocked.

## Mechanisms that exist (Phase 4.5 + this phase)
| Mechanism | Scope | Status |
|---|---|---|
| `protected` tokens (frames, grid rows, cell labels that appear only in a later move or only in a P2 Fallback) | all pedagogies | Phase 4.5 |
| `protected_rules` (conceptual rule asserted in the P2 Fallback) | P2 question/hint stage | Phase 4.5 |
| **`protected_answers`** — a *true* count / parity / pass-fail / failed-group / cell claim equal to one the Fallback states and the authored question, hint and hint-ladder do not | P2 question/hint stage only | **new (Phase 4.6)** |
| P3 question block | P3 moves | Phase 4.5 |
| Future-tense group claims ("row 1 and column 2 *will* fail") now recognised | all | **new** |

No keyword list or semantic filter was added. The new rule fires only for a verified-true claim that equals a result the Fallback states.

## Taxonomy and measured detectability  [AUTO — synthetic, hand-authored cases]
28 leak cases and 12 legitimate cases were run; in addition all 84 authored P2 question stems, authored hints and hint-ladder levels were swept.

| Type | Leak | Blocked | Missed | Detectability |
|---|---|---|---|---|
| L1 Direct answer before attempt | 5 | 3 | 2 | **Partial** — detected when the answer is a frame/cell/result the validator can bind; "each column needs a parity bit of 1" and "row 101 needs a 0" are not |
| L2 Answer via explanation | 2 | 1 | 1 | Partial — detected as a rule; "after the flip the frame has three 1s" has no frame to bind to |
| L3 Critical rule in advance | 3 | 2 | 1 | Partial — only rules in the table; "the intersection only locates the cell if exactly one cell flipped" is missed |
| L4 Numeric result | 3 | 1 | 2 | **Weak** — only when tied to a named frame ("111111 has six 1s") |
| L5 Row/column/intersection | 4 | 3 | 1 | **Mostly detectable** — failed groups and cell labels; a cell *described* ("second row, third column") is missed |
| L6 Hint strength | 3 | 1 | 2 | **Weak** — "Row 1 and column 2 will fail" caught; wording that states the rule or the repair is not. **All 10 withheld authored hints are delivered (0/10 flagged)** |
| L7 Answer via worked example | 2 | 2 | 0 | Detectable when the example's frame/grid is protected |
| L8 Later-move content | 4 | 4 | 0 | Detectable (tokens) |
| P3 interaction | 2 | 2 | 0 | Detectable (any `?`) |
| Legitimate teaching (P1 worked example, P2 question, post-answer explanation, hints from the contract) | 12 | **0 blocked** | — | no false blocks |
| Authored questions/hints (84) | — | **0 blocked** | — | no false blocks |

Totals: **19 of 28 leaks blocked (68%)**; 9 not detected (listed in the test as the documented set); 0 of 12 legitimate cases and 0 of 84 authored texts blocked.

## Documented undetected set (pinned by `test_undetected_leaks_are_exactly_the_documented_set`)
`d4 d5` numeric results in words · `x2 n2 n3` true results with no bindable frame · `r2` assumption paraphrase · `i3` described cell · `h1 h2` hint-strength wording. If coverage improves the test fails until this list (and this report) are updated.

## Pedagogy-specific findings
* **P1** keeps its worked-example structure: the P1 worked-example sentences (p1, p2) are untouched; only later-move content is flagged. [AUTO]
* **P2**: question stems and every hint-ladder level pass at their stage; answer disclosure at question/hint stage is blocked when it is a recognised result. Hint *strength* (is the final hint too revealing?) is **not** machine-assessable here → needs the blind hint review (HINT_REVIEW_SHEET.md). [HUMAN]
* **P3** remains non-interactive: any question is blocked. P3 content leakage is mostly moot (P3 is a comparison); the risk is the Tutor adding a question. [AUTO]

## Risks introduced by the new rule (must be weighed before `enforce`)
1. At *hint* stage (learner replied, `ready_for_judge` false) a Tutor that confirms a correct partial answer with the exact Fallback result ("right — 100101 has three 1s") would be treated as premature → correction → possible hold. Whether that is desired depends on the owner's reading of the hint ladder. **Decision needed** (OPEN_ISSUES #4). Recommended: run `observe` first and review `PREMATURE` rows. [INF]
2. All results are on synthetic text. Whether a real model leaks in patterns outside the tested ones is unknown. [MODEL]

## Not claimed
No claim that leakage is "solved". The honest statement is: token- and result-level leakage tied to a named frame, grid or cell is largely caught; leakage expressed as prose about quantities, assumptions or hint strength is not.
