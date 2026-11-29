"""C4 end-to-end runtime scenarios (Prompt 6/8).

These tests drive the REAL runtime: the ORM (in-memory/file SQLite), ``SessionRuntime`` (state machine and Judge application),
``AIExecutionRuntime`` (prompt assembly, call lifecycle, chaining Tutor -> Conversation Judge), and the actual FastAPI ``/session`` page.
Only the language model is replaced, by a programmable stand-in that (a) records every Tutor and Judge prompt exactly as a model would receive it and
(b) returns scripted Tutor messages and Judge decisions.

LIMITS, stated plainly: the stand-in does not judge learner text, so these tests validate the system around the model (context, scoping, leakage
protection, state machine, repair bounds, persistence, recovery, rendering), not model quality.  They cannot show that a real Tutor follows the
script or that a real Judge accepts good reasoning and rejects keyword matches; that needs a live-model run.

In this system the Conversation Judge reviews the TUTOR'S DELIVERY against the move's required content ("Review actual learner-visible Tutor
delivery, not learner mastery"; contract guard "no mastery, correct-answer, or compulsory confirmation gate during teaching").  A learner's
incorrect answer therefore does not block a move; an incomplete delivery does (Judge CONTINUE -> repair).  Scenarios B and C are written to that
real policy.
"""
import asyncio
import json
import os
import re
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session as SQLSession, sessionmaker
from starlette.middleware.sessions import SessionMiddleware

from solo_harness.db.base import Base
from solo_harness.db.models import Attempt, LLMCall, Message, ProtocolEvent, Session, SubsectionProgress, AssessmentInstance, ConversationJudgeDecision
from solo_harness.runtime import c4_answer_isolation as isolation4
from solo_harness.runtime import controlled_unified_prompts as prompts
from solo_harness.runtime.ai import AIExecutionRuntime, PreparedLLMRequest, RawLLMResponse, _MAX_AUTONOMOUS_REVIEWS
from solo_harness.runtime.controlled_executor import contract, contract_hash, state
from solo_harness.runtime.engine import SessionRuntime
from solo_harness.runtime.master_console import create_master_session
from solo_harness.studies.activation import activate
from solo_harness.studies.scientific_v051 import load_scientific_v051
from solo_harness.studies.v051_native_compiler import compile_v051
from solo_harness.web import ParticipantApplication, participant_router

from test_unified_c1_c4_sqlite_runtime import _db, _close_db, _settings

ROOT = Path(__file__).resolve().parents[1]
SCIENTIFIC = ROOT / "studies/networks_error_detection_parity_f1/v0.5"
C4 = contract("C4")
SUBSECTIONS = list(C4["subsections"])
PEDS = ("P1", "P2", "P3")
TUTOR_MARK, JUDGE_MARK = "[ACTIVE_MOVE_CONTEXT]", "[CURRENT_MOVE_JUDGE_CONTEXT]"
MOVE_ID = re.compile(r"C[1-4]\.\d-P[123]-M\d\d")
COVERAGE: dict[str, dict] = {}


def _payload(system, mark):
    return json.loads(system.split(mark + "\n", 1)[1].split("\n[OUTPUT_SCHEMA]", 1)[0])


def _roundtrip(value):
    return json.loads(json.dumps(value, ensure_ascii=False))


# --------------------------------------------------------------------------------------------------------------- the programmable stand-in
class ProgrammableLLM:
    """Records every request; Tutor text and Judge decisions are scripted per move."""

    def __init__(self):
        self.tutor, self.judge = [], []
        self.decisions: dict[str, list] = {}          # move id -> queue of (decision, guidance); empty queue means ADVANCE
        self.default_decision = ("ADVANCE", "Author-approved move completed.")
        self.premature_ready = False
        self.always = None                            # force one decision for every Judge call
        self.texts: dict[str, list] = {}              # move id -> queue of scripted Tutor texts (empty queue -> the neutral placeholder)

    def prepare(self, request):
        return PreparedLLMRequest(request, {}, "{}", {})

    async def send(self, prepared):
        request = prepared.request
        system = "\n".join(m.content for m in request.messages)
        if request.logical_role == "TUTOR":
            try:
                payload = _payload(system, TUTOR_MARK)
                move_id = payload["active_move"]["id"]
                guided = payload["active_move"]["policy"] == "guided"
                replied = any(turn["role"] == "LEARNER" for turn in payload["current_move_dialogue"])
            except (IndexError, KeyError, ValueError):                       # C1 uses its own prompt builder; only the move id matters here
                move_id = MOVE_ID.search(system).group()
                sub, ped, _ = move_id.split("-")
                guided = next(m for m in contract(sub.split(".")[0])["subsections"][sub]["moves_by_pedagogy"][ped] if m["id"] == move_id)["learner_response_policy"] == "guided"
                payload, replied = {"active_move": {"id": move_id}}, False
            ready = True if self.premature_ready else (not guided or replied)
            self.tutor.append({"move_id": move_id, "system": system, "payload": payload, "ready": ready})
            queue = self.texts.get(move_id)
            message = queue.pop(0) if queue else f"[scripted Tutor turn {sum(1 for t in self.tutor if t['move_id'] == move_id)} for {move_id}]"
            body = {"learner_message": message, "ready_for_judge": ready}
        elif request.logical_role == "CONVERSATION_JUDGE":
            try:
                payload = _payload(system, JUDGE_MARK)
                move_id = payload["active_move"]["id"]
            except (IndexError, KeyError, ValueError):
                move_id = MOVE_ID.search(system).group()
                payload = {"active_move": {"id": move_id}}
            queue = self.decisions.get(move_id)
            decision, guidance = self.always or (queue.pop(0) if queue else self.default_decision)
            self.judge.append({"move_id": move_id, "system": system, "payload": payload, "decision": decision})
            body = {"decision": decision, "guidance": guidance}
        else:
            raise AssertionError(f"unexpected LLM role during teaching: {request.logical_role}")
        return RawLLMResponse(None, 200, json.dumps(body), {"choices": [{"message": {"parsed": body}}]}, body, "stop", False, {}, 1)


