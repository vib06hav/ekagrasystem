"""Builds C2_V4_HINT_FINAL_APPROVAL.md from the live V4 contract (wording, source) and the Phase 4.1 review table (objectives, leakage grade,
cognitive demand).  Usage (repo root): PYTHONPATH=src python docs/audits/c2/phase4_2/evidence/build_hint_final_approval.py"""
import re
from pathlib import Path

from solo_harness.runtime.controlled_executor import contract, contract_sha256

ROOT = Path(__file__).resolve().parents[5]
V4 = contract("C2", "EKAGRAAI_CONTROLLED_C2_V4")
OLD = {(r[0], r[1]): r for r in (re.split(r"\s*\|\s*", ln.strip().strip("|").strip()) for ln in
       (ROOT / "docs/audits/c2/phase4_1/evidence/hint_review_table.md").read_text().splitlines() if ln.startswith("| C2."))}
CHANGED = {("C2.4-P2-M01", "L1"): ("Moderate", "Owner-approved replacement (Phase 4.2). Asks how one bit affects overall parity and what happens with more than one; poses a question, states no verdict about two flips."),
           ("C2.4-P2-M05", "L2"): ("Moderate", "Owner-approved replacement (Phase 4.2). Points at the information gap (non-uniqueness) as a question; answerable because V4 demonstrates the same-failed-groups case at M04 / P3-M03. Does not state the limitation.")}
rows, authored, new = [], 0, 0
for move_id, move in sorted({m["id"]: m for c in V4["subsections"].values() for t in c["moves_by_pedagogy"].values() for m in t if m.get("hint_ladder")}.items(),
                            key=lambda kv: (kv[0][:4], int(kv[0][-2:]))):
    for level in move["hint_ladder"]["levels"]:
        key = (move_id, f"L{level['level']}")
        old = OLD[key]
        source = "Authored (verbatim)" if level["source"] == "authored" else "Derived — owner-approved"
        authored += level["source"] == "authored"
        new += level["source"] != "authored"
        leak, note = CHANGED.get(key, (old[7], ""))
        status = "Revised in Phase 4.2" if key in CHANGED else ("Unchanged (authored)" if level["source"] == "authored" else "Approved, wording unchanged from Phase 4.1")
        rows.append(f"| {move_id} | L{level['level']} | {level['text']} | {source} | {old[4]} | {old[5]} | {leak} | {old[6]} | {status}{(' — ' + note) if note else ''} |")
text = f"""# C2 V4 Hint Final Approval (all 44 levels)

**V4 is INACTIVE** (`ACTIVE_CONTRACT_ID["C2"]` is still V3). This records the wording the owner approved in Phase 4.2 and its verification. Approval itself is the owner's decision recorded in the Phase 4.2 instruction; nothing here activates V4.
**Labels:** **[V]** verified by an automated test · **[J]** judgement (reviewer = me; no second reviewer).

## 1. Totals
| | Count |
|---|---|
| Levels | 44 over 20 P2 moves |
| Authored, verbatim and unchanged | **{authored}** |
| Derived (new), owner-approved | **{new}** (32 unchanged since Phase 4.1 + 2 revised in Phase 4.2) |
| P1 / P3 moves with a ladder | 0 |
V4 canonical contract hash after Phase 4.2: `{contract_sha256(V4)}` (Phase 4.1: `410761e4…`; it changes because of the two wordings and the C2-029 fix, both approved/required in Phase 4.2).

## 2. Changes made in Phase 4.2
| Move | Level | Before | After |
|---|---|---|---|
| C2.4-P2-M01 | L1 | Recall the C2.1 rule: how many flips made the single overall check fail? | Think back to how changing one bit affects the overall parity. What happens when more than one bit changes? |
| C2.4-P2-M05 | L2 | Now, for each case, ask whether the failed groups alone would let you name the two changed cells. | Compare the different arrangements that produced the same failed groups. What does that tell you about the information available to the receiver? |
Both are applied in `tools/research/build_c2_contract_v4.py` and the rebuilt `controlled_c2_contracts_v4.json`; no other wording changed. The other 32 derived hints were approved as written.

## 3. All 44 levels
Objective mapping, cognitive demand and the leakage grade are carried from the Phase 4.1 review (re-checked against the live contract: the wording column below is read from the contract, not copied). "Mathematical correctness" is **Correct** for every level [V+J]: statements about parity (a complete group fails when its number of 1s is odd; two flips of a frame keep the count's parity, etc.) were checked against the parity module in Phase 4.1; the two revised levels state no numeric or parity fact, they pose questions.

| Move | Level | Final wording | Source | Objectives | Mathematical correctness | Leakage risk | Cognitive demand | Status |
|---|---|---|---|---|---|---|---|---|
""" + "\n".join(rows) + """

## 4. Verification of the checklist [V]
| Requirement | Evidence |
|---|---|
| Each hint mathematically correct | no level states a false parity fact; the two revised levels are questions (J, plus Phase 4.1 review of the other 42) |
| Each hint addresses its move | objective mapping above; `test_c2_hint_ladder.py` |
| Later hints give more guidance | `kind` strictly orientation → reasoning → structured per move; `test_levels_are_numbered_graded_distinct_and_never_the_withheld_or_fallback_text` |
| No hint states the withheld answer | 121 Phase 4.1 leakage checks re-run (pass) + `test_a_final_hint_is_a_question_or_an_instruction_not_a_conclusion`, `test_the_two_revised_hints_ask_about_the_concept_and_do_not_state_the_withheld_conclusions` |
| No answer-bearing coordinate or bit string | `test_no_hint_level_contains_an_answer_bearing_coordinate_or_bit_string` (all 44) |
| The two revisions present exactly | `test_the_two_approved_hints_are_present_exactly_and_the_old_wording_is_gone` |
| 10 authored hints unchanged | `test_the_ten_authored_hints_are_unchanged_and_verbatim_from_v3` (verbatim substring of the V3 `exact_delivery`) |
| P1 / P3 unaffected | `test_p1_p3_and_the_older_contracts_have_no_hint_ladder`; P3 non-interactive test |
| Level counts, progression by reply count, no new response opportunity | `test_44_levels_over_20_p2_moves_with_the_phase4_shape`, `test_the_ladder_does_not_change_the_response_opportunities_or_the_move_count`; Phase 4.1 `hint_state` tests (one level per learner reply) |

## 5. Residual judgement
Ten levels are graded **Moderate**: the nine from Phase 4.1 (C2.4-P2-M01 L1 was already one of them and stays Moderate) plus C2.4-P2-M05 L2, regraded Low → Moderate for its new wording. None is High. Whether a novice reads any hint as intended, and whether the final hint reveals too much in practice, can only be learned from learners (see the pilot protocol).
"""
(ROOT / "docs/audits/c2/phase4_2/C2_V4_HINT_FINAL_APPROVAL.md").write_text(text, encoding="utf-8")
print(authored, new, text.count("| C2."))
