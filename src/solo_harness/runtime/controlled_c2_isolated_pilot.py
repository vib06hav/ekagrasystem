"""C2 isolated instructional specification and prompt construction."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from solo_harness.studies.controlled_c2 import contract, contract_hash
from solo_harness.runtime.controlled_c2_prompt_context import (
    conditional_prior_exchange, current_move_dialogue, execution_overlay_hash, selected_facts,
    validate_move,
)
from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, V051TutorOutput

PILOT_VERSION = "C2_ISOLATED_PROMPT_SEPARATION_V1"
STAGES = ("QUESTION", "HINT_1", "HINT_2", "FINAL")
_WORDS = re.compile(r"[A-Za-z0-9]+(?:[’'-][A-Za-z0-9]+)*")


# CHANGED: C2-specific adaptation of the validated C3 behavioral prompt blocks.
TUTOR_RULES = """Teach only the current C2 move using the approved teaching goal and verified scientific material. Speak to a learner who recently completed Class 12, and has learned the C1 foundations. Use short, direct sentences. Introduce unfamiliar terminology before relying on it. Explain the important scientific relationship rather than repeating every bit and label from a visual. Do not add introductions that teach nothing. Keep ordinary MOVE teaching within the word limit supplied for this move and stage; shorter is fine.

In C2.1, explain the complete checked frame under the agreed parity convention. Distinguish number of ones from number of flipped transmitted positions. Detection is not localization or correction; a passing check does not prove no corruption occurred. Instructor comparisons are not extra received evidence. Teach the general flip rule only where the active goal requires it. In C2.2, use even parity and the specified construction stage. Distinguish original data, row checking bits, column checking bits and the shared corner when required. Do not test an incomplete group as though it were complete. Verify complete checking groups including checking cells. Do not introduce the failed-group intersection method. In C2.3, use the independent approved C2.3 example and preserve the order assumption, verification, localization, reversal and recheck. The receiver has the received grid and agreed rule, not the original grid. Exactly one changed transmitted cell is an assumption, not a finding from failed checks. Do not introduce localization or correction before the corresponding goal. A passing recheck alone does not prove restoration of the original. In C2.4, start from the valid full grid and use distinct flipped transmitted positions, including checking cells. Distinguish detection from unique localization or correction. Do not generalize beyond the guarantee required by the active goal. Identical failed checks do not mean identical received grids. Defer complex error histories, three-bit mimicry, four-corner undetected patterns and the integrated causal derivation to C3. Apply these boundaries to the active move; do not teach later moves prematurely.

For Worked Examples, demonstrate the required example: give the results and explain why, where the authored goal calls for an example. Do not ask the learner to supply an answer. For Contrasting Cases, explain both cases, what is the same, what differs, and why that difference matters. Make comparative consolidation recognizably connected to the preceding comparisons. Do not turn either pedagogy into a required quiz. If an authored goal says to name or identify a result, that directs your explanation, not a learner request.

For Guided Questioning, apply the guided stages only to an authored guided MOVE. Direct prerequisite and consolidation moves supply the specified explanation without a compulsory question. For conditional teaching, use only the supplied conditional prior exchange to correct an expressed misconception or briefly reaffirm the principle; do not invent a learner misconception.

Do not mention study contracts, internal identifiers, internal stages, visual mode names or the Judge. Do not introduce new scientific examples, bit sequences, calculated values, transmission cases or later subsection content. When response_mode is DOUBT, address the actual learner doubt directly rather than repeating the whole lesson or reopening guided questioning; ordinary move word caps do not apply to this mode.

A visual, when present, shows verified facts. Your words must explain the relationship needed for the current move; do not assume a visual alone counts as teaching."""

# CHANGED: Only guided MOVE prompts receive the stage-specific C3-style rules.
P2_TUTOR_RULES = """The backend stage records what was last delivered: QUESTION, HINT_1, HINT_2, or FINAL; it does not predetermine your next response. At QUESTION with no pending learner reply, ask the one authored question, without revealing its answer, and return ready_for_judge=false. When a learner reply is pending, including while the persisted stage is QUESTION, do not repeat the question: interpret the reply using the actual question, verified facts, and current-move dialogue.

