# C2 Contract Versioning Report

*Side-by-side, versioned C2 contracts. Branch `integration/c1-master-console`, HEAD `3a3da19`; the work is uncommitted. No database migration was run and no schema changed.*

**Labels:** **[V]** verified by a test or a direct measurement in this phase · **[I]** inference · **[U]** not tested.

## 1. Identities

| | Contract id | Contract hash (SHA-256 of the canonical JSON; what sessions record) | File | File SHA-256 (raw bytes) |
|---|---|---|---|---|
| **Old (preserved)** | `EKAGRAAI_CONTROLLED_C2_V2` | `11f96f6c7f717898c44df5a6812b1caaae758770b0a2f6d64a4cbe8bc15df45a` | `controlled_c2_contracts.json` | `c174aee42768504036fe3e027754c32d82ace14e03b6032a284eae02293068dd` |
| **New (active for new sessions)** | `EKAGRAAI_CONTROLLED_C2_V3` | `e81e7e6a7300e5c9f789ab2b23d875025c0f68544b0de4deeb1ef165a4648092` | `controlled_c2_contracts_v3.json` | `e16748d69f0f441e5a376a51b10b49086bf20d58761b283314d093644ef3c384` |
| Assessment bank (unchanged) | n/a | n/a | `11_FIXED_ASSESSMENTS/C2.json` | `43c737592c17ba97a3d3263e0449345d8e66fbe2677b938e3adc4aeed792f7c4` |

- **V2 is byte-identical [V].** `git status` shows the file unmodified; a test pins its raw-byte hash and its contract hash. Its hash is also what every previously persisted session recorded.
- **V3 is generated, not hand-edited [V].** `tools/research/build_c2_contract_v3.py` builds it from V2; a test proves the file equals the builder's output, so V3 is always "V2 plus the approved changes".

## 2. What changed from V2 to V3 [V]

A structural diff (23 differing leaves) matches an explicit allow-list exactly; nothing else differs.

| Group | Fields |
|---|---|
| Identity / metadata | `contract_id`; added `supersedes`, `prompt_policy`, `v3_changes` |
| **C2-004 fixed case** | `fixed_cases.C2.3.receiver_corruption` → `changed_position` R1C2→**R2C3**; `received_grid` 1110/0101/1111→**1010/0111/1111**; `failed_groups` R1,C2→**R2,C3**; `fixed_cases.C2.3.localized_position` R1C2→**R2C3**. (`change` stays `0_to_1`; computed by the parity arithmetic, not typed.) |
| **Authored text (13 fields, 11 moves)** | `exact_delivery`: C2.3-P1-M01, P1-M02, P1-M03, P1-M04, P2-M02, P2-M03, P2-M04, P3-M01, P3-M02, P3-M03, P3-M04. `completion_evidence`: C2.3-P2-M03, P2-M04 (now name no coordinate) |
| **Policy flags (new)** | `prompt_policy.restore_full_authored_question = true`; `prompt_policy.question_stage_answer_isolation = true` |
**Unchanged:** C2.1, C2.2 and C2.4 content; all 60 move ids; counts; `required_content_refs`; `learner_response_policy` (P1 `model`, P2 `guided`, P3 `compare`); visual descriptors; hints and fallbacks other than the example values inside the C2.3 texts; the content legend; the subsection keys (so the protected `engine.py` and `web.py`, which read structure only, are unaffected).
**Correction to my proposal:** it said "14 fields"; one text field was counted twice. The true number is **13 authored text fields** plus the fixed case.

## 3. How a session is bound — what I found [V]

- When a session reaches a section, the engine creates one progress row per subsection and stores `controlled_executor.{contract_id, contract_sha256}` in it. `active_move` previously compared that against **whatever contract was currently loaded**, so replacing a contract would have stranded every session already in C2 (`persisted controlled contract differs from current section contract`).
- **Hazard found in `ai.py`:** the fixed-case "instance" is computed *lazily on the first Tutor call from the currently active contract*. An in-flight V2 session whose instance had not yet been computed would have silently received V3 facts next to V2 moves.
- **Hazard found in the engine:** `_initial_v051_instructional_state` receives the session but calls `initial_state(subsection_id, …)` without it, and `engine.py` is protected. A **second attempt** at C2 (after a failed assessment) would therefore bind to the version active *then*, giving one session two contracts.

## 4. What was implemented

