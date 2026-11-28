# C2 Phase 4.5 — Baseline

Evidence class: **deterministic** (git / checksums). Nothing in this report depends on a model.

| Item | Value |
|---|---|
| Worktree | `/Users/arghjain/Desktop/ILGC MAIN PROJECT/Code/ekagra-c1-console` |
| Branch | `integration/c1-master-console` |
| HEAD | `224e86a` (unchanged; nothing staged, committed, stashed, reset or switched) |
| Pre-existing stashes | 2 (untouched) |
| Docker dev service | port 18090, container built before Phase 2; **not rebuilt, restarted or probed for change** |

## Protected artifacts (checked before any Phase 4.5 edit; re-checked at the end — see FINAL_READINESS)
| Artifact | SHA-256 (file) |
|---|---|
| V2 contract | `c174aee42768504036fe3e027754c32d82ace14e03b6032a284eae02293068dd` |
| V3 contract | `e16748d69f0f441e5a376a51b10b49086bf20d58761b283314d093644ef3c384` |
| V4 contract | `dfb9dc347cc99489fba81a2ef4fc10714c180d54f3f5126761cdd850697b8153` |
| C2_BANK_V2 | `cd6a5ec5be3f13156eb9b50110df0bd99a16635926e94b73b0d7f1c6822b4aad` |
| Original bank | `43c737592c17ba97a3d3263e0449345d8e66fbe2677b938e3adc4aeed792f7c4` |

Defaults unchanged: V3 teaching contract + original assessment bank. V4 remains a candidate, not activated.
Full baseline listing: `evidence/baseline_sha256.txt`.

## Inherited facts from the content-integrity audit
V4: 0 critical / 0 high content defects. V3: 11 registered historical defects (CI-IMM-001..012) — these are *authored-content* defects in an immutable version and are not new failures. The screenshot incident (a Tutor message and a "Checking groups" card disagreeing with the arithmetic) had two causes: a stale pre-Phase-2 Docker build rendering the facts-driven fallback, and generated Tutor arithmetic that nothing verified. Phase 4.5 addresses both.
