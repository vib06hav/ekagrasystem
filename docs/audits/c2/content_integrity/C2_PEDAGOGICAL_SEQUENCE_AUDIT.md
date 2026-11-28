# C2 Pedagogical Sequencing and Learning-Progression Audit

**Labels:** **[programmatic]** concept-order checks (first use of a concept in authored text, hints and Tutor/Judge facts vs its teaching point) · **[source]** my reading · **[judgement]** · **[not yet validated]** learner comprehension and SOLO attainment (needs learners).

## 1. Concept-introduction invariants enforced by the suite [programmatic]
| Concept | Earliest permitted point (every pedagogy) | V4 | V3 |
|---|---|---|---|
| row/column **intersection** method | C2.3-M03 (text, hints, facts) | clean; C2.2-P3-M05 text says "defer intersection" (deferral; medium) | **C2.3-M01 facts** carry the method in all pedagogies (3 findings, CI-IMM-009…011) |
| **non-uniqueness** ("same failed groups also fit…") | C2.4-M03 (P3) / M04 (P1, P2) | clean | not demonstrated before M05 |
| **corner** bit | C2.2-M04 | forward references at C2.2-P2-M01 and P3-M02/M03 (CI-V4-001…003, medium: previews, no explanation) | same |
| **uniqueness of localization** | C2.4-M03 | clean | clean |
| answer-bearing facts shown to a pedagogy before its move | never | 0 | C2.3-P2-M02 gets R2C3 (CI-IMM-012) |

## 2. Subsection-by-subsection [source + judgement]
- **C2.1 (single parity).** The learner meets the complete frame before any flip (M01), one flip with detection (M02), two flips that pass (M03), the general odd/even pattern (M04), then detection/localization/correction (M05). Understanding of single parity precedes its limitations ✓. Weaknesses: odd parity is asserted not shown (CI-LANG-002); M05's three definitions in one sentence (CI-LANG-003).
- **C2.2 (2D construction).** Motivation (M01) → row bits (M02) → column bits (M03) → corner and assembly (M04) → receiver check of a corrupted grid (M05). Application (M05) comes after explanation; M05 deliberately stops before localization ✓. The corner is previewed early (medium).
- **C2.3 (localization).** V4: assumption (M01), failed groups (M02), intersection (M03, with "receiver sees only which groups failed, not how many flipped"), reversal (M04), conditional consolidation (M05). The one-error assumption is explicit **before** localization is taught ✓; the intersection method is taught at its intended point, **not earlier** (O-3 preserved: `test_c2_phase43_o3_sequence.py`, 26 tests) ✓. P2-M05 asks only what was demonstrated (the assumption).
- **C2.4 (two-bit limits).** Single parity's blindness (M01) → same row (M02) → same column (M03) → different rows/columns plus the other pair that fits the same failed groups (M04) → consolidation (M05). The limitation the learner must reach in M05 is **demonstrated first** in V4 ✓ (in V3 it is asserted). Nothing implies 2D parity detects or corrects "every" two-bit error beyond the verified detection guarantee; unique localization/correction is explicitly denied.

## 3. Progression, load and repetition [judgement]
Complexity rises smoothly: 6-bit frame → 2×3 data block → 3×4 grid → one flip → two flips. No abrupt jump was found. Largest learner-facing blocks: C2.4-P2-M05 (133 words), C2.4-P1-M05 (3 numbered points), C2.3-P2-M05 (abstract question). Repetition is deliberate (one running example per subsection) and low-risk (CI-LOW-001). Explanation always precedes application; application precedes the assessment (all assessed objectives are taught by moves in all three pedagogies; see the assessment audit).

## 4. SOLO alignment
The moves' intended levels (U→M across C2, with relational content only reserved for C3) are consistent with what the learner does: recall/apply a rule (M01–M03), generalise across cases (M04, multistructural), compare and state limitations (M05). **I did not assign SOLO levels from wording**: I compared each move's required learner action with the objective statements. A relational demand does appear in C2.3-M05 and C2.4-M05 ("what the checks alone cannot tell you"), which the contract already marks as the consolidation; whether learners reach it is **empirical** [not yet validated]. No research-design change is proposed.

## 4b. Proposed (not applied) changes
1. Define 'corruption / flip / error / violation' once (C2.1-M01) and use them consistently. 2. Add one odd-parity example or soften "for either convention" at C2.1-M04. 3. Replace the corner preview at C2.2-P2-M01 with "a shared checking cell" until M04. These are medium items; **none was applied** (no speculative edits to content that passes every correctness check).
