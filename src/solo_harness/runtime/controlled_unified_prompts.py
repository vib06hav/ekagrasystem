"""# CHANGED: Pure move-scoped Tutor/Judge prompts for reviewed C2--C4 moves.

C1's mature V3.2 prompts are deliberately not modified.  C2--C4 share
C1's wire schema and ledger, with their own locked scientific case slices.
"""
from __future__ import annotations

import json
import re

from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, V051TutorOutput
from solo_harness.runtime.controlled_executor import contract, contract_hash


def _section_contract(move):
    """The contract version THIS move belongs to: the one the session is bound to (carried on the move), else the active one."""
    return contract(move["id"].split("-")[0].split(".")[0], move.get("contract_id"))


def _policy(move) -> dict:
    return _section_contract(move).get("prompt_policy") or {}


def guided_question(move):
    # CHANGED: author the question from the move's stored teacher-script; the
    # full exact_delivery is NEVER returned or sent to the Tutor/Judge.
    section, pedagogy, _ = move["id"].split("-")
    if pedagogy != "P2":
        return None
    authored = _section_contract(move)["subsections"][section]["moves_by_pedagogy"][pedagogy]
    original = next(item for item in authored if item["id"] == move["id"])
    scripted = original.get("exact_delivery", "")
    if _policy(move).get("restore_full_authored_question"):
        # The authoritative source is the authored ``Ask:`` segment, up to the next authored segment (Hint / Follow through).  The earlier
        # pattern stopped at the FIRST question mark, so a two-part question reached the Tutor as only its first part.
        match = re.search(r"\bASK(?:\s+ONCE)?\s*:\s*[“\"']?(.*?)(?=\s+(?:Hint|Follow through)\b|$)", scripted, re.I | re.S)
        if not match or not match.group(1).strip().strip('“”"\' '):
            raise ValueError("missing authored P2 question for " + move["id"])
        return match.group(1).strip().strip('“”"\' ')
    match = re.search(r"\bASK(?:\s+ONCE)?\s*:\s*[“\"']?(.{1,360}?\?)", scripted, re.I | re.S)
    if not match:
        raise ValueError("missing authored P2 question for " + move["id"])
    return match.group(1).strip().strip('“”" ')


