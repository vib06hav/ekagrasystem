# Main integration notes (assessment-main-integration)

Status: uncommitted working tree in the `ekagrasystem-main-integration` worktree. Not human-reviewed.

## Conflict resolutions (merge of origin/main 05390fa into d588222)

All six conflicts were resolved in favour of upstream's consolidated single-path runtime. Every hunk on our side
belonged to code upstream deleted (per-section pilot flags, `unified_controlled_study`, legacy C1 prompt builders,
`isolated_c3`/`c3_expected_overlay_hash`). Non-conflicting leftovers from our side that referenced those APIs were
removed too (`project_move_visuals`, `_is_isolated_pilot_trace`, `move_answer_reply_exists`,
`approved_doubt_message_ids`, `conversation_context_snapshot_entry` calls and imports).

| File | Resolution |
|---|---|
| config.py | upstream (our 8 pilot/context flags deleted) |
| runtime/controlled_executor.py | upstream + new `check_c3_overlay_pin`, C3 pin in `initial_state`, C3 added to `progress_contract`, exemption removed from `validate_audit` |
| runtime/engine.py | upstream + Tutor/Judge overlay consistency check + guided-FINAL Judge-application check |
| runtime/ai.py | upstream (no change needed: generic stamping already keys on `execution_overlay_sha256` in the state) |
| runtime/v051_conversation.py | upstream (wire schemas only) |
| web.py | upstream (per-message `pilot_visual`, participant slots) |

## C3 integrity (same pattern as C1/C2/C4)

New C3 state carries `execution_overlay_id` + `execution_overlay_sha256`. A state with neither key is a historical
session and is accepted with no stamp. A state with either key must carry both, with the current `OVERLAY_ID` and the
canonical hash of the loaded overlay, otherwise `ValueError("persisted C3 overlay pin differs ...")` (fail closed) from
`validate_audit`, `progress_contract` (hence `active_move`, `reserve_tutor`, `reserve_conversation_judge`).

## Guided-FINAL Judge application check

For a MOVE_REVIEW of a guided move, the reviewed Tutor trace must have `{section}_guided_stage == "FINAL"` and
`ready_for_judge is True`, else `ConversationJudgeRejected`. Upstream's learner-reply check for ADVANCE is unchanged.

## Test migration

| Old test | Decision | Why |
|---|---|---|
| test_c1_legacy_readiness_gate.py | replaced by test_guided_readiness_invariants.py | the two legacy-path tests tested the non-pilot C1 path that no longer exists; the pilot-path tests were kept in spirit and extended (I1-I5) |
| test_c3_overlay_integrity.py | rewritten in place | removed APIs; pin, fail-closed, unpinned-accepted, Tutor/Judge consistency |
| test_move_visual_projection.py | replaced by test_per_message_visual_rendering.py | projection layer intentionally not restored |
| test_merge_resolution_integrity.py | replaced by test_post_merge_integrity.py | guarded the old merge shape |
| test_c1_conversation_context.py (51) | retired | tests `enable_c1_conversation_context`, `controlled_c1_judge_prompt`: deleted by upstream; V1/V2 context was already frozen/deprecated in our own design |
| test_c1_conversational_continuity.py (31) | retired | same dependency (V2 continuity) |
| test_c1_v3_targeted_guidance.py (43) | retired | tests the deleted legacy prompt builder; instructional content reviewed below, not ported |

Deleted by the upstream merge itself: test_c11_v22_prompt_regressions.py, test_controlled_c1_v31_general_safeguards.py,
test_controlled_c1_v32_final_quality_patch.py.

## C1 prompt-quality review (no prompt changed, no fixture changed)

Compared: our legacy V3.2 tutor/judge rules + `_TARGETED_GUIDANCE_V3` + context V1/V2, against upstream
`controlled_c1_isolated_pilot.TUTOR_RULES / P2_TUTOR_RULES / JUDGE_RULES` and `controlled_c1_prompt_context` facts.

Already present upstream:
- never invent examples, bit sequences or values; no mention of internal stages / Judge
- bare acknowledgement is not an answer (rule exists in the C1/C2/C3/C4 pilots)
- C1.3 `p` is a symbolic placeholder; C1.4 counts the parity bit in the complete sequence; a passing check does not
  prove no corruption; no later flip-count theorem
- Judge treats verified facts as reference only, not proof of delivery; avoids inventing obligations
- C1.1 "counts of ones are not numerical magnitude" guard (in the verified-facts context)

Missing upstream (candidate small additions, NOT ported):
1. When the learner asks for another example and none exists: say naturally that the existing example will be worked
   through from a fresh angle (upstream only forbids inventing examples).
2. Before agreeing with a learner claim, check it; acknowledge the correct part and explicitly correct the mistaken part.
3. First move of each subsection: introduce the topic and terms before demonstrating (upstream: "introduce unfamiliar
   terminology before relying on it", partially covers this).
4. Judge: a correct later explanation does not erase an earlier misleading agreement (upstream only partly covers it).

Not recommended: cross-move conversation context V1/V2 (already frozen/deprecated in our design; live evaluation showed
history leaking into later moves; V3 carried no context).

Recommendation: do not port in this phase. The isolated pilot prompts are upstream-owned and were just consolidated;
none of the four items is evidenced as a defect of the isolated prompts. If wanted, add items 1 and 2 as two sentences in
`controlled_c1_isolated_pilot.TUTOR_RULES`.

Fixture impact if ported: TUTOR_RULES is in every C1 Tutor prompt, so every C1 entry in
`tests/fixtures/isolated_delivery_sha256.json` (C1 moves only; C2-C4 unaffected) would change and must be regenerated
deliberately, together with a before/after diff of the affected prompts and upstream's agreement.