class Course:
    """A C4 teaching session plus the real runtimes that serve it."""

    def __init__(self, db, runtime, version_id, pedagogy, llm=None, section="C4"):
        self.db, self.runtime, self.llm = db, runtime, llm or ProgrammableLLM()
        self.ai = AIExecutionRuntime(runtime, self.llm, _settings())
        self.session = create_master_session(db, runtime, version_id, section=section, pedagogy=pedagogy, mode="teaching")
        self.sid, self.pedagogy = self.session.id, pedagogy

    def tutor(self, learner_text=None):
        call = self.ai.reserve_tutor(self.db, self.sid, learner_text=learner_text)
        asyncio.run(self.ai.execute(self.db, call))
        self.db.expire_all()

    def active(self):
        return self.db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == self.sid, SubsectionProgress.status == "ACTIVE"))

    def status(self):
        return state(self.active())["status"]

    def next(self):
        version = state(self.active())["approval_version"]
        moved = self.runtime.continue_controlled_c11_move(self.db, self.sid, version)
        self.db.expire_all()
        return moved

    def tutor_messages(self, move_id):
        return [m for m in self.db.scalars(select(Message).where(Message.attempt_id == self.db.get(Session, self.sid).current_attempt_id, Message.role == "TUTOR")
                                           .order_by(Message.sequence_no)).all() if (m.instructional_trace or {}).get("pilot_move_id") == move_id]


@pytest.fixture
def env():
    base = _db()                                     # patches the SQLite-incompatible column types for this process
    compiled = compile_v051(load_scientific_v051(SCIENTIFIC))
    version = activate(base, compiled, make_active=True, allow_unified_candidate=True)
    runtime = SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
    try:
        yield base, runtime, version, compiled
    finally:
        _close_db(base)


# ======================================================================================================== A. successful path, all 45 combinations
def _verify_tutor_turn(turn, move, *, question_stage):
    p = turn["payload"]
    assert p["active_move"]["id"] == move["id"] and p["active_move"]["policy"] == move["learner_response_policy"]
    assert p["active_move"]["required_concepts"].keys() == set(move["required_content_refs"])
    assert p["active_move"]["visual_descriptor"] == move["visual"]
    assert p["active_move"]["guided_question"] == prompts.guided_question(move)
    assert p["source_contract_sha256"] == contract_hash(prompts._progress_for(move))
    assert p["first_guided_question_turn"] is question_stage
    full = _roundtrip(prompts._selected_facts(move))
    if question_stage:
        assert p["verified_facts_for_active_move_only"] == _roundtrip(isolation4.question_stage_facts(move, prompts._selected_facts(move)))
        assert p["active_move"]["delivery_requirement"] == isolation4.NEUTRAL_REQUIREMENT
        assert "question_stage_notice" in p
    else:
        assert p["verified_facts_for_active_move_only"] == full
        assert p["active_move"]["delivery_requirement"] == move["completion_evidence"]
        assert p["active_move"]["instructional_action"] == move["source_instructional_action"]
    assert p["runtime_rules"]["no_later_move_content"] and p["runtime_rules"]["no_mastery_gate"]
    assert set(MOVE_ID.findall(turn["system"])) == {move["id"]}        # no other move's identifier or content reaches the Tutor


def _verify_judge_turn(turn, move, tutor_ids, prior_ids):
    p = turn["payload"]
    assert p["active_move"]["id"] == move["id"] and p["review_mode"] == "MOVE_REVIEW"
    assert p["active_move"]["delivery_requirement"] == move["completion_evidence"]          # the Judge always keeps the full requirement
    assert p["active_move"]["instructional_action"] == move["source_instructional_action"]
    assert p["verified_facts_FOR_REVIEW_NOT_PROOF"] == _roundtrip(prompts._selected_facts(move))     # ... and the full facts, even for a P2 question stage
    assert {t["id"] for t in p["learner_visible_current_move"] if t["role"] == "TUTOR"} <= set(tutor_ids)
    assert set(MOVE_ID.findall(turn["system"])) <= {move["id"], *prior_ids}                # only the active move, plus approved ids on a subsection's last move
    assert "exact_delivery" not in turn["system"]


