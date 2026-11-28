# C2 Content Audit — Baseline

| Check | Result |
|---|---|
| Worktree / branch / HEAD | `…/Code/ekagra-c1-console` / `integration/c1-master-console` / `224e86a` (the sibling `ekagrasystem` worktree was not used) |
| Staged / stashes | none staged; two pre-existing stashes untouched; nothing committed |
| Working tree vs Phase 4.4 final | the Phase 4.4 `evidence/after_sha256.txt` verified with `shasum -c` before any change: **no mismatch** |
| Phase 4.3 / 4.4 reports | read (selector, pinning, L-1 hook, O-1 facts, dry-run tooling); consistent with the tree |
| Audited artefacts | V2 `c174aee42768504036fe3e027754c32d82ace14e03b6032a284eae02293068dd`; V3 `e16748d69f0f441e5a376a51b10b49086bf20d58761b283314d093644ef3c384` (canonical `e81e7e6a7300e5c9f789ab2b23d875025c0f68544b0de4deeb1ef165a4648092`); V4 file `dfb9dc347cc99489fba81a2ef4fc10714c180d54f3f5126761cdd850697b8153` (canonical `75765cdffb847479b2ed619092dfc802e77d2a324773b7acaa43afdc5d5a2a53`); original bank `43c737592c17ba97a3d3263e0449345d8e66fbe2677b938e3adc4aeed792f7c4`; C2_BANK_V2 `cd6a5ec5be3f13156eb9b50110df0bd99a16635926e94b73b0d7f1c6822b4aad` |
| Existing validators | bank validators (`fixed_assessment.py`), `c2_fact_check.py`, `parity_grid.py`, the Phase 4.1 'no case before it is shown' guard, the C2-029 foreign-evidence audit, the display-vs-facts audit; none independently re-derived text claims, visual panels and cross-modal agreement |
| Defaults | V3 + original bank; V4 and C2_BANK_V2 inactive; `ACTIVE_CONTRACT_ID["C2"]` unchanged |
| Environment | Python 3.11; no provider call; Docker on 18090 not modified (read-only listing of the container's files to establish its build) |
| Position convention (verified) | C2.1: 1-based, left to right, positions 1–6 (`fixed_cases.C2.1.position_numbering`); grids: 1-based `R<row>C<col>`; the visual model keeps failed groups as 0-based indices internally and labels them 1-based on screen |