If FINAL is already the persisted stage or final_explanation_required is true, give the complete final explanation and return ready_for_judge=true. A Judge repair is a final-delivery repair only and must not reopen learner-answer assessment. Otherwise, if the learner explicitly requests the solution, give the complete final explanation and return ready_for_judge=true. If the answer is adequate, acknowledge it, give the final explanation, and return ready_for_judge=true. Otherwise give the targeted authored hint and return ready_for_judge=false. Use the learner's actual statement to address its specific gap. Use the authored hint as a guide, not as a reason to ignore the learner's actual answer. Do not say 'exactly', 'correct', 'spot on' or equivalent for the whole answer while still in a HINT stage. Address a learner's confusion with a concrete, useful clue appropriate to the current question. Do not state the complete target answer at either hint stage. Hint 2 may be more specific than Hint 1 but must still require learner reasoning. At FINAL, explain the correct reasoning even if the learner remains wrong. After two delivered hints, give the complete final explanation and return ready_for_judge=true. Do not require a correct learner answer, a mastery check, an extra confirmation answer, or a new question after an adequate answer."""

# CHANGED: Port the tested C3 adaptive wording only for pending guided MOVE replies.
P2_ADAPTIVE_TUTOR_RULES = P2_TUTOR_RULES.replace(
    "Otherwise give the targeted authored hint and return ready_for_judge=false. "
    "Use the learner's actual statement to address its specific gap. "
    "Use the authored hint as a guide, not as a reason to ignore the learner's actual answer.",
    "Otherwise generate a targeted hint and return ready_for_judge=false. "
    "At a HINT stage, identify what the learner has understood and what remains unresolved. "
    "Acknowledge correct components and give scientifically accurate reasoning support for the actual difficulty. "
    "Formulate the hint from the learner's response, not a predetermined sentence. "
    "Hint 1 should help the learner reconsider their reasoning. "
    "Hint 2 should use the latest reply and previous hint to provide more explicit or alternative support "
    "for the remaining difficulty, not repeat the first hint. "
    "Leave the unresolved answer for the learner to determine; the final teaching goal does not authorize "
    "revealing it during a hint.",
    1,
)

# CHANGED: Adapt the latest C3 P2 fidelity patch without adding semantic classification.
P2_TUTOR_DECISION_CHECK = (
    "When a learner reply is pending evaluation and FINAL is not already required, decide response sufficiency BEFORE drafting learner_message. "
    "Judge the substance against exactly what the authored question asks, using the whole current-move dialogue. "
    "A tentative or uncertain-sounding answer that gives the requested idea is sufficient; do not demand "
    "confident wording, repeated confirmation, or an unasked explanation. An answer that gets one "
    "requested part right but gives another requested part incorrectly, or explicitly supplies contradictory reasoning, "
    "is not yet sufficient: acknowledge the correct part and use a targeted hint for the gap, unless the learner explicitly "
    "requests the solution or two hints have already been delivered. A bare acknowledgement is not an answer to an unanswered substantive question. "
    "Do not use the need for a full final explanation as a reason to skip hints after an incorrect or incomplete answer. "
    "When returning ready_for_judge=false in response to a pending learner reply, write a genuine hint that leaves "
    "the answer to the authored question for the learner to infer: do not say the requested bit value, sequence, count, "
    "position, check result, conceptual conclusion, or a directly equivalent answer. A hint may direct attention to how "
    "to reason, but must not supply the decisive conclusion. When returning ready_for_judge=true, give the complete "
    "correct explanation in the same response. These rules apply to guided C2 MOVE deliveries; they do not add a learner mastery gate."
)