@pytest.mark.parametrize("pedagogy", PEDS)
def test_A_successful_learning_path_through_all_fifteen_c4_moves(env, pedagogy):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, pedagogy)
    attempt = db.get(Attempt, course.session.current_attempt_id)
    assert attempt.pedagogy_id == pedagogy and course.session.current_transition_id == "C4"
    seen_order = []
    for s_index, sid in enumerate(SUBSECTIONS):
        moves = C4["subsections"][sid]["moves_by_pedagogy"][pedagogy]
        assert course.active().subsection_id == sid
        for i, move in enumerate(moves):
            guided = move["learner_response_policy"] == "guided"
            row = {"id": move["id"], "subsection": sid, "pedagogy": pedagogy, "move": i + 1, "refs": move["required_content_refs"],
                   "visual_mode": (move["visual"] or {}).get("mode"), "checks": {}}
            before_t, before_j = len(course.llm.tutor), len(course.llm.judge)
            course.tutor()
            assert state(course.active())["move_index"] == i                     # the active move is the one expected: no skip, no repeat
            first = course.llm.tutor[before_t]
            _verify_tutor_turn(first, move, question_stage=guided)
            first_msgs = course.tutor_messages(move["id"])
            if guided:
                assert course.status() == "AWAITING_LEARNER" and len(course.llm.judge) == before_j      # no Judge until a real learner reply
                visual = first_msgs[0].instructional_trace.get("pilot_visual")
                assert (visual or {}).get("stage") == "prompt" if move["visual"] else visual is None
                course.tutor(learner_text="Here is my reasoning about this question.")
                second = course.llm.tutor[before_t + 1]
                _verify_tutor_turn(second, move, question_stage=False)             # after the reply the Tutor gets the full facts to explain
                assert "Here is my reasoning about this question." in json.dumps(second["payload"]["current_move_dialogue"])
                row["checks"]["question_stage_isolation_then_full_facts"] = True
                if move["visual"]:
                    after = [m.instructional_trace.get("pilot_visual") for m in course.tutor_messages(move["id"])]
                    assert any(v and v["stage"] == "complete" and v["mode"] == move["visual"]["mode"] for v in after)
                    row["checks"]["visual_prompt_then_complete"] = True
            else:
                visual = first_msgs[0].instructional_trace.get("pilot_visual")
                if move["visual"]:
                    assert visual and visual["stage"] == "complete" and visual["mode"] == move["visual"]["mode"] and visual["subsection_id"] == sid
                    assert visual["fixed_cases"] == _roundtrip(prompts._selected_facts(move))
                    row["checks"]["visual_complete"] = True
                else:
                    assert visual is None
            assert course.status() == "APPROVED_AWAITING_NEXT"
            judge = course.llm.judge[before_j:]
            assert len(judge) == 1 and judge[0]["decision"] == "ADVANCE"
            tutor_ids = [str(m.id) for m in course.tutor_messages(move["id"])]
            prior = [m["id"] for m in moves[:i]] if i == len(moves) - 1 else []          # the Judge sees approved ids only on a subsection's last move
            _verify_judge_turn(judge[0], move, tutor_ids, prior)
            progress = course.active()
            assert move["id"] in progress.move_evidence and set(move["required_content_refs"]) <= set(progress.content_evidence)
            row["checks"].update({"scoped_facts_and_card_match_contract": True, "judge_context_full_and_unleaked": True, "evidence_recorded_for_required_refs": True})
            moved = course.next()
            seen_order.append(move["id"])
            if i < len(moves) - 1:
                assert moved["id"] == moves[i + 1]["id"]
            elif s_index < len(SUBSECTIONS) - 1:
                assert moved["id"] == C4["subsections"][SUBSECTIONS[s_index + 1]]["moves_by_pedagogy"][pedagogy][0]["id"]
            else:
                assert moved is None
            COVERAGE[move["id"]] = row
    assert seen_order == [m["id"] for s in SUBSECTIONS for m in C4["subsections"][s]["moves_by_pedagogy"][pedagogy]]
    session = db.get(Session, course.sid)
    assert session.phase == "PAAS_PENDING"                                        # one section-level handoff after C4.3, not one per subsection
    events = [e.event_type for e in db.scalars(select(ProtocolEvent).where(ProtocolEvent.session_id == course.sid)).all()]
    assert events.count("CONTROLLED_C11_MOVE_APPROVED") == 15 and events.count("CONTROLLED_C1_ASSESSMENT_HANDOFF") == 1
    assert events.count("CONTROLLED_C1_SUBSECTION_CONTINUED") == 2 and events.count("CONTROLLED_C11_MOVE_CONTINUED") == 12
    # research integrity: pedagogy fixed for the attempt, no assessment or writer/reviewer calls were created during teaching
    assert db.get(Attempt, course.session.current_attempt_id).pedagogy_id == pedagogy
    assert db.scalars(select(AssessmentInstance).where(AssessmentInstance.session_id == course.sid)).all() == []
    assert {c.purpose for c in db.scalars(select(LLMCall).where(LLMCall.session_id == course.sid)).all()} == {"TUTOR", "CONVERSATION_JUDGE"}