def _selected_facts(move):
    subsection = move["id"].split("-")[0]
    section = subsection.split(".")[0]
    index = int(move["id"].split("-M")[-1])
    facts = _section_contract(move)["fixed_cases"][subsection]
    # CHANGED: never send the entire section's casebook, next-move examples,
    # or exact_delivery. Map the fixed case bank to the current move stage.
    selections = {
        "C2.1": {1: ["initial_valid_complete_transmitted_frame", "initial_ones_count", "position_roles"],
                 2: ["cases"], 3: ["cases"], 4: ["rule", "cases"], 5: ["rule", "cases"]},
        "C2.2": {1: ["data_grid", "position_roles"], 2: ["row_parity_bits", "data_grid"],
                 3: ["column_parity_bits", "data_grid"], 4: ["complete_transmitted_grid", "complete_rows", "complete_columns", "corner_parity_bit"],
                 5: ["complete_transmitted_grid", "receiver_corruption", "position_roles"]},
        "C2.3": {1: ["initial_grid", "condition"], 2: ["receiver_corruption", "initial_grid"],
                 3: ["receiver_corruption", "localized_position", "condition"],
                 4: ["correction", "corrected_grid", "condition"], 5: ["scope", "condition", "localized_position"]},
        "C2.4": {1: ["initial_grid", "single_parity_comparison"], 2: ["two_bit_cases"],
                 3: ["two_bit_cases"], 4: ["two_bit_cases"], 5: ["guarantee", "limitation", "two_bit_cases"]},
        "C3.1": {1: ["initial_valid_grid", "checking_groups", "position_roles"],
                 2: ["case_A", "case_B", "initial_valid_grid"], 3: ["case_C", "initial_valid_grid"],
                 4: ["case_D", "case_E", "initial_valid_grid"], 5: ["general_relationship"]},
        "C3.2": {1: ["receiver_evidence", "checking_groups", "initial_valid_grid"],
                 2: ["case_B_same_row_two_bit", "case_C_different_rows_and_columns_two_bit"],
                 3: ["case_D_same_received_grid_one_flip_history", "case_E_same_received_grid_three_flip_history"],
                 4: ["case_F_four_corner_rectangle"], 5: ["interpretive_rules"]},
        # M01 also carries the labels (positions only, no values or groups) that the grid_bridge illustration draws.
        "C4.1": {1: ["parity_convention", "receiver_evidence", "position_order", "data_positions", "checking_bit_positions"],
                 2: ["data_sequence", "position_order", "initial_complete_sequence", "groups", "hypothetical_group_A_parity_contrast"],
                 3: ["groups", "position_order", "initial_complete_sequence"],
                 4: ["groups", "initial_complete_sequence", "receiver_evidence"],
                 5: ["groups", "receiver_evidence"]},
        "C4.2": {1: ["groups", "initial_complete_sequence"],
                 # M03-M05 quote the valid frame and cite group membership, so the Tutor and Judge must be given both (verified by tests/test_c4_unified_contract.py)
                 2: ["error_cases", "groups"], 3: ["error_cases", "groups", "initial_complete_sequence"],
                 4: ["general_rule", "error_cases", "groups", "initial_complete_sequence"],
                 5: ["general_rule", "error_cases", "groups", "initial_complete_sequence"]},
        "C4.3": {1: ["groups", "specified_target", "initial_complete_sequence"],
                 2: ["additional_check_alternatives", "specified_target"],
                 3: ["additional_check_alternatives", "specified_target"],
                 4: ["note", "additional_check_alternatives", "specified_target", "reverse_target"],
                 5: ["transfer_arrangement"]},
    }
    allowed = selections[subsection][index]
    selected = {key: facts[key] for key in allowed if key in facts}
    # CHANGED: C4.1 M02 introduces only Group A and its checking bit P.
    # CHANGED: Group B and Q belong to M03; do not preview them in the UI.
    if _policy(move).get("prerequisite_demonstrations") and subsection == "C2.4" and "non_uniqueness_demo" in facts and (
            (index == 4 and move["id"].split("-")[1] in ("P1", "P2")) or (index == 3 and move["id"].split("-")[1] == "P3")):
        selected["non_uniqueness_demo"] = facts["non_uniqueness_demo"]
    if subsection == "C4.1" and index == 2:
        selected["position_order"] = facts["position_order"][:-1]  # CHANGED
        selected["initial_complete_sequence"] = facts["initial_complete_sequence"][:-1]  # CHANGED
        selected["groups"] = {"A": facts["groups"]["A"]}  # CHANGED
    # Trim case libraries to the active move (not a subsection-wide preview).
    if subsection == "C2.1" and "cases" in selected:
        terms = {2: ("one_flip",), 3: ("two_flip",), 4: ("one_flip", "two_flip", "three_flip"),
                 5: ("single", "one_flip", "two_flip")}[index]
        selected["cases"] = [case for case in facts["cases"] if any(t in case.get("name", "") for t in terms)]
    if subsection == "C2.4" and "two_bit_cases" in selected and index in (2, 3, 4):
        term = {2: "same_row", 3: "same_column", 4: "different"}[index]
        selected["two_bit_cases"] = [case for case in facts["two_bit_cases"] if term in case.get("name", "")]
    if subsection == "C4.2" and "error_cases" in selected:
        # C4.2 case scoping: M03 adds the three-flip case F; M04 needs every case already taught (to tabulate per-group counts); M05 adds the caught three-flip case G.
        keys = {2: ("baseline", "case_A_D1", "case_B_D2", "case_C_P"),
                3: ("case_D_D1_D2", "case_E_D2_D3", "case_F_D1_D2_D4"),
                4: ("case_A_D1", "case_B_D2", "case_C_P", "case_D_D1_D2", "case_E_D2_D3", "case_F_D1_D2_D4"),
                5: ("case_D_D1_D2", "case_E_D2_D3", "case_F_D1_D2_D4", "case_G_D1_D2_D3")}[index]
        selected["error_cases"] = {k: v for k, v in facts["error_cases"].items() if k in keys}
    if subsection == "C4.3" and "additional_check_alternatives" in selected:
        alternatives = selected["additional_check_alternatives"]
        if index == 2:
            selected["additional_check_alternatives"] = {"candidate_A": alternatives["candidate_A"]}
    if _policy(move).get("exact_case_selection"):
        _exact_cases(move, subsection, index, selected, facts)
        _exact_fields(move, subsection, index, selected)
    # Phase 4.3 (O-3), V4 only: C2.3-M01 keeps the assumption but not the intersection method (taught at M03).  The key is chosen by the move's
    # position, identical for P1/P2/P3; the full ``condition`` still reaches M03-M05.
    if _policy(move).get("sequenced_condition") and subsection == "C2.3" and index == 1 and "condition" in selected:
        selected["condition"] = facts["exactly_one_flip_assumption"]
    # Phase 4.4 (O-1), V4 only: values the move DISPLAYS that the Tutor could not otherwise know.  Each is already shown to that pedagogy by this move's
    # own content or an earlier move, so none is premature.  Derivable values (e.g. complete rows from the data grid) are deliberately not added.
    if _policy(move).get("display_facts"):
        for key, keep in DISPLAY_FACTS.get((subsection, move["id"].split("-")[1], index), {}).items():
            value = facts[key]
            selected[key] = {name: value[name] for name in keep} if keep else value
    return selected


