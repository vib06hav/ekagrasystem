# C2 Language and Beginner-Accessibility Audit

**Evidence categories.** Numbers below are **automated measurements** (word counts, sentence lengths, first-use scan). The **clarity classifications are my reading** of the text — *not* a validated readability or comprehension result and not human expert review. **[not yet validated]:** whether real beginners understand the wording.

## 1. Automated measurements (`evidence/c2_language_metrics_V4.md`)
Learner-facing text per move (for P2 the Ask and the Fallback explanation; the Hint is delivered separately): mean **45.6** words, maximum **133** (C2.4-P2-M05), longest single sentence **43** words (no sentence exceeds the 45-word review threshold). Longest blocks: C2.4-P2-M05 (133), C2.4-P1-M05 (~95), C2.3-P2-M05, C2.2-P2-M04.
**First use of key terms (per pedagogy, V4):** *payload* at C2.1-M01 (explained in the same sentence); *detect/violation* at C2.1-P2-M02 and C2.1-P3-M03 but *defined* only at C2.1-M05; *localization / correction* first at C2.1-M05 (P1, P2, P3) together with their definitions; *checking bit/cell* at C2.2-M01 (P1, P2) with explanation, at M03 in P3; *corner* previewed at C2.2-P2-M01 and P3-M02, explained at M04; *assumption* at C2.3-M01 (P2) / M03 (P1) / M05 (P3, though the conditional "if exactly one bit flipped" is stated at P3-M03).

## 2. Classification per move (reading)
| Classification | Moves |
|---|---|
| **Clear** | all C2.1-M01…M03 (every pedagogy); C2.2-M01…M03; C2.2-M05; C2.3-M01…M04; C2.4-M01…M04 (P1, P3); all P3 moves except those below |
| **Needs minor clarification** | C2.1-M02/M03 ('detects a violation' before it is defined); C2.1-M04 ('for either parity convention' without an odd-parity example); C2.2-P2-M01 and C2.2-P3-M02/M03 (corner preview); C2.2-M04 (R-C labels for six kinds of cell in one sentence); C2.4-P2-M01…M04 (question + hint + fallback are individually clear, but the explanation blocks run 45–55 words) |
| **Too dense** | C2.1-M05 (three definitions in one sentence, all pedagogies); C2.4-P1-M05 and C2.4-P2-M05 (three ordered points, 133 words in P2) |
| **Conceptually ambiguous** | none found; C2.3-P2-M05's question is abstract for a beginner (CI-LANG-005) but not ambiguous |
| **Incorrect** | none |
## 3. Terminology consistency
'corruption', 'flip', 'error', 'changed bit', 'violation', 'failed check', 'invalid frame' are all used for related but different ideas (CI-LANG-001). 'Row parity' (a bit) and 'row check' (its test) alternate in visual headers (CI-LOW-002). 'Detection / localization / correction' are the stable technical triad and are used consistently once introduced.
## 4. What a beginner can say after C2 (target statements) [reading]
What is transmitted (frame / grid with check bits): stated at C2.1-M01 and C2.2-M04. What the receiver receives: C2.1-M01 fallback, P3-M01, C2.3-M01. What it checks: the count of 1s per group (C2.1, C2.2-M05). What the check reveals: pass/fail per group; a failed group's location only under the one-error assumption (C2.3). What it cannot reveal: which bit (single parity), that a PASS means no error (C2.1-M03), which two cells flipped (C2.4-M04/M05). All five are present for all three pedagogies.
## 5. Decisions
No rewriting: the content is precise and arithmetically correct; the findings are small and listed (CI-LANG-001…006, CI-LOW-001…003) as proposals for a human editor. **Not changed** (no speculative medium/low edits).