# ======================================================================================================== B. incomplete delivery and repair
def test_B_incomplete_delivery_is_repaired_before_the_move_is_approved(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1")
    move = C4["subsections"]["C4.1"]["moves_by_pedagogy"]["P1"][0]
    guidance = "Delivery missing: the explicit statement that a group is an agreed list of positions."
    course.llm.decisions[move["id"]] = [("CONTINUE", guidance), ("ADVANCE", "Now complete.")]
    course.tutor()
    assert [j["decision"] for j in course.llm.judge] == ["CONTINUE", "ADVANCE"] and len(course.llm.tutor) == 2
    assert course.llm.tutor[0]["payload"]["judge_repair_guidance_if_any"] is None
    assert course.llm.tutor[1]["payload"]["judge_repair_guidance_if_any"] == guidance              # the repair reaches the next Tutor request
    progress = course.active()
    assert course.status() == "APPROVED_AWAITING_NEXT" and move["id"] in progress.move_evidence    # approved only after the repair
    rows = db.scalars(select(ConversationJudgeDecision).where(ConversationJudgeDecision.session_id == course.sid).order_by(ConversationJudgeDecision.created_at)).all()
    assert [r.action for r in rows] == ["CONTINUE", "ADVANCE"] and all(r.application_status == "APPLIED" for r in rows)


def test_B_a_move_cannot_be_approved_or_left_without_the_judge(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1")
    move = C4["subsections"]["C4.1"]["moves_by_pedagogy"]["P1"][0]
    course.llm.always = ("CONTINUE", "Still missing required content.")
    course.tutor()
    progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == course.sid, SubsectionProgress.subsection_id == "C4.1"))
    assert state(progress)["status"] != "APPROVED_AWAITING_NEXT" and move["id"] not in (progress.move_evidence or {})
    assert progress.status == "DELIVERY_EXCEPTION"                                # Prompt 8: exhaustion is a staff-review state, not silent TEACHING
    with pytest.raises(ValueError):
        runtime.continue_controlled_c11_move(db, course.sid, 1)                  # Next is refused: nothing is approved
    with pytest.raises(Exception):
        runtime.advance_v051_subsection(db, course.sid, "C4.1")                  # the subsection cannot be advanced without move evidence
    db.rollback()
    progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == course.sid, SubsectionProgress.subsection_id == "C4.1"))
    assert state(progress)["move_index"] == 0 and progress.subsection_id == "C4.1"


def test_B_an_incorrect_learner_answer_does_not_block_a_guided_move_because_the_judge_reviews_delivery(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P2")
    move = C4["subsections"]["C4.1"]["moves_by_pedagogy"]["P2"][1]
    course.tutor(); course.tutor(learner_text="Both sides agree the lists."); course.next()      # M01 (guided: needs its reply before Next)
    course.tutor()
    assert course.llm.tutor[-1]["payload"]["active_move"]["id"] == move["id"] and course.status() == "AWAITING_LEARNER"
    course.tutor(learner_text="I think P should be 1 and I do not understand why.")        # wrong, and unsure
    judge_input = course.llm.judge[-1]["payload"]["learner_visible_current_move"]
    assert any(t["role"] == "LEARNER" and "P should be 1" in t["content"] for t in judge_input)   # the Judge sees the learner's actual words
    assert course.status() == "APPROVED_AWAITING_NEXT"                          # policy: no correct-answer gate; the full explanation follows the reply


# ======================================================================================================== C. repeated CONTINUE: bounds and policy
def test_C_repeated_continue_is_bounded_and_ends_in_a_c4_staff_review_exception(env):
    """Prompt 8 policy (authorised): after the unchanged six-Judge-call limit a C4 move is NOT silently published or approved; one delivery-review
    exception is recorded through the existing infrastructure (see tests/test_c4_delivery_review.py for the full regression set)."""
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1")
    move = C4["subsections"]["C4.1"]["moves_by_pedagogy"]["P1"][0]
    course.llm.always = ("CONTINUE", "Required content still missing.")
    course.tutor()
    assert len(course.llm.judge) == _MAX_AUTONOMOUS_REVIEWS and len(course.llm.tutor) == _MAX_AUTONOMOUS_REVIEWS   # bounded; no seventh unreviewed Tutor turn
    progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == course.sid, SubsectionProgress.subsection_id == "C4.1"))
    assert move["id"] not in (progress.move_evidence or {}) and progress.status == "DELIVERY_EXCEPTION"                # never approved
    assert progress.delivery_exception["reason"] == "C4_DELIVERY_REVIEW_REQUIRED"
    exceptions = [e for e in db.scalars(select(ProtocolEvent).where(ProtocolEvent.session_id == course.sid)).all() if e.event_type == "V051_SUBSECTION_DELIVERY_EXCEPTION"]
    assert len(exceptions) == 1


