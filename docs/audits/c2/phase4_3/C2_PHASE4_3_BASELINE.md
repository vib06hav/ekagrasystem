# C2 Phase 4.3 — Baseline (recorded before implementation)

| Check | Result |
|---|---|
| Worktree / branch / HEAD | `…/Code/ekagra-c1-console` / `integration/c1-master-console` / `224e86a` (verified with `git worktree list`; the sibling `ekagrasystem` worktree is on `integration/c1-c3` @ `eb85af1`, mid-merge, and was **not** used) |
| Staged / stashes | none staged; the two pre-existing stashes untouched |
| Working tree | Phase 4/4.1/4.2 work and the Master Console work present as uncommitted/untracked files (36 entries excluding `.DS_Store`) |
| Phase 4.2 evidence | all 9 report files present in `docs/audits/c2/phase4_2/`; `evidence/after_sha256.txt` verified with `shasum -c` against the live tree: **no mismatch** |
| Checksums for this phase | `evidence/baseline_sha256.txt` (83 files), taken before the first Phase 4.3 edit |
| V2 / V3 / original bank / candidate bank | `c174aee4…` / `e16748d6…` / `43c73759…` / `cd6a5ec5…` (full values in the baseline file) |
| V4 (Phase 4.2 end state) | file `7a142c800c1873a8eb7b52ad9378109ab6b1ae8b51be764dbbe07f1df08f3b9d`; canonical `d18b3a6e6250a38534bf5ef311c9ac1a62068273643a5aa699073842b2362d18`. (The prompt's abbreviated `d18b3a6e…` matches the canonical hash; the complete values were read from the files, not taken from the abbreviation.) |
| `config.py` / `web.py` | baseline diffs saved (`evidence/config_web_baseline.diff`, 218 lines) so that Phase 4.3's narrow additions can be separated from the pre-existing Master Console changes; `engine.py` + `session.html` combined diff sha `9fe03a13…` |
| Active defaults | `ACTIVE_CONTRACT_ID["C2"]` = V3; original bank default |
| Environment | Python 3.11 venv in the session scratchpad. **Python 3.12 is not installed** (`python3.12` not found; only Homebrew `python@3.11`), so no 3.12 run is claimed |
| Docker / port 18090 | in use by the existing Docker dev service (untouched throughout) |
| Master Console | the console files are preserved; the Phase 4.3 selector extends `runtime/master_console.py`, `templates/internal/master.html`, `static/css/master_console.css` and the console routes **additively** (the existing 13 console tests pass unchanged) |
| Authorization | `config.py`/`web.py` edits are limited to what the selector needs (one setting; selector helpers, launch parsing and error mapping; optional headers on the internal route). `runtime/engine.py` and `templates/session.html` were **not** modified (no unavoidable dependency was found) |