# Contract V4 (C2-026 / C2-029): case selection by the move's OWN content, not by move number alone.  The legacy rule matches case names by
# substring, so C2.1-M02 and M04 also received M05's example frame (001101), and the P3 contrast moves of C2.1 / C2.4 received the case of a
# different move.  Only moves whose selection is wrong are listed; every other move keeps the legacy selection.
EXACT_CASES = {
    ("C2.1", "P1", 2): ["one_flip_position_3"], ("C2.1", "P2", 2): ["one_flip_position_3"], ("C2.1", "P3", 2): ["one_flip_position_3", "two_flips_positions_2_and_5"],
    ("C2.1", "P3", 3): ["one_flip_position_3", "two_flips_positions_2_and_5"],
    ("C2.1", "P1", 4): ["one_flip_position_3", "two_flips_positions_2_and_5", "three_flips_positions_1_2_and_5"],
    ("C2.1", "P2", 4): ["one_flip_position_3", "two_flips_positions_2_and_5", "three_flips_positions_1_2_and_5"],
    ("C2.1", "P3", 4): ["one_flip_position_3", "two_flips_positions_2_and_5", "three_flips_positions_1_2_and_5"],
    ("C2.4", "P3", 2): ["same_row", "same_column"],
    ("C2.4", "P3", 3): ["same_row", "same_column", "different_rows_and_columns"],
    ("C2.4", "P3", 4): ["same_row", "same_column", "different_rows_and_columns"],
}


def _exact_cases(move, subsection, index, selected, facts):
    names = EXACT_CASES.get((subsection, move["id"].split("-")[1], index))
    if names is None:
        return
    key = "cases" if subsection == "C2.1" else "two_bit_cases"
    selected[key] = [case for name in names for case in facts[key] if case["name"] == name]


def _dialogue_for_move(dialogue, move_id):
    first = next((i for i, row in enumerate(dialogue) if row["role"] == "TUTOR"
                  and (row.get("instructional_trace") or {}).get("pilot_move_id") == move_id), None)
    return dialogue[first:] if first is not None else []