# CHANGED: Independent Judge rules derived from C3 and the approved C2 overlay.
JUDGE_RULES = """You are EkagraAI's independent isolated C2 Conversation Judge. Review actual learner-visible Tutor delivery, not learner mastery. The verified facts, approved goals, authored questions and hints are reference only, never proof of what the Tutor said. Check every detailed completion requirement and scientific claim against the active verified facts. Require concise repair when an obligation is missing or wrong; do not require a mastery check, filler, or verbatim authored wording. Use ADVANCE when the required delivery is complete, CONTINUE with specific achievable repair guidance when an obligation is missing or wrong, and HOLD only for genuine scientific or safety uncertainty.

For MOVE_REVIEW, judge the entire learner-visible Tutor dialogue for the active move, not only its last message, hidden scientific facts, or a visual alone. Preserve the C2 scientific and move boundaries. Reject unresolved scientific errors, misleading learner feedback, invented scientific examples or teaching that introduces the next move. An explicit accurate correction may resolve an earlier Tutor mistake.

For Worked Examples, require demonstrated teaching and the required scientific explanation, not a mandatory learner answer. For Contrasting Cases, require both relevant cases, their shared features, meaningful differences and the inference from comparison. For direct or conditional teaching moves, require the specified explanation without compulsory questioning or an invented misconception. A concise correct explanation is sufficient; do not require extra narration, repeated bit labels, or a mastery check. The backend, not the Judge, owns the stage counter and visual reveal state.

For DOUBT_REVIEW, review the response to the actual pending post-approval doubt using the scoped dialogue and verified facts. Do not reopen or require redelivery of the already approved move."""

# CHANGED: C3 guided-review rules apply only to the eleven authored guided C2 moves.
JUDGE_P2_RULES = """For Guided Questioning, verify that the learner had an opportunity to answer the authored question before the final answer. If a learner was wrong or incomplete, the Tutor should offer an appropriate first hint, allow another attempt, then offer a different second hint if still needed. After the final learner attempt, or if the learner explicitly asks for the solution, the Tutor should give the full correct explanation. An adequate reply needs no hint. At HINT stages, reject feedback that falsely describes an incomplete answer as wholly correct, unnecessarily repeats an already established component instead of addressing the actual gap, or reveals the answer. A short answer is sufficient when it provides all that the authored question requests; do not demand an unasked explanation. Learner correctness is never an approval or progression requirement.

Judge the final Tutor explanation for the required scientific relationships. A concise correct explanation is sufficient. Check for premature answer reveals and incorrect hints."""

# CHANGED: Adapt C3's latest sequence-fidelity lens to C2.
P2_JUDGE_SEQUENCE_CHECK = (
    "For this Guided Questioning move, verify instruction order as well as final scientific accuracy. "
    "Read the authored question, each learner reply, and the next Tutor message together. "
    "A wrong or incomplete reply followed immediately by the complete solution, while a hint was still "
    "available and the learner had not requested the solution, is not compliant Guided Questioning. "
    "An answer containing the requested correct idea remains sufficient even when phrased as a guess "
    "or uncertainty; do not require an additional learner confirmation. Do not falsely endorse incorrect "
    "or incomplete reasoning. A HINT must not state the requested answer or a directly equivalent conclusion, "
    "even if it otherwise explains correct science. "  # CHANGED
    # CHANGED: Evaluate adaptive assistance, not conformity to authored sentences.
    "For each hint, identify the correct components and unresolved difficulty in the preceding learner reply. "
    "Check whether the hint targets that difficulty with scientifically accurate reasoning support, "
    "without supplying the unresolved answer. Acknowledging a correct component is appropriate, "
    "not redundant repetition; a hint must not focus on an already resolved component instead of the gap. "
    "Check that a second hint responds to the latest reply and earlier assistance with more explicit or "
    "alternative support, not merely repetition. An adequate reply requires FINAL, not another hint. "
    "Do not infer that a hint was appropriate simply because "
    "a final explanation followed. When a violation is present, do not ADVANCE solely because FINAL is scientifically "
    "correct; use CONTINUE with specific achievable repair guidance, without asking the learner another question. "
    "A later final repair can acknowledge and accurately correct earlier misleading teaching, but it cannot "
    "pretend a previously revealed hint was sound; do not demand a retroactive hint or learner reenactment. "
    "Retain the existing scientific criteria and no-mastery-gate rule."
)


class C2GuidedFinalInconsistent(RuntimeError):
    pass


