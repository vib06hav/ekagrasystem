# C2 L-1 Session Consistency Report (Phase 4.4)

**Labels:** **[T]** automated test (real engine, scripted provider) · **[B]** real browser · **[J]** judgement.

## 1. The issue
Phase 4.3 L-1: rows created after a session was pinned showed the **global** contract until their first use.

## 2. Trace of the lifecycle (what was found)
| Step | Mechanism | Version used |
|---|---|---|
| Session creation + pin | operator channel writes `research_selection` into `Session.runtime_config_snapshot` before commit | pinned |
| Row creation | `engine.initialize_v051_subsections` → `_initial_v051_instructional_state(compiled, session, subsection_id)` → `controlled_executor.initial_state(subsection_id, …)`. The engine **has** the session and its snapshot but calls `initial_state` **without any session context**, and `initial_state` binds to `ACTIVE_CONTRACT_ID` | **global default** (the defect) |
| Phase 4.3 mitigation | rows existing at pin time were rebound eagerly; rows created **later** (a second attempt's, or any later subsection row) were rebound at first use by `pin_to_session_version` | wrong until first use |
| First use / Tutor / Judge / visuals | read the bound row's `contract_id` | pinned (after rebinding) |
| Reload / resume | the stored row state | whatever the row stored |
The exact point where the global contract was used: `controlled_executor.initial_state` at row creation, because the engine cannot pass the session into it.

## 3. Fix (session-level; no global activation change; no migration; `engine.py` untouched)
`controlled_executor` now registers a SQLAlchemy `before_insert` hook on `SubsectionProgress`. For a **C2 row that carries a contract ledger**, it reads the owning session's `runtime_config_snapshot` inside the same INSERT, and, if a `research_selection` pin exists, validates it (`research_versions.session_pin`: digest, completeness, registry) and rebinds the ledger's `contract_id` and `contract_sha256` to the pinned values. Consequences:
- every row is born on the pinned contract, whenever and by whichever code path it is created (second attempt, later subsection, any future creator);
- a session **without** a pin is untouched (default behaviour and historical sessions unchanged);
- a pin that is present but damaged **raises** (`PIN_INCOMPLETE`/`PIN_TAMPERED`/`PIN_MISMATCH`) at row creation; the row is never silently bound to the default;
- the Phase 4.3 first-use hook remains as a second line of defence (and rejects a row in progress under another version).
Alternatives rejected: editing `engine.py` to pass `config` (engine stays preserved); a global activation change (explicitly not allowed); a migration (not needed).

## 4. Evidence
| Requirement | Test |
|---|---|
| V3 session creates V3 rows; V4 session creates V4 rows | [T] configurations A–D; the global default is set to the **opposite** version first |
| Multiple rows, multiple attempts | [T] 4 rows × 2 attempts; the 4 **unused** rows of the second attempt are asserted on the pinned contract *before any execution* |
| Reload before first row execution; resume after configuration change | [T] new `SessionRuntime`/`AIExecutionRuntime`, ORM state expired, global default flipped again |
| Newly created rows retain the pin | [T] stored ledger compared (id + canonical hash) |
| Tutor and Judge receive the same contract identity | [T] every Tutor prompt of the resumed attempt contains the pinned hash and not the other; no Judge prompt contains the other version's hash; `active_move()["contract_id"]` = pinned for every row |
| Historical sessions readable | [T] an unpinned session is untouched (`session_pin` → `None`); a legacy row without a ledger is untouched |
| Fix is necessary | with the hook removed, the new test fails (V4 session: unused rows bound to V3) — demonstrated |
| Damaged pin never defaults | [T] a tampered pin raises `PIN_TAMPERED` on row insert |
| Live | [B] the Phase 4.3 live suite re-run at the end of this phase (see the regression report) |
Test file: `tests/test_c2_phase44_l1_consistency.py` (7 tests).

## 5. Residual points
- The hook only affects C2 rows (the only section with selectable contracts). If C3/C4 gain versioned contracts, the same hook should be generalised.
- Rows created inside a transaction where the session's pin is added in the same flush are covered because the hook reads through the same connection.
- Not verified: behaviour on PostgreSQL under concurrent inserts for one session [N] (the live suite uses PostgreSQL but one operator at a time).
