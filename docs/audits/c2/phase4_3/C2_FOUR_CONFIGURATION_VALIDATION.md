# C2 Four-Configuration Validation (Phase 4.3)

| | Teaching contract | Assessment bank |
|---|---|---|
| **A** | V3 | Original bank (`C2_BANK_V1`) |
| **B** | V3 | `C2_BANK_V2` |
| **C** | V4 | Original bank |
| **D** | V4 | `C2_BANK_V2` |
**Labels:** **[T]** engine-level automated test with the scripted provider (real engine, SQLite) · **[B]** live app + real Chrome + deterministic stub provider (disposable PostgreSQL) · **[N]** not verified. **None of this is real-model or real-learner validation.** "Default" = A; no configuration other than A is active for ordinary sessions.

## 1. Required checks per configuration
| # | Check | How it is verified | A | B | C | D |
|---|---|---|---|---|---|---|
| 1 | Correct contract resolved | pin `teaching.contract_id`; bound rows of every C2 subsection row used | [T][B] | [T][B] | [T][B] | [T][B] |
| 2 | Correct contract hash recorded | pin `contract_sha256` = registry = recomputed canonical hash; ledger `contract_sha256`; Tutor trace `pilot_contract_sha256` | [T][B] | [T][B] | [T][B] | [T][B] |
| 3 | Correct bank resolved | pin `assessment.bank_version`; blueprint passed to the freeze | [T][B] | [T][B] | [T][B] | [T][B] |
| 4 | Correct bank hash recorded | pin and frozen metadata `assessment_bank_sha256` = registry (`43c73759…` / `cd6a5ec5…`) | [T][B] | [T][B] | [T][B] | [T][B] |
| 5 | Correct set id | `C2-SET-*` for the original bank, `C2B2-SET-*` for V2 (frozen metadata) | [T][B] | [T][B] | [T][B] | [T][B] |
| 6 | Frozen assessment snapshot | public/private/metadata/fingerprint stored once; MCQ3 options are grids only under V2 | [T][B] | [T][B] | [T][B] | [T][B] |
| 7 | Tutor receives the pinned contract | every C2 Tutor prompt contains the pinned canonical hash and not the other version's; live stub echoes `contract=<hash prefix>` | [T][B] | [T][B] | [T][B] | [T][B] |
| 8 | Judge receives the pinned contract | no Judge prompt contains the other version's hash [T]; the Conversation Judge uses the same bound row as the Tutor | [T] | [T] | [T] | [T] |
| 9 | Visual model uses the pinned contract | `active_move(...)["contract_id"]` = pinned for every row; V4-only demonstration notes exist only under V4 (Phase 4.2 browser tests) | [T] | [T] | [T] | [T] |
| 10 | Session resume preserves both versions | fresh `SessionRuntime`/`AIExecutionRuntime`; page reload in the browser | [T][B] | [T][B] | [T][B] | [T][B] |
| 11 | Assessment reload preserves the frozen bank | snapshot byte-identical after expiring the ORM state and re-reading; live page options identical after reload | [T][B] | [T][B] | [T][B] | [T][B] |
| 12 | Changing the global default does not alter the session | `ACTIVE_CONTRACT_ID["C2"]` set to the OPPOSITE version for the whole run | [T] | [T] | [T] | [T] |
| 13 | No automatic fallback | unknown/invalid versions fail (security report); a pinned session whose artifact changed refuses | [T] | [T] | [T] | [T] |
| 14 | P3 remains non-interactive | all 20 P3 moves `compare`, no hint ladder, no question; engine plays P3 under C and D; live: Next available with no reply, no question/hint text, **zero learner messages** after three walked moves | — | — | [T][B] | [T][B] |
| 15 | V4 hint ladder only under V4 | Tutor prompts carry `hint_policy` iff V4; live: V4 delivers HINT1 (then HINT2) after a "not sure" reply, V3 gives none | [T][B] | [T][B] | [T][B] | [T][B] |
| 16 | Second attempt keeps both identities | a failed attempt opens a second one: its rows bind to the pinned contract; the second freeze carries the same bank identity | [T] | [T] | [T] | [T] |

## 2. Cross-combinations (genuine independence)
- **B (V3 + V2):** runs without V4 anywhere: no V4 hash in any prompt, no `hint_policy`, MCQ3 grids present. [T][B]
- **C (V4 + original):** runs without C2_BANK_V2: hints present, original MCQ3 text options, no grid markup, bank hash `43c73759…`. [T][B]
- A request for V4 alone yields bank `C2_BANK_V1`, a request for V2 alone yields V3 (`test_the_two_factors_are_independent…`). [T]

## 3. Notes and limits
- Engine-level runs (≈20 moves × 4 configurations, plus second attempts) took the scripted provider path; the live runs exercised the first moves, P3 walks, direct-assessment pages in six viewport/theme variants and one complete P3 section → PAAS → real freeze (configuration D). A complete live walk of every move of every configuration was **not** performed [N].
- **L-1 (documented limit):** rows the engine creates *after* the session is pinned (a second attempt's subsection rows) are created bound to the global default and are rebound to the pin at their first use, before any Tutor turn; until then the stored binding of those unused rows shows the global contract. No used row was ever found on another version.
- No real Tutor/Judge model was called [N]; hint faithfulness, tutoring quality and Judge agreement are unknown.
