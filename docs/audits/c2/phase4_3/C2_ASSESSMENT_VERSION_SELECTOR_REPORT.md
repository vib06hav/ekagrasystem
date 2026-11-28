# C2 Assessment-Bank Selector Report (Phase 4.3)

**Labels:** **[T]** automated test · **[B]** real browser (live app, deterministic stub) · **[J]** judgement · **[N]** not verified.

## 1. Design
| Element | Implementation |
|---|---|
| Registry | `research_versions.ASSESSMENT_BANKS`: `C2_BANK_V1` (original, default; pinned `43c73759…`, schema `…bank.v1`) and `C2_BANK_V2` (candidate; pinned `cd6a5ec5…`, schema `…bank.v2`). Phase 4.2's `fixed_assessment` loader/validator are reused, not duplicated |
| Validation (`verify_bank`) | known version → for V2: package file read, hash = pin, `validate_c2_bank_v2`; for the original bank: the compiled study's recorded source hash = pin, `validate_fixed_bank`, schema = expected. The original bank's file is never read at selection time and is never modified |
| Failure | `UNKNOWN_ASSESSMENT_BANK`, `BANK_ARTIFACT_MISSING`, `BANK_HASH_MISMATCH`, `BANK_SCHEMA_INVALID`, `UNAUTHORIZED`. **No fallback** to the original bank when an experimental bank fails |
| Independence | the bank is chosen separately from the contract; neither function takes the other as input (a V4 request does not pull in V2 and vice versa) [T] |
| Pinning | recorded in the session pin (bank version, schema, SHA-256, selection timestamp) |
| Freeze | `ai._freeze` (and the Master Console's direct-assessment path) pass the session's pinned bank to `construct_fixed_assessment` through `blueprint_with_pinned_bank`; a blueprint naming a different bank is refused; the frozen package must carry exactly the pinned identity (`check_frozen_matches_pin`, which also guards the original bank's source hash) |
| Frozen metadata | Phase 4.2 fields (`assessment_schema_version`, `assessment_bank_version`, `assessment_set_id`, `assessment_bank_sha256`, `assessment_bank_status`, `fixed_bank_source_hash`) **plus** `research_configuration_id` and `assessment_bank_selected_at`; the snapshot identity is `frozen_package_fingerprint` |
| Unchanged | candidate content and answers, original `C2.json`, scoring, pass threshold, randomization (per-learner option shuffle), progression, timing |
| Scope | only C2 blueprints are affected; C1/C3/C4 freezes are untouched [T] |

## 2. Evidence
| Claim | Evidence |
|---|---|
| The four configurations freeze the right bank, set id prefix (`C2-SET-` / `C2B2-SET-`), hash, schema and configuration id, via the real engine freeze path | [T] `test_assessment_freezes_the_pinned_bank_…` (A–D) |
| Reload with fresh runtime objects leaves the frozen snapshot byte-identical; a **second attempt** keeps the same bank identity and contract binding | [T] same test |
| Direct-assessment mode pins and freezes the chosen bank; C3 is unaffected | [T] |
| A pinned session cannot switch bank (re-pin refused; conflicting blueprint refused) | [T] |
| Original-bank source-hash mismatch, invalid schema, candidate hash mismatch, missing candidate, invalid candidate schema are refused | [T] |
| Live: the assessment page shows the pinned bank; V2 shows four aligned MCQ3 grids, the original shows none; no overflow at desktop/390/360 in light and dark; reload shows the same frozen options; a submitted attempt is judged by the stub and the second attempt stays on the pinned versions | [B] see the live report |
| Not verified | [N] difficulty/validity of V2 on learners; real Judge agreement; any pass-rate claim |

## 3. Limits
1. The candidate is read from the package at freeze (hash-pinned), not embedded in the compiled study (a Phase 4.2 decision, unchanged).
2. Sessions created before Phase 4.2 carry no bank-identity metadata; by the documented convention that means "original bank", which the actual snapshot supports (`fixed_bank_source_hash` = `43c73759…`). Nothing was rewritten.
3. The ordinary participant route is not given a selector; ordinary sessions use the original bank exactly as before.