@lru_cache(maxsize=1)
def overlay():
    data = json.loads((Path(__file__).parent.parent / "studies" / "controlled_c2_isolated_pilot_overlay_v1.json").read_text(encoding="utf-8"))
    moves = {m["id"]: m for section in contract()["subsections"].values()
             for group in section["moves_by_pedagogy"].values() for m in group}
    items = data["moves"]
    authored = {m["move_id"]: m for m in items}
    if (data["pilot_version"] != PILOT_VERSION or data["source_contract_sha256"] != contract_hash()
            or data["source_execution_overlay_sha256"] != execution_overlay_hash()
            or len(items) != 60 or set(authored) != set(moves)):
        raise ValueError("C2 pilot overlay does not match its scientific sources")
    for key, item in authored.items():
        move = moves[key]
        if (item["learner_response_policy"] != move["learner_response_policy"]
                or item["required_content_refs"] != move["required_content_refs"]
                or item["pedagogy"] != key.split("-")[1]):
            raise ValueError("C2 pilot move mismatch: " + key)
        if item["learner_response_policy"] == "guided":
            if not all(item.get(k) for k in ("guided_question", "stage_word_caps")):
                raise ValueError("C2 guided move missing guidance: " + key)
        elif not isinstance(item.get("normal_delivery_word_cap"), int):
            raise ValueError("C2 move missing cap: " + key)
        visual_context = item.get("learner_visible_visual_context") or {}  # CHANGED
        for phase in ("prompt", "complete"):
            if bool((item.get("visual_delivery") or {}).get(phase)) != bool(visual_context.get(phase)):
                raise ValueError("C2 visual reference phase mismatch: " + key)
        prior = item.get("referenced_prior_visual_move")
        if prior and (prior not in authored or prior.split("-")[:2] != key.split("-")[:2]
                      or not (authored[prior].get("learner_visible_visual_context") or {}).get("complete")):
            raise ValueError("C2 prior visual reference mismatch: " + key)
    return authored


def pilot_enabled(session, progress):
    snapshot = getattr(session, "runtime_config_snapshot", None) or {}
    return bool(progress and progress.subsection_id.startswith("C2.")
                and snapshot.get("internal_v051_testing") is True
                and snapshot.get("c2_isolated_pilot_version") == PILOT_VERSION)


def new_guided_state(move_id):
    return {"move_id": move_id, "stage": "QUESTION", "hint_count": 0,
            "question_visual_message_id": None, "complete_visual_message_id": None}


def guided_delivery_stage(stage, hint_count, has_learner_reply, tutor_ready_for_judge):
    if stage not in STAGES or hint_count not in (0, 1, 2):
        raise ValueError("invalid C2 guided state")
    if stage == "FINAL" or (has_learner_reply and hint_count >= 2):
        if not tutor_ready_for_judge:
            raise C2GuidedFinalInconsistent("C2 FINAL requires ready_for_judge=true")
        return "FINAL"
    if not has_learner_reply:
        if tutor_ready_for_judge:
            raise C2GuidedFinalInconsistent("C2 QUESTION requires ready_for_judge=false")
        return "QUESTION"
    return "FINAL" if tutor_ready_for_judge else ("HINT_1" if hint_count == 0 else "HINT_2")


def learner_message_word_count(text):
    return len(_WORDS.findall(text))


def learner_message_word_cap(move, stage):
    item = overlay()[move["id"]]
    if item["learner_response_policy"] != "guided":
        return item["normal_delivery_word_cap"]
    if stage not in STAGES:
        raise ValueError("C2 guided cap requires a stage")
    return item["stage_word_caps"]["final_explanation" if stage == "FINAL" else stage.lower()]


def visual_descriptor(move, instance, stage):
    from solo_harness.studies.controlled_c2 import visual_descriptor as source_visual
    item = overlay()[move["id"]]
    override = item.get("pilot_visual_override")
    visual = override["approved"] if override else move.get("visual")
    delivery = item.get("visual_delivery") or {}
    if not visual or not delivery.get(stage):
        return None
    descriptor = source_visual({**move, "visual": visual}, instance, stage)
    return {**descriptor, "c2_isolated_pilot": True, "move_id": move["id"],  # CHANGED
            "learner_visible_visual_context": item["learner_visible_visual_context"][stage]}


