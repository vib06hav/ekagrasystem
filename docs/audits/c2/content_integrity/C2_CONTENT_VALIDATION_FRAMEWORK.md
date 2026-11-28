# C2 Content Validation Framework

## 1. One command
```
PYTHONPATH=src python tools/research/c2_content_integrity.py --version all --out docs/audits/c2/content_integrity/evidence
```
Options: `--version V2|V3|V4|all` (default V3 + V4), `--out DIR` (writes the JSON report, the per-version move tables and a summary), `--write-known` (maintainer action: regenerates the registry of known V2/V3 defects). **Exit status:** `0` only if (a) V4 has no critical/high finding, (b) V2/V3 have no critical/high finding outside the registry `tools/research/c2_known_immutable.json`, and (c) the independent verification of both assessment banks has no finding. Anything else returns `1`; a stale registry entry is reported but does not fail. It is also run as a test (`tests/test_c2_content_integrity.py`, 50 tests), so the normal suite fails when content integrity fails; it cannot be silently ignored.
**Output (summary):** moves audited; PASS / WARN / KNOWN-DEFECT / FAIL per version; findings by severity; blocking categories; unregistered blocking count; stale registry entries; the contract SHA-256; the assessment-bank SHA-256s; the counts of what was verified; the SHA-256 of nine audited artefacts (three contracts, both banks, the visual model, the prompt builder, the V4 builder, the validator itself).

## 2. Layers
| Layer | Checks | Independence |
|---|---|---|
| **MATH** (`check_fixed_cases`, `verify_claims`) | every fixed case (C2.1 frames/flips/ones/result, C2.2 construction + corruption, C2.3 localization + correction, C2.4 two-bit cases, passing affected group, non-uniqueness); every frame/ones/PASS-FAIL/flip/grid/coordinate claim in authored text, action, evidence and hints — and in **any** string passed to `verify_claims` (e.g. a generated Tutor message) | own arithmetic in the file; imports nothing from the runtime parity module or the builders |
| **VISUAL** (`check_visual`, `check_table`) | each panel of the structured visual model recomputed: ones, parity state, check chips, failed groups (0-based), the C2.4 table incl. the enumerated "pairs that fit" | same |
| **XMODAL** (`check_cross_modal`) | panel titles vs changed marks; changed marks vs the valid frame/grid; N-flip text vs panels; frames/grids/cells in text vs visual | same |
| **FACTS** (`check_facts`) | text cases missing from the facts; facts foreign to the pedagogy/move | uses the runtime's `_selected_facts` as the object under test |
| **T/J** (`check_tutor_judge`) | Tutor and Judge prompts built for every move; facts identical after the reply, subset at the question stage | object under test |
| **P3** (`check_p3`) | `compare`, no Ask/Hint/ladder/`?` | — |
| **ORDER** (`check_order`) | a concept (intersection, uniqueness, non-uniqueness, corner) in text, hints or facts before its teaching point; deferrals and previews are medium | table `FIRST_INTRO` (explicit, auditable) |
| **HINT** (`check_hints`) | no frame/grid in a hint; no cell/position the move's question does not give | — |
| **WORDS** | learner-facing sentence length / block size (warnings) | metrics only |
| **ASSESS** (`check_banks`, coverage) | both banks recomputed; every assessed objective taught in every pedagogy | own arithmetic |
| **Browser** (`tests/test_c2_content_browser.py`) | the DOM of every V4 move rebuilt and re-derived (ones, chips, classes, changed marks, titles) | own arithmetic on DOM text |

## 3. What it deliberately does **not** do
It does not prove semantic correctness or pedagogy ("UNVERIFIED (human)" is stamped on every move row); it does not call a model; regular expressions cover the claim shapes present in the content (listed by `verification_counts`), so a novel phrasing could escape — the mutation tests document what is caught. Authored metadata is used wherever it exists (fixed cases, the visual model); text is parsed only for claims that have no structured source. **Smallest schema extension proposed (not applied):** (1) a `claims` array on each move (`{frame, ones, parity, flips:[…]}`), so text checks compare to authored data instead of regexes; (2) a `directives` field separating Tutor instructions ("do not explain intersection") from learner text (CI-LOW-003); (3) an explicit `introduces` / `requires` list of concepts per move to replace the `FIRST_INTRO` table.

## 4. Regression protection (permanent tests)
- The screenshot arithmetic: `100101` called an even-parity/four-1s original → rejected (6 phrasings); correct statements accepted (5); the user's example set (`101101`, `100101`, `001101`, `000101`) verified.
- Text says two bits flipped but the visual shows two alternative single flips → critical; titles vs changed marks; changed marks vs bits.
- Every C2 descriptor (V3, V4, both stages) has the structured `c2_grid` (the legacy facts-driven card cannot render for C2).
- **Mutation tests:** 13 corruptions of the contract's fixed cases (frame, ones count, result, initial frame, corner, complete grid, received grid, failed groups, localized cell, corrected grid, failed columns, passing affected row, non-uniqueness pair) are each detected; table, grid and frame visual corruptions; hint leakage; P3 interaction leakage (4 variants); premature method in facts.
- Exhaustive facts quoted by the audit (all 66 pairs detected; 3-flip counterexample) are tests.
- Registry integrity: V2/V3 may only contain registered defects, and a registry entry that no longer reproduces is reported.
- Exit-code contract: 0 when clean; 1 on an injected V4 finding and on an unregistered V3 finding.
- Hash pins: V2, V3, the candidate bank and the original bank.

## 5. Coverage numbers (this run, V2+V3+V4 together)
980 sentences scanned; 87 frames, 54 grids, 132 coordinates, 52 position lists found; 45 'N ones' claims, 63 PASS/FAIL claims, 6 transformations checked; 186 visual frames and 267 visual grids recomputed; 24 tables; 12 fixed-case groups; all 60 moves × 3 versions in the tables.