def test_C_the_c1_repair_limit_pause_keeps_its_own_reason(env):
    """C1 is unchanged: it records JUDGE_REPAIR_LIMIT_EXHAUSTED (C4 records C4_DELIVERY_REVIEW_REQUIRED)."""
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1", section="C1")
    course.llm.always = ("CONTINUE", "Required content still missing.")
    course.tutor()
    progress = course.active()
    exceptions = [e for e in db.scalars(select(ProtocolEvent).where(ProtocolEvent.session_id == course.sid)).all() if e.event_type == "V051_SUBSECTION_DELIVERY_EXCEPTION"]
    assert exceptions and exceptions[0].payload["detail"]["reason"] == "JUDGE_REPAIR_LIMIT_EXHAUSTED"
    assert len(course.llm.judge) == _MAX_AUTONOMOUS_REVIEWS


def test_C_a_judge_hold_records_a_delivery_exception_on_c4(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1")
    course.llm.always = ("HOLD", "Scientific uncertainty: needs staff review.")
    course.tutor()
    progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == course.sid, SubsectionProgress.subsection_id == "C4.1"))
    assert progress.status == "DELIVERY_EXCEPTION" and progress.delivery_exception["reason"] == "Scientific uncertainty: needs staff review."
    assert not (progress.move_evidence or {})
    with pytest.raises(ValueError):
        runtime.continue_controlled_c11_move(db, course.sid, 1)


# ======================================================================================================== D. P2 answer protection at the question stage
def test_D_question_stage_withholds_every_declared_answer_and_restores_it_after_the_reply():
    for (sid, number), paths in isolation4.WITHHELD.items():
        move = C4["subsections"][sid]["moves_by_pedagogy"]["P2"][number - 1]
        full = prompts._selected_facts(move)
        isolated = isolation4.question_stage_facts(move, full)
        assert isolated != full, move["id"]
        for dotted in paths:
            node = isolated
            for part in dotted.split(".")[:-1]:
                node = node.get(part, {}) if isinstance(node, dict) else {}
            leaf = dotted.split(".")[-1]
            if leaf != "*":
                assert not (isinstance(node, dict) and leaf in node), (move["id"], dotted)
        assert prompts._selected_facts(move) == full                                  # stored/scoped data is never altered


def _fact_at(facts, dotted):
    node = facts
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


@pytest.mark.parametrize("sid,number,absent,kept", [
    ("C4.1", 2, ["hypothetical_group_A_parity_contrast", "groups.A.initial_result", "groups.A.initial_group_bits"], ["groups.A.members", "data_sequence"]),
    ("C4.1", 3, ["groups.B.initial_group_bits", "groups.B.initial_result", "initial_complete_sequence"], ["groups.B.members", "groups.A.initial_group_bits"]),
    ("C4.1", 4, ["groups.A.initial_result", "groups.B.initial_result"], ["groups.B.members", "initial_complete_sequence", "receiver_evidence"]),
    ("C4.2", 2, ["error_cases.case_B_D2.group_results", "error_cases.case_B_D2.group_flip_counts", "error_cases.case_A_D1", "error_cases.case_C_P"], ["error_cases.case_B_D2.flipped_positions", "error_cases.case_B_D2.received_sequence", "groups"]),
    ("C4.2", 3, ["error_cases.case_E_D2_D3.group_results", "error_cases.case_F_D1_D2_D4.group_flip_counts"], ["error_cases.case_F_D1_D2_D4.received_sequence", "error_cases.case_D_D1_D2.flipped_positions"]),
    ("C4.2", 4, ["general_rule", "error_cases.case_F_D1_D2_D4.group_flip_counts"], ["error_cases.case_F_D1_D2_D4.group_results", "error_cases.case_E_D2_D3.flipped_positions"]),
    ("C4.2", 5, ["error_cases.case_F_D1_D2_D4", "error_cases.case_G_D1_D2_D3"], ["error_cases.case_D_D1_D2", "error_cases.case_E_D2_D3", "general_rule"]),
    ("C4.3", 2, ["additional_check_alternatives.candidate_A.target_group_results", "additional_check_alternatives.candidate_A.new_group_target_flip_count"],
     ["additional_check_alternatives.candidate_A.added_group_members", "additional_check_alternatives.candidate_A.target_received_sequence", "specified_target"]),
    ("C4.3", 3, ["additional_check_alternatives.candidate_B.target_group_results", "additional_check_alternatives.candidate_B.new_group_target_flip_count"],
     ["additional_check_alternatives.candidate_B.added_group_members", "additional_check_alternatives.candidate_A.target_group_results"]),
    ("C4.3", 4, ["reverse_target"], ["additional_check_alternatives.candidate_A.target_group_results", "specified_target", "note"]),
    ("C4.3", 5, ["transfer_arrangement.cases.X1_only", "transfer_arrangement.cases.X1_and_T.group_results", "transfer_arrangement.cases.X1_and_T.group_flip_counts"],
     ["transfer_arrangement.cases.X1_and_T.flipped_positions", "transfer_arrangement.cases.X1_and_T.received_sequence", "transfer_arrangement.groups"]),
])
def test_D_the_question_stage_tutor_prompt_carries_none_of_the_answer_but_keeps_the_premise(sid, number, absent, kept):
    from solo_harness.runtime.controlled_executor import instance
    move = C4["subsections"][sid]["moves_by_pedagogy"]["P2"][number - 1]
    first = prompts.tutor_prompt(SimpleNamespace(), {}, [], None, instance(sid, "P2"), move, number - 1)
    tutor_msg = {"id": "t", "role": "TUTOR", "content": "q", "instructional_trace": {"pilot_move_id": move["id"]}}
    reply = {"id": "l", "role": "LEARNER", "content": "my answer", "instructional_trace": None}
    later = prompts.tutor_prompt(SimpleNamespace(), {}, [tutor_msg, reply], None, instance(sid, "P2"), move, number - 1)
    q, r = _payload(first, TUTOR_MARK), _payload(later, TUTOR_MARK)
    assert q["first_guided_question_turn"] is True and r["first_guided_question_turn"] is False
    for path in absent:
        assert _fact_at(r["verified_facts_for_active_move_only"], path) is not None, f"test premise: {path} exists in the full facts"
        assert _fact_at(q["verified_facts_for_active_move_only"], path) is None, f"{move['id']}: answer-bearing {path} reached the question-stage Tutor"
    for path in kept:
        assert _fact_at(q["verified_facts_for_active_move_only"], path) is not None, f"{move['id']}: premise {path} was wrongly withheld"
    assert q["active_move"]["delivery_requirement"] == isolation4.NEUTRAL_REQUIREMENT
    assert q["active_move"]["instructional_action"] == isolation4.PREMISE[(sid, number)] + isolation4.SUFFIX      # the premise to state, never the answer
    assert r["active_move"]["delivery_requirement"] == move["completion_evidence"] and r["active_move"]["instructional_action"] == move["source_instructional_action"]
    assert r["verified_facts_for_active_move_only"] == _roundtrip(prompts._selected_facts(move))      # restored in full once the learner has replied