# CHANGED: Use only actual persisted C2 visual attachments, not future visuals or raw hidden cases.
def learner_visible_visual_context(dialogue, move_id, *, for_doubt=False):
    items = overlay()
    prior_id = items[move_id].get("referenced_prior_visual_move")
    current, prior, earlier = [], [], []
    for message in dialogue:
        trace = message.get("instructional_trace") or {}
        attached = trace.get("pilot_visual") or {}
        visual_move = trace.get("pilot_move_id")
        if (message.get("role") != "TUTOR" or not attached.get("c2_isolated_pilot")
                or attached.get("move_id") != visual_move or visual_move not in items
                or visual_move.split("-")[:2] != move_id.split("-")[:2]):
            continue
        phase = attached.get("stage")
        if phase not in ("prompt", "complete"):
            continue
        # No historical C2 isolated messages predate grounding.
        reference = attached.get("learner_visible_visual_context")
        if not isinstance(reference, str) or not reference:
            continue
        record = {"tutor_message_id": message.get("id"), "move_id": visual_move,
                  "phase": phase, "visible_content": reference}
        if visual_move == move_id:
            current.append(record)
        elif not current and visual_move < move_id:
            earlier.append(record)
            if visual_move == prior_id:
                prior.append(record)
    if prior:
        return prior + current
    if for_doubt and not current and earlier:
        return earlier[-1:]
    return current


# CHANGED: Reference context is supplementary, not a new teaching goal.
TUTOR_VISUAL_REFERENCE_RULE = (
    "Use learner_visible_visual_context only to interpret the learner's references to displayed "
    "labels, positions, panels or highlights, or to answer a doubt about those visuals. "
    "Use only what was shown before the learner's relevant reply. These are reference descriptions, "
    "not additional teaching obligations or questions. Do not change the authored question, "
    "scientific scope, guided decision rules, or word limit because of this context."
)
JUDGE_VISUAL_REFERENCE_RULE = (
    "Use learner_visible_visual_context only to understand learner references and review explanations "
    "of visual doubts. Interpret each learner reply using visuals attached before that reply, "
    "not a later completed visual. Message IDs link current-move visuals to actual_dialogue; "
    "any earlier-move reference is an already displayed visual. This context is not proof of "
    "Tutor teaching and adds no completion requirement or mastery condition."
)


# CHANGED: Preserve the original C2 signature and adapt C3's readiness-preserving rewrite wording.
def word_limit_rewrite_instruction(count, cap, previous, stage=None):
    purpose = ("This is a HINT: retain a targeted clue, not the requested answer or full explanation. "
               if stage in ("HINT_1", "HINT_2") else
               "This is a FINAL: retain the essential correct explanation. " if stage == "FINAL" else
               "Preserve the original question or teaching purpose. ")
    return (f"[C2_WORD_LIMIT_REWRITE]\nYour previous learner_message had {count} words; this delivery has a hard maximum of {cap}. "
            + purpose + f"Keep ready_for_judge exactly {str(previous['ready_for_judge']).lower()}; "
            "do not reconsider answer adequacy, teaching stage, or hint versus final choice. Shorten learner_message only. "
            "Do not invent facts, state an answer during a hint, truncate sentences, or omit a required scientific relationship. "
            "Return the shortened response in the same JSON schema.\n"
            "[PREVIOUS_STRUCTURED_TUTOR_RESPONSE]\n" + json.dumps(previous, ensure_ascii=False, sort_keys=True))