def hint_state(move, scoped):
    """Deterministic hint state for a P2 move under a hint-ladder contract.  It depends ONLY on how many learner replies this move has had, never
    on what the learner asks for, so a repeated request cannot skip a level.  The Tutor receives at most ONE level's text per turn."""
    levels = (move.get("hint_ladder") or {}).get("levels") or []
    replies = sum(1 for row in scoped if row["role"] == "LEARNER")
    base = {"ladder_length": len(levels), "learner_replies_this_move": replies}
    if replies == 0:
        return {**base, "stage": "ask", "permitted_hint": None}
    if replies <= len(levels):
        level = levels[replies - 1]
        return {**base, "stage": "hint_if_needed", "permitted_hint": {"level": level["level"], "kind": level["kind"], "text": level["text"]}}
    return {**base, "stage": "explain", "permitted_hint": None}


HINT_RULES = """
Hint ladder (this move): see hint_policy. stage "ask": ask the authored question; give no hint.
stage "hint_if_needed": if the learner's reply is correct and complete, confirm it and
give the correct explanation (ready_for_judge=true). If it is wrong, uncertain or asks
for help, do NOT explain the answer yet: give ONLY the permitted_hint (you may rephrase
it naturally but add no facts, values, cells or conclusions), invite another attempt at
the same question and set ready_for_judge=false. stage "explain": the hints are
exhausted; address the learner's reply and give the correct explanation
(ready_for_judge=true). Never use or hint at any other level than permitted_hint."""


def _card(move):
    subsection = move["id"].split("-")[0]
    return {"id": move["id"], "policy": move["learner_response_policy"],
            "instructional_action": move["source_instructional_action"],
            "delivery_requirement": move["completion_evidence"],
            "required_concepts": {ref: _section_contract(move)["subsections"][subsection]["content_reference_legend"][ref]
                                  for ref in move["required_content_refs"]},
            "guided_question": guided_question(move), "visual_descriptor": move.get("visual")}


C4_FORMAT_RULES = """

INSTRUCTIONAL STRUCTURE AND FORMATTING RULES FOR SECTION C4 (concise delivery):
1. Length and sentences: stay inside the word range given for this pedagogy below. Prefer sentences under 30 words. State each fact once.
2. Begin with the substance of the active step. No separate hook, greeting or recap of earlier moves.
3. Separate paragraphs, list items and the question with blank lines. Never place list markers or quote symbols inside running prose.
4. Put bit strings in backticks. Bold selectively: only the verdict words (**PASS**, **FAIL**, **Detected**, **Undetected**) and the one position or group the learner must not miss. Do not bold every position, group name or number.
5. Keep every calculation the move needs (group members, flip counts, readings, verdicts). Shorten the wording, never the mathematics.
6. Do not add a Key Takeaway, summary or closing restatement unless this move's own script ends with a conclusion the learner needs."""

C4_FORMAT_BY_PEDAGOGY = {
    "P1": """
7. P1 (worked example): about 120-180 words. Walk through the steps in order, one short line or sentence per step, showing the counts and verdicts.""",
    "P2": """
7. P2 (guided practice): about 60-120 words per message. Before the question: the minimal setup, then the single authored question on its own line. After the learner's reply: confirm or correct in a few sentences, with the verified numbers.""",
    "P3": """
7. P3 (contrasting cases): about 120-180 words. Put the compared cases on separate lines, each with its sequence in backticks, count and verdict. Then one short paragraph on what stays the same and what differs.""",
}