def test_D_isolation_never_touches_the_judge_c1_c2_or_c3_or_p1_p3(env):
    db, runtime, version, _ = env
    from solo_harness.runtime.controlled_executor import instance
    p2_move = C4["subsections"]["C4.2"]["moves_by_pedagogy"]["P2"][1]
    judge = prompts.judge_prompt(SimpleNamespace(), {}, [], instance("C4.2", "P2"), p2_move, 1, False, {})
    assert p2_move["completion_evidence"] in judge and "case_B_D2" in judge and '"FAIL"' in judge          # the Judge keeps its ground truth
    for ped in ("P1", "P3"):
        move = C4["subsections"]["C4.2"]["moves_by_pedagogy"][ped][1]
        assert not isolation4.applies(move)
    for section, sid in (("C2", "C2.2"), ("C3", "C3.1")):
        move = contract(section)["subsections"][sid]["moves_by_pedagogy"]["P2"][0]
        assert not isolation4.applies(move)


def test_D_a_premature_ready_flag_cannot_approve_a_guided_move(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P2")
    course.llm.premature_ready = True
    course.tutor()                                                                # C4.1-M01 (guided): the Tutor claims readiness on the question turn
    assert course.status() == "AWAITING_LEARNER" and course.llm.judge == []        # a Tutor that claims readiness on the question turn is ignored
    assert course.active().move_evidence in (None, {})


# ======================================================================================================== E. recovery and F. transitions
def test_E_state_survives_a_process_restart_and_a_double_next_cannot_skip_a_move(env):
    db, runtime, version, compiled = env
    course = Course(db, runtime, version.id, "P2")
    course.tutor()                                                                # C4.1-M01 question stage
    snapshot = (course.active().id, state(course.active())["move_index"], state(course.active())["status"], db.get(Attempt, course.session.current_attempt_id).pedagogy_id)
    engine = db.get_bind()
    fresh_db = SQLSession(engine)
    fresh_runtime = SessionRuntime(SimpleNamespace(load=lambda *_: compiled))      # new objects: nothing carried in memory
    fresh = Course.__new__(Course)
    fresh.db, fresh.runtime, fresh.llm, fresh.sid, fresh.pedagogy, fresh.session = fresh_db, fresh_runtime, course.llm, course.sid, "P2", course.session
    fresh.ai = AIExecutionRuntime(fresh_runtime, course.llm, _settings())
    assert (fresh.active().id, state(fresh.active())["move_index"], state(fresh.active())["status"], fresh_db.get(Attempt, course.session.current_attempt_id).pedagogy_id) == snapshot
    fresh.tutor(learner_text="Both sides must agree which positions each check covers.")        # the reply continues the SAME move
    assert fresh.status() == "APPROVED_AWAITING_NEXT" and state(fresh.active())["move_index"] == 0
    version_number = state(fresh.active())["approval_version"]
    first = fresh_runtime.continue_controlled_c11_move(fresh_db, fresh.sid, version_number)
    assert first["id"] == "C4.1-P2-M02"
    with pytest.raises(ValueError):
        fresh_runtime.continue_controlled_c11_move(fresh_db, fresh.sid, version_number)          # a repeated/refreshed Next is refused
    fresh_db.expire_all()
    assert state(fresh.active())["move_index"] == 1                                # advanced exactly once
    assert fresh_db.scalar(select(func.count()).select_from(ProtocolEvent).where(ProtocolEvent.session_id == fresh.sid, ProtocolEvent.event_type == "CONTROLLED_C11_MOVE_CONTINUED")) == 1
    fresh_db.close()


def test_F_subsection_transitions_carry_no_stale_facts_and_reset_nothing(env):
    db, runtime, version, _ = env
    course = Course(db, runtime, version.id, "P1")
    attempt_id = course.session.current_attempt_id
    course.tutor()                                                                # first Tutor call starts the clock
    started = db.get(Session, course.sid).started_at
    assert started is not None
    course.next()
    stale = {"C4.2": {"hypothetical_group_A_parity_contrast", "receiver_evidence", "data_sequence"},
             "C4.3": {"error_cases", "general_rule", "hypothetical_group_A_parity_contrast", "receiver_evidence"}}
    previous = "C4.1"
    for sid in SUBSECTIONS:
        moves = C4["subsections"][sid]["moves_by_pedagogy"]["P1"]
        start = 1 if sid == "C4.1" else 0
        for i in range(start, len(moves)):
            course.tutor()
            turn = course.llm.tutor[-1]
            assert turn["move_id"] == moves[i]["id"]
            if i == 0:                                                            # the first move after a subsection boundary
                assert turn["payload"]["first_move_of_subsection"] is True and turn["payload"]["current_move_dialogue"] == []
                assert not (set(turn["payload"]["verified_facts_for_active_move_only"]) & stale[sid]), "stale facts from the previous subsection"
                done = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == course.sid, SubsectionProgress.subsection_id == previous))
                assert done.status == "COMPLETED"
            course.next()
        previous = sid
    session = db.get(Session, course.sid)
    assert session.current_attempt_id == attempt_id and session.started_at == started and session.formal_state_id == "R" and session.phase == "PAAS_PENDING"
    assert db.scalar(select(func.count()).select_from(Attempt).where(Attempt.session_id == course.sid)) == 1       # no attempt was created or reset by the transitions


