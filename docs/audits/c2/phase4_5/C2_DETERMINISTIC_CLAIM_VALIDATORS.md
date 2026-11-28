# C2 Deterministic Claim Validators (Workstream D)

Evidence class: **deterministic** (pure functions, no model). Code: `runtime/c2_math.py` (arithmetic), `runtime/tutor_claims.py` (`_verify_one`, `_verify_group_status`).

| Validator | What it checks | Source of truth |
|---|---|---|
| Frame arithmetic | "N ones/zeros", "even/odd number of ones", "even/odd parity" for a named 6-bit frame | recomputed from the frame text |
| Check result | "passes / fails / valid / violates" for a named frame | recomputed even-parity rule |
| Role | "X is the original/valid frame", "received frame X" | contract `base_frame` + case list |
| Transformation | "X becomes Y", "positions p,q flipped", "N bit flips", "position p changed from a to b" | bit diff; frames in the sentence (any pair or vs. valid frame) |
| Position convention | positions 1–6, left to right; cells `R<r>C<c>` 1-based, grid 3×4; out-of-range ("position 9", "R5C9") | convention constants |
| 2-D parity | "row/column n has k ones", "rows … / columns … fail/pass", intersection cell, correction cell, "valid/corrected grid is …" | recomputed from the grid in the sentence, else the *current subsection's* grid |
| Detection limits | 13 recognised rules (e.g. single parity misses even flips; 2D detects every two-bit pattern but cannot correct them; one failed row + column does not *prove* one error; passing ≠ error-free) | exhaustive/parity model, encoded truth table |
| Claim-to-evidence | counts/positions tied to the current cases when no frame is named | `Evidence.cases` |

## Permanent regression
`100101` claimed to have four 1s / even parity / pass → three CONTRADICTED claims → action CORRECT. Tests: `test_screenshot_regression_100101_four_ones_even_parity_is_contradicted` (all three contract versions, three moves).

## Precision work done in this phase
A false-positive sweep over all 180 authored messages (60 moves × V2/V3/V4) initially flagged 11–12 per version; fixed: position-list parsing of "3, 1→0", comparison of two corrupted frames, "inability/unable" negation, refuting prefixes ("Unsupported: …"), quoted questions, clause-crossing rule matches ("… fail and an even number leaves it satisfied"), "one check" mis-read as "one-parity-check", double negation in "does not detect". Final sweep: **0 / 180 blocked** (`tools/research/c2_runtime_validation_check.py`).

## Known weaknesses (honest)
* Regex extraction is English-only and pattern-based: a claim phrased outside the recognised patterns is not extracted (it is *absent*, not "verified").
* "Any frame pair in the sentence" matching can accept a wrong position list that happens to equal some other pair's diff.
* Conceptual rules are a fixed table; novel false concepts are not caught.