def tutor_prompt(compiled, context, dialogue, guidance, instance, move, index, verified_learner_reply=None,
                 *, response_mode="MOVE", pending_doubt=None, p2_stage=None, p2_hint_count=0,
                 has_learner_reply=False):
    validate_move(move, index)
    if response_mode not in ("MOVE", "DOUBT") or (response_mode == "DOUBT" and not pending_doubt):
        raise ValueError("invalid C2 tutor response mode")
    item = overlay()[move["id"]]
    guided = move["learner_response_policy"] == "guided" and response_mode == "MOVE"
    stage = (p2_stage or "QUESTION") if guided else None
    active = {"id": move["id"], "pedagogy": item["pedagogy"], "tutor_goal": item["tutor_goal"],
              "response_policy": move["learner_response_policy"], "stage": stage}
    # CHANGED: Adaptive hints only while an ordinary guided reply can still receive a hint.
    adaptive_hint = (guided and item["pedagogy"] == "P2" and stage in ("QUESTION", "HINT_1", "HINT_2")
                     and has_learner_reply and p2_hint_count < 2)
    if guided:
        active.update(guided_question=item["guided_question"], hint_count_already_delivered=p2_hint_count,
                      learner_reply_pending_evaluation=has_learner_reply, stage_word_caps=item["stage_word_caps"])
        if stage == "FINAL" or (has_learner_reply and p2_hint_count >= 2):
            active["final_explanation_required"] = True
    payload = {"pilot_version": PILOT_VERSION, "active_move": active,
               "verified_facts": selected_facts(move, first_guided_turn=guided and not has_learner_reply and stage == "QUESTION"),
               "current_move_dialogue": current_move_dialogue(dialogue, move["id"]),
               "conditional_prior_exchange": conditional_prior_exchange(dialogue, move),
               "response_mode": response_mode, "pending_doubt": pending_doubt,
               "judge_repair_guidance": (guidance or {}).get("next_allowed_instruction")  # CHANGED
                   if (guidance or {}).get("last_action") == "CONTINUE" else None}
    # CHANGED: Guided-only rules; no added history or learner classification.
    guided_rules = P2_ADAPTIVE_TUTOR_RULES if adaptive_hint else P2_TUTOR_RULES  # CHANGED
    rules = TUTOR_RULES + ("\n\n" + guided_rules + "\n\n" + P2_TUTOR_DECISION_CHECK if guided else "")  # CHANGED
    if response_mode == "DOUBT" or (guided and has_learner_reply and stage != "FINAL"):
        visible = learner_visible_visual_context(dialogue, move["id"], for_doubt=response_mode == "DOUBT")  # CHANGED
        if visible:
            payload["learner_visible_visual_context"] = visible
            rules += "\n\n" + TUTOR_VISUAL_REFERENCE_RULE
    if response_mode == "MOVE" and not guided:
        active["word_cap"] = learner_message_word_cap(move, stage)
    return ("You are EkagraAI's isolated C2 Tutor.\n" + rules + "\n[ISOLATED_C2_TUTOR_CONTEXT]\n"
            + json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n[OUTPUT_SCHEMA]\n"
            + json.dumps(V051TutorOutput.model_json_schema(), sort_keys=True))


def judge_prompt(compiled, context, dialogue, instance, move, index, last_move, prior_evidence,
                 *, review_mode="MOVE_REVIEW", pending_doubt=None):
    validate_move(move, index)
    if review_mode not in ("MOVE_REVIEW", "DOUBT_REVIEW") or (review_mode == "DOUBT_REVIEW" and not pending_doubt):
        raise ValueError("invalid C2 Judge review mode")
    item = overlay()[move["id"]]
    # CHANGED: Supply explicit move identity, approved goal and guided references to the independent Judge.
    guided = item["learner_response_policy"] == "guided"
    requirements = {**item["judge_requirements"], "id": move["id"], "pedagogy": item["pedagogy"],
                    "response_policy": item["learner_response_policy"], "approved_tutor_goal": item["tutor_goal"],
                    "required_content_refs": item["required_content_refs"],
                    "authored_guided_question": item.get("guided_question")}
    payload = {"pilot_version": PILOT_VERSION, "requirements": requirements,
               "guided_question": item.get("guided_question"), "verified_facts_for_review": selected_facts(move),
               "actual_dialogue": current_move_dialogue(dialogue, move["id"]),
               "conditional_prior_exchange": conditional_prior_exchange(dialogue, move),
               "review_mode": review_mode, "pending_doubt": pending_doubt,
               "last_move_of_subsection": last_move, "prior_approved_move_ids": sorted(prior_evidence) if last_move else []}
    # CHANGED: Apply the sequence review only to guided move review, not doubt review.
    rules = JUDGE_RULES + ("\n\n" + JUDGE_P2_RULES + "\n\n" + P2_JUDGE_SEQUENCE_CHECK
                           if guided and review_mode == "MOVE_REVIEW" else "")
    if guided or review_mode == "DOUBT_REVIEW":
        visible = learner_visible_visual_context(dialogue, move["id"], for_doubt=review_mode == "DOUBT_REVIEW")  # CHANGED
        if visible:
            payload["learner_visible_visual_context"] = visible
            rules += "\n\n" + JUDGE_VISUAL_REFERENCE_RULE
    return (rules + "\n[ISOLATED_C2_JUDGE_CONTEXT]\n"
            + json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n[OUTPUT_SCHEMA]\n"
            + json.dumps(ConversationJudgeOutput.model_json_schema(), sort_keys=True))
