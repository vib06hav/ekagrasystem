# C2 Phase 4.3 — O-3 Sequence Correction (V4 only)

**Labels:** **[T]** verified by automated test · **[J]** human judgement · **[N]** not verified / needs real model or learners.

## 1. The issue (from `phase4_2/C2_029_CROSS_MOVE_AUDIT.md`, O-3)
The C2.3 fixed-case fact `condition` reads: *"Exactly one transmitted cell has flipped; failed row/column intersection identifies it only under this assumption."* Move C2.3-M01 selected it (`initial_grid`, `condition`) in every pedagogy, so the Tutor and the Judge of M01 received the **intersection method** two moves before M03 teaches it (C2.3.O03 belongs to M03). The audit's token measure could not see it because the sentence contains no case token.

## 2. The correction (smallest field-level change)
| Item | Change |
|---|---|
| New V4 fixed-case key | `fixed_cases["C2.3"]["exactly_one_flip_assumption"] = "Exactly one transmitted cell has flipped."` (added by `tools/research/build_c2_contract_v4.py`, which asserts the full `condition` still contains the method) |
| New V4 policy flag | `prompt_policy.sequenced_condition = true` |
| Prompt builder | `controlled_unified_prompts._selected_facts`: when the flag is set and the move is C2.3 move 1, `condition` is replaced by the assumption-only text. Same rule for P1, P2, P3 (the key is chosen by move position) |
| Not changed | the full `condition` for C2.3 M03, M04, M05 (the method is taught at M03 and used after it); all authored text, objectives (C2.3.O01 "exactly one cell flips" is preserved), response policies, move count (60), P3's non-interactive status; V2 and V3 files |
The assumption is **kept** (C2.3.O01 requires it); only the method clause is removed from M01. Nothing was added to the learner-facing text, no move and no interaction was added.

## 3. Verification [T] (`tests/test_c2_phase43_o3_sequence.py`, 26 tests; `test_c2_hint_ladder.py` and `test_c2_phase42_hints_and_cases.py` updated for the one declared difference)
- C2.3-M01 facts in P1/P2/P3 contain exactly `initial_grid` and the assumption-only `condition`; the word "intersect" appears in no M01 or M02 Tutor/Judge prompt at the question stage or the replied stage (3 pedagogies × 2 moves × 2 stages × Tutor+Judge).
- M03, M04, M05 still receive the full `condition`; M03 still receives `localized_position`, so the method is introduced where intended.
- The check can see the defect: V3's M01 prompts for all three pedagogies **do** contain "intersect".
- Between V3 and V4 the only C2.3 fact differences are M01 `condition` (this correction) and C2.3-P2-M02 `receiver_corruption` (Phase 4.2). Authored `exact_delivery` of M01/M02 has no mention of the method; M03 does.
- The C2-029 audit still reports 0 foreign-evidence moves of 60. V2 and V3 files byte-identical (hashes below).
- Answer isolation (270), tutor/judge context (187), hint ladder (121+), versioning tests all pass.

## 4. Hashes
| Artefact | Before (Phase 4.2) | After |
|---|---|---|
| `controlled_c2_contracts_v4.json` file SHA-256 | `7a142c800c1873a8eb7b52ad9378109ab6b1ae8b51be764dbbe07f1df08f3b9d` | `e3ee2cb8badb6d1681f2df73e077499654835e7e5560b87ff94902901242b18e` |
| V4 canonical `contract_sha256` (what Tutor traces carry) | `d18b3a6e6250a38534bf5ef311c9ac1a62068273643a5aa699073842b2362d18` | `73bcfa398947b980fc4b709228b3eb26a232aa2c8047f52c3ce0c89b139b0d32` |
| V3 file / canonical | `e16748d6…3c384` / `e81e7e6a7300e5c9f789ab2b23d875025c0f68544b0de4deeb1ef165a4648092` | unchanged |
| V2 file | `c174aee42768504036fe3e027754c32d82ace14e03b6032a284eae02293068dd` | unchanged |
Reproducible: `PYTHONPATH=src python tools/research/build_c2_contract_v4.py --check` exits 0. The new V4 hashes are pinned in `runtime/research_versions.py`; a different V4 file is refused at selection.

## 5. Residual judgement [J] / [N]
- That the assumption-only M01 text still lets the Tutor set up the one-flip situation naturally is [J]; how a real model uses it is [N].
- O-1 (P3 compare moves' facts omit displayed values) and the Phase 4.2 observations other than O-3 are **not** addressed here and remain open for the owner.