| Where | Change |
|---|---|
| `controlled_executor.py` | A version registry (`CONTRACT_FILES`, `ACTIVE_CONTRACT_ID` = V3, `LEGACY_CONTRACT_ID` = V2); `contract(section, contract_id=None)`; `bound_contract_id(progress)`; `contract_hash(progress)` and `moves(progress)` resolve the session's own version; `active_move` checks the session against **its bound contract** (tamper detection kept) and tags the move with `contract_id`; `instance(…, contract_id)`; `initial_state` binds the active version and records its hash |
| `ai.py` (2 spots) | The lazy instance is computed from the **bound** version; before a pristine progress row is first used it is **pinned** to the version its session's earlier rows use (`pin_to_session_version`) |
| `controlled_unified_prompts.py` | Every contract lookup (question, facts, objectives, contract hash) uses the move's own version |
| `controlled_c2_visuals.py`, `c2_fact_check.py` | Resolve the version per call (a context variable), so a V2 session's visuals still show R1C2 |
| New files | `controlled_c2_contracts_v3.json`, `tools/research/build_c2_contract_v3.py` |
**Behaviour gating.** New prompt behaviour (whole question, answer isolation) is switched on only by V3's `prompt_policy`. A V2 session's prompts are **byte-identical** to before: the existing digest test of all 135 C2–C4 Tutor prompts passes unchanged when C2 is evaluated under V2.

## 5. Session compatibility — verification [V]

18 tests in `test_c2_contract_versioning.py`, plus the existing suites. The two real-engine tests use the real engine and a scripted LLM (SQLite).

| Requirement | Evidence |
|---|---|
| Original contract preserved | raw-byte and contract hashes pinned; the file is unmodified in git |
| New contract has a unique id and a correct recorded hash | id ≠ V2; `contract_sha256(V3)` pinned; a stored state records exactly that hash |
| New sessions bind to V3 | a real session taken through C1 into C2: all 4 C2 rows `V3`, all Tutor traces stamped `e81e7e6a…`; also confirmed in the browser walk's database (16 rows, 120 traces) |
| Existing sessions keep V2 | a real session started with V2 active, then **V3 made active after C2.2-P2-M03**: all four C2 subsections stay V2 through the end; every Tutor prompt of the whole section (before and after the switch) carries V2's hash and V2's facts (`changed_position` R1C2, never R2C3); persisted visuals are V2's |
| Refresh does not switch versions | a progress bound to V2 resolves identically while the active version flips V3→V2→V3 |
| In-flight session whose assessment FAILS, opening a second attempt | the new rows are created as **V3** (asserted) and, because of the pin, run on **V2** from their first use; the lazily computed instance is V2's. **Negative control:** with the pin disabled the same test fails (`V3 != V2`), so the pin is genuinely what protects it |
| Tampering still detected | a wrong stored hash raises *differs*; an unknown id raises *not available* |
| Assessment and visualisation use the right version | assessments are version-independent (the bank is unchanged); visuals resolve the move's version (see the V2/V3 visual tests) |
| C3, C4 | their contracts load exactly as before; no registry entry |
| Historical reproducibility | traces record `pilot_contract_sha256`; V2 prompts are byte-identical to before |

## 6. Limitations and risks (honest)
1. **The pin acts at the first Tutor call**, not at row creation. Between creation and first use a second-attempt row is momentarily V3-bound. Only structure (ids, move counts) is read in that window, and it is identical across versions **[V]**; no content is served.
2. **Not tested on PostgreSQL** **[U]**: the 24 PostgreSQL-gated tests were not run, and I ran no migrations. The version binding lives in an existing JSON column, so no schema change is involved **[I]**. The second-attempt test needed a UUID-aware JSON serializer for the SQLite *test* database (the stock one cannot store the engine's learner-history snapshot); that is test infrastructure only.
3. **One session can still hold two versions in a corner case**: if a session's earlier rows already disagree with each other, the pin deliberately changes nothing.
4. **Rollback.** Setting `ACTIVE_CONTRACT_ID["C2"]` back to V2 makes new sessions use V2; sessions already bound to V3 keep working because the V3 file stays. There is no automatic migration of a session between versions, by design.
5. `engine.py` and `web.py` (protected) still call `contract(section)` for structure only; they would see the active version's structure, which is identical.

## 7. Research implications
- Every message trace records the contract hash, so analyses can separate V2 from V3 sessions. **Use the contract id as a covariate**: C2.3 content and the P2 question-turn context differ between versions (see the implementation report).
- A session that started C2 under V2 stays V2 for its second attempt; a session that first reaches C2 after deployment is V3 throughout.
- No change to telemetry event types or meanings; `pilot_visual` records gain optional keys only.