# ======================================================================================================== HTTP: the actual /session page
@pytest.fixture
def http(env, tmp_path):
    base, runtime, version, compiled = env
    engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'c4.sqlite'}")
    Base.metadata.create_all(engine)
    db = SQLSession(engine)
    ver = activate(db, compiled, make_active=True, allow_unified_candidate=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    settings = SimpleNamespace(
        app_environment="development", enable_v051_internal_testing=False, enable_v051_unified_study=True,
        web_session_secret=SecretStr("long-test-cookie-signing-secret-1234567890"), v051_internal_candidate_version="v0.5.5",
        app_build_id="c4-runtime", research_data_dir=tmp_path, required_capture_streams="screen", active_capture_max_age_seconds=30,
        database_url="sqlite:///:memory:")
    backend = ParticipantApplication.__new__(ParticipantApplication)
    backend.settings, backend.factory, backend.execution = settings, factory, SimpleNamespace(runtime=runtime)
    app = FastAPI()
    app.add_middleware(SessionMiddleware, secret_key=settings.web_session_secret.get_secret_value())
    app.include_router(participant_router(backend))
    client = TestClient(app)

    def launch(pedagogy):
        screen = client.get("/internal/master")
        csrf = re.search(r'name="csrf" value="([^"]+)"', screen.text).group(1)
        r = client.post("/internal/master/launch", data=dict(section="C4", pedagogy=pedagogy, mode="teaching", assessment_set="random", csrf=csrf), follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/session"
        return db.scalars(select(Session).order_by(Session.created_at.desc())).first()
    yield db, runtime, client, launch


def _page_visuals(html):
    figures = re.findall(r'<figure class="controlled-c11-visual[^"]*"[^>]*data-visual-mode="(\w+)" data-visual-stage="(\w+)"', html)
    return figures


def _body(html):
    return re.sub(r"<style.*?</style>", "", html, flags=re.S)


def test_D_the_actual_page_never_shows_a_guided_answer_before_the_reply_and_shows_it_after(http):
    db, runtime, client, launch = http
    session = launch("P2")
    course = Course.__new__(Course)
    course.db, course.runtime, course.llm, course.sid, course.pedagogy, course.session = db, runtime, ProgrammableLLM(), session.id, "P2", session
    course.ai = AIExecutionRuntime(runtime, course.llm, _settings())
    answer_markup = re.compile(r"chip-(pass|fail)|verdict-(detected|undetected)|c4v-odd|\bDETECTED\b|\bUNDETECTED\b")
    checked = 0
    for sid in SUBSECTIONS:
        for move in C4["subsections"][sid]["moves_by_pedagogy"]["P2"]:
            course.tutor()
            page = client.get("/session")
            assert page.status_code == 200 and f'data-study-section="{sid.split(".")[0]}"' in page.text
            shown = [f for f in _page_visuals(page.text) if f[0] == (move["visual"] or {}).get("mode")]
            if move["visual"]:
                assert shown and all(stage == "prompt" for _, stage in shown), move["id"]
                body = _body(page.text)
                assert not answer_markup.search(body.split("controlled-c11-visual", 1)[1].split("</figure>", 1)[0]), f"{move['id']}: question-stage page shows result markup"
                checked += 1
            course.tutor(learner_text="My reasoning.")
            after = client.get("/session")
            assert after.status_code == 200
            if move["visual"]:
                assert [s for m, s in _page_visuals(after.text) if m == move["visual"]["mode"]] == ["complete"], move["id"]    # upgraded in place, not duplicated
            course.next()
    assert checked >= 9


def test_E_a_page_refresh_mid_move_shows_the_same_state(http):
    db, runtime, client, launch = http
    session = launch("P1")
    course = Course.__new__(Course)
    course.db, course.runtime, course.llm, course.sid, course.pedagogy, course.session = db, runtime, ProgrammableLLM(), session.id, "P1", session
    course.ai = AIExecutionRuntime(runtime, course.llm, _settings())
    course.tutor()                                                                # C4.1-M01, approved and awaiting Next
    strip = lambda h: re.sub(r'name="idempotency_key" value="[0-9a-f-]+"|\d\d:\d\d:\d\d|data-elapsed[^>]*', "", h)
    first, second = client.get("/session").text, client.get("/session").text
    assert strip(first) == strip(second)                                            # a refresh is idempotent
    assert "scripted Tutor turn 1 for C4.1-P1-M01" in first
    course.next()
    assert "scripted Tutor turn 1 for C4.1-P1-M01" in client.get("/session").text      # the transcript is retained across the move boundary
    course.tutor()
    assert "scripted Tutor turn 1 for C4.1-P1-M02" in client.get("/session").text


# ======================================================================================================== coverage artifact
def test_zz_every_one_of_the_45_combinations_was_exercised_end_to_end():
    if not COVERAGE:
        pytest.skip("scenario A did not run in this invocation")
    assert len(COVERAGE) == 45, sorted(COVERAGE)
    assert {row["pedagogy"] for row in COVERAGE.values()} == set(PEDS)
    for row in COVERAGE.values():
        assert {"scoped_facts_and_card_match_contract", "judge_context_full_and_unleaked", "evidence_recorded_for_required_refs"} <= set(row["checks"])
        if row["pedagogy"] == "P2":
            assert row["checks"].get("question_stage_isolation_then_full_facts")
    out = os.environ.get("C4_COVERAGE_OUT")
    if out:
        Path(out).write_text(json.dumps({"combinations": 45, "rows": sorted(COVERAGE.values(), key=lambda r: r["id"])}, indent=1))


# ======================================================================================================== premise instructions (real-model finding)
_VOCAB = {"pass", "passes", "fail", "fails", "detected", "undetected", "caught", "missed", "odd", "even", "both", "neither"}


def _tokens(text):
    return set(re.findall(r"[a-z]+|[01]{3,7}", text.lower()))


@pytest.mark.parametrize("sid,number", sorted(isolation4.PREMISE), ids=lambda v: str(v))
def test_D_the_premise_instruction_states_the_setup_and_never_the_answer(sid, number):
    """Real-model validation showed the Tutor must be TOLD to state the premise.  The premise text is held to the same standard as the authored setup:
    it may not contain any term that appears only in the post-response explanation, and every bit string in it must still be in the question-stage facts."""
    move = C4["subsections"][sid]["moves_by_pedagogy"]["P2"][number - 1]
    text = move["exact_delivery"]
    pre, rest = text.split("ASK ONCE:", 1)
    question = re.split(r"HINT IF NEEDED:|EXPLAIN AFTER RESPONSE:", rest)[0]
    post = rest.split("EXPLAIN AFTER RESPONSE:")[1]
    answer_terms = (_tokens(post) & (_VOCAB | set(re.findall(r"[01]{3,7}", post)))) - _tokens(pre) - _tokens(question)
    premise = isolation4.PREMISE[(sid, number)]
    leaked = _tokens(premise) & answer_terms
    assert not leaked, f"{move['id']}: the premise instruction contains answer-bearing terms {sorted(leaked)}"
    kept = json.dumps(isolation4.question_stage_facts(move, prompts._selected_facts(move)))
    for frame in re.findall(r"\b[01]{6,7}\b", premise):
        assert frame in kept or frame in question, f"{move['id']}: premise frame {frame} is not in the facts that remain on the question turn"
    assert "Key Takeaway" in isolation4.SUFFIX and "do not state or hint" in isolation4.SUFFIX.lower()
    assert len(isolation4.PREMISE) == 15 and set(isolation4.PREMISE) == {(s, n) for s in C4["subsections"] for n in range(1, 6)}