def tutor_prompt(compiled, context, dialogue, guidance, instance, move, index, verified_learner_reply=None,
                 *, response_mode="MOVE", pending_doubt=None):
    if response_mode not in ("MOVE", "DOUBT") or (response_mode == "DOUBT" and not pending_doubt):
        raise ValueError("invalid controlled Tutor response mode")
    scoped = _dialogue_for_move(dialogue, move["id"])
    question_pending = move["learner_response_policy"] == "guided" and response_mode == "MOVE" and not any(
        m["role"] == "LEARNER" for m in scoped)
    facts, card, notice = _selected_facts(move), _card(move), None
    if question_pending and _policy(move).get("question_stage_answer_isolation"):
        from solo_harness.runtime import c2_answer_isolation as isolation
        profile = _policy(move).get("question_stage_isolation_profile", "p3")
        if isolation.isolation_applies(move):
            facts, card, notice = (isolation.question_stage_facts(move, facts, profile),
                                   isolation.question_stage_card(move, card, facts, profile), isolation.NOTICE)
        elif isolation.wording_only(move):          # facts are not answer-bearing; the authored requirement and objective wording are
            card = isolation.question_stage_card(move, card, facts, profile)
    elif question_pending and _section_contract(move).get("c4_question_stage_isolation"):      # a top-level C4 flag (C4 deliberately carries no prompt_policy)
        # C4 P2: the answer-bearing facts and the post-response requirement are withheld on the FIRST guided turn only (see c4_answer_isolation).
        from solo_harness.runtime import c4_answer_isolation as isolation4
        if isolation4.applies(move):
            facts, card, notice = (isolation4.question_stage_facts(move, facts), isolation4.question_stage_card(move, card), isolation4.NOTICE)
    hint_policy = hint_state(move, scoped) if _policy(move).get("hint_ladder") and move["id"].split("-")[1] == "P2" and response_mode == "MOVE" else None
    payload = {"source_contract_sha256": contract_hash(_progress_for(move)),
               "active_move": card, "verified_facts_for_active_move_only": facts,
               "response_mode": response_mode, "first_move_of_subsection": index == 0,
               "first_guided_question_turn": question_pending,
               "current_move_dialogue": scoped, "pending_post_approval_doubt": pending_doubt,
               **({"question_stage_notice": notice} if notice else {}),
               **({"hint_policy": hint_policy} if hint_policy else {}),
               "judge_repair_guidance_if_any": (guidance or {}).get("next_allowed_instruction")
                   if (guidance or {}).get("last_action") == "CONTINUE" else None,
               "runtime_rules": {"next_requires_learner_action": True, "no_mastery_gate": True,
                                 "visuals_server_owned": True, "no_later_move_content": True}}
    rules = """You are EkagraAI's natural, scientifically precise controlled Tutor.
Teach only the currently authored move to a novice learner in clear, connected
English. Use the active instructional action, required concepts and verified
facts; they are not a script to recite. Do not mention contract IDs, Next,
internal statuses, judge outputs or assessments. Do not invent examples or
scientific guarantees. A receiver knows the agreed checking rules and received
bits, not a pristine original. Checking bits participate in their own groups.
For P1, model the worked reasoning without demanding learner answers. For P3,
show both matched cases and explain what stays fixed, what differs and why.
For P2, on the first guided turn ask the single authored question without
revealing its answer and set ready_for_judge=false; after a learner reply,
address its meaning and supply the correct explanation even when wrong or
unsure. If they ask a clarification instead, answer it and resume that same
guided question; no correctness or mastery gate and no extra confirmation quiz.
For all pedagogies, respond to genuine doubts appropriately, with scientific
limits rather than overclaims. In DOUBT mode answer only the pending question,
then request review; do not repeat the approved lesson. The visual is passive
and is never proof of Tutor delivery. Only set ready_for_judge=true once the
required learner-visible explanation (and guided response opportunity, where
required) has occurred. Return only the Tutor JSON schema."""
    if hint_policy:
        rules += HINT_RULES

    if move["id"].startswith("C4"):
        # C4-ONLY formatting override (Prompt 8).  The shared C1-C3 block is not touched.  It replaces the earlier verbose C4 block that required a hook,
        # blanket bolding and a Key Takeaway on every move, which produced long, heavily bolded messages (and clashed with the P2 no-summary premise rule).
        rules += C4_FORMAT_RULES + C4_FORMAT_BY_PEDAGOGY[move["id"].split("-")[1]]
    return (rules + "\n[ACTIVE_MOVE_CONTEXT]\n" + json.dumps(payload, ensure_ascii=False,
            sort_keys=True, separators=(",", ":")) + "\n[OUTPUT_SCHEMA]\n" +
            json.dumps(V051TutorOutput.model_json_schema(), sort_keys=True, separators=(",", ":")))


