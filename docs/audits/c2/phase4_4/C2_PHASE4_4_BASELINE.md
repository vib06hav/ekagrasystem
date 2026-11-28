# C2 Phase 4.4 — Baseline (recorded before any change)

| Check | Result |
|---|---|
| Worktree / branch / HEAD | `…/Code/ekagra-c1-console` / `integration/c1-master-console` / `224e86a` (the sibling `ekagrasystem` worktree on `integration/c1-c3` was not used) |
| Staged / stashes | none staged (`git diff --cached` empty); two pre-existing stashes untouched |
| Working tree | 44 modified/untracked entries (excluding `.DS_Store`): Phase 4–4.3 work and the Master Console work, uncommitted — as Phase 4.3 reported |
| Phase 4.3 evidence | all 13 files of `docs/audits/c2/phase4_3/` present; `evidence/after_sha256.txt` (74 files) verified with `shasum -c` against the live tree **before** any Phase 4.4 edit: **no mismatch**. That file is this phase's checksum baseline. I did not create a second baseline file; I did not re-derive hashes for files outside that list |
| Phase 4.3 claims checked | HEAD/branch/staging as reported; 8 reports present; the reported counts (2230 passed / 12 skipped / 10 xfailed; 34 live; 8 e2e; 18 security scenarios) were **not re-run before changes**; they are re-run at the end of this phase (see the regression report) |
| V4 at baseline | file `e3ee2cb8badb6d1681f2df73e077499654835e7e5560b87ff94902901242b18e`, canonical `73bcfa398947b980fc4b709228b3eb26a232aa2c8047f52c3ce0c89b139b0d32` (full values read from the files) |
| Defaults | `ACTIVE_CONTRACT_ID["C2"]` = V3; original bank default (verified by tests and live import) |
| Existing implementations located | Master Console `runtime/master_console.py`, `templates/internal/master.html`; selector `runtime/research_versions.py`; pin in `Session.runtime_config_snapshot["research_selection"]`; row binding `controlled_executor.pin_to_session_version`; deterministic providers `tests/c2_study_driver.RecordingLLM` (scripted) and `tests/e2e_c2/c2_support/stub_c2.py` (HTTP stub); real-provider integration point `runtime/ai.py::OpenAICompatibleClient` (needs `aicredits_base_url` / `aicredits_api_key`) |
| Python | 3.11 (3.12 not installed) |
| Provider calls | **none** in this phase so far; no credential was read |
