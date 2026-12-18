# Phase 3B isolated teaching revision

Revision label: `phase3b-isolated-2026-12-15`. This label describes the source
revision, not a new study version or a claim of validation. It applies only to
the development-only C1–C4 isolated prompt paths. Participant/unified routing,
assessment, guided stages, visual plumbing, word caps and bounded-margin-v1 are
unchanged. Start fresh isolated sessions when evaluating this revision.

The revision aligns the C4 known-history and receiver language, clarifies
specific existing completion obligations, aligns C3 guided/doubt wording, and
tightens Judge decision/guidance consistency. C3's contract remains unchanged;
its two C3.2 completion clarifications are applied by the isolated Judge builder.
C4's isolated execution overlay has canonical JSON SHA-256
`98046a363c9d3215a698b0dcb6fd90504a5dba570a9422ccb6a7a7469df6c3e0`;
the C4 pilot overlay pins this value. Existing C4 isolated sessions that pin the
old execution overlay can fail their identity checks and must not be silently
continued with a new configuration. Other existing isolated sessions likewise
should not be resumed across changed prompts. The existing pilot-version labels
are retained for compatibility and do not by themselves identify this revision;
retain the source hashes and effective prompts with each evaluation.

File SHA-256 values for this revision (hash of file bytes):

| File | SHA-256 |
| --- | --- |
| `runtime/controlled_c1_isolated_pilot.py` | `d4a9c837c31d3e49850bb38918eeeca12d934459eb66e208a6f3510b84539c0f` |
| `runtime/controlled_c2_isolated_pilot.py` | `f36d9be1c408bb27af408bb7f1e0c009b07b1f84bbae9ae04e307c573ba9e3f2` |
| `runtime/controlled_c3_pilot_prompts.py` | `2468f06be6f465f22c78f2187a15d76bf0af9895665eec1b8314e257f0ad45d3` |
| `runtime/controlled_c4_isolated_pilot.py` | `c5a822c7109ab93994696cfd5fbaf249de3b44bfed9910036e35be58d2e8f000` |
| `studies/controlled_c1_isolated_pilot_overlay_v1.json` | `60ba021677fb4a8d03524511afb1c27b0970a6f25869832b1026b03a8bea50d7` |
| `studies/controlled_c2_isolated_pilot_overlay_v1.json` | `68aec66d8f0f465675a670d41708c2f5799d77ad47a84ebaece927f42a8c0c75` |
| `studies/controlled_c3_isolated_pilot_overlay_v1.json` | `0ca6be759303ddefbf4fe1e84e90fc92229233420bda3e3efe00fcbf396e1292` |
| `studies/controlled_c4_isolated_pilot_overlay_v1.json` | `f7adcc1ceefd3507479e6a0e1a8ac8b0692baf3192671f06fe39144a87adf3ea` |
| `studies/controlled_c4_isolated_execution_overlay.json` | `3046cc8fc7e378c92b51ed960c1130b3f48ac81e126c5bc0a4ae583d4fb1a194` |

## Validation status

This revision still requires Phase 3C case-bank reconstruction, label review,
matched Judge comparison and targeted closed-loop live regressions. Do not replay
frozen old prompts as a test of the new prompts. Do not infer independent human
validation, general study readiness or participant-path equivalence from the
offline tests. A recorded C2.2-P3-M04 complete visual contains both grids and
labels, but its historical Judge request did not include the visual context;
its existing benchmark label requires independent adjudication.