def _progress_for(move):
    from types import SimpleNamespace
    bound = move.get("contract_id")
    return SimpleNamespace(subsection_id=move["id"].split("-")[0],
                           instructional_state={"controlled_executor": {"contract_id": bound}} if bound else {})


def judge_prompt(compiled, context, dialogue, instance, move, index, last_move, prior_evidence,
                 *, review_mode="MOVE_REVIEW", pending_doubt=None):
    if review_mode not in ("MOVE_REVIEW", "DOUBT_REVIEW") or (review_mode == "DOUBT_REVIEW" and not pending_doubt):
        raise ValueError("invalid controlled Judge review mode")
    scoped = _dialogue_for_move(dialogue, move["id"])
    payload = {"active_move": _card(move), "verified_facts_FOR_REVIEW_NOT_PROOF": _selected_facts(move),
               "learner_visible_current_move": scoped,
               "review_mode": review_mode, "pending_doubt": pending_doubt,
               "last_move_of_subsection": last_move,
               "prior_approved_move_ids": sorted(prior_evidence) if last_move else []}
    rules = """You are EkagraAI's independent Conversation Judge. Review actual
learner-visible Tutor delivery, not learner mastery. Contract/science/visual
fields are reference only, never proof of what the Tutor said. For MOVE_REVIEW,
ADVANCE only if the current move's required concepts, example or matched
comparison, and required pedagogy fidelity were actually delivered without
scientific overclaim. P2 needs a genuine learner reply opportunity and
learner-contingent resolution but not a correct learner answer. Do not demand
unnecessary confirmation questions or a hint if it was not needed.
For DOUBT_REVIEW, ADVANCE if the Tutor correctly and fully answered the pending
post-approval learner doubt; it does not re-credit the approved move.
If something specific is missing, choose CONTINUE with short actionable
repair guidance. Choose HOLD for genuine scientific/safety uncertainty. Stay
within this move: no mastery or assessment gate. Return only the simple
{decision: ADVANCE|CONTINUE|HOLD, guidance: string} schema."""
    return (rules + "\n[CURRENT_MOVE_JUDGE_CONTEXT]\n" + json.dumps(payload,
            ensure_ascii=False, sort_keys=True, separators=(",", ":")) +
            "\n[OUTPUT_SCHEMA]\n" + json.dumps(ConversationJudgeOutput.model_json_schema(),
                                                     sort_keys=True, separators=(",", ":")))


# Contract V4 (C2-029, Phase 4.2): field-level trimming for a move whose facts carry an answer that belongs to a LATER move of the same pedagogy.
# C2.3-P2-M02 asks which row and column FAIL; its receiver_corruption fact also named the changed cell (R2C3) and the change, which is the
# answer to C2.3-P2-M03 and which that pedagogy has not shown yet.  Only the received grid and the failed/passing groups are kept.
EXACT_FIELDS = {("C2.3", "P2", 2): {"receiver_corruption": ("received_grid", "failed_groups", "all_other_groups")}}


def _exact_fields(move, subsection, index, selected):
    for key, keep in EXACT_FIELDS.get((subsection, move["id"].split("-")[1], index), {}).items():
        if key in selected:
            selected[key] = {name: value for name, value in selected[key].items() if name in keep}


# Phase 4.4 (O-1): (subsection, pedagogy, move) -> {fact key: fields to keep, or None for the whole fact}.
#   C2.3-P3-M01 displays the intact AND the received grid; the Tutor was given only the intact grid, so it could not say what changed.
#   C2.3-P1/P3-M04 display the reversal at the changed cell; the Tutor was given the correction and the corrected grid but not WHICH cell.
DISPLAY_FACTS = {
    ("C2.3", "P3", 1): {"receiver_corruption": ("received_grid", "changed_position", "change")},
    ("C2.3", "P1", 4): {"localized_position": None},
    ("C2.3", "P3", 4): {"localized_position": None},
}
