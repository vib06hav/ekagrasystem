"""C2 Phase 3: Tutor/Judge integration, checked deterministically with NO model and NO provider.

These tests verify what the code sends to a model and how the runtime reacts to a scripted one.  They say nothing about how well a real
model teaches or judges; that is unverified and is reported as such.
"""
import json

import pytest
from sqlalchemy import select

import test_unified_c1_c4_sqlite_runtime as harness
from solo_harness.runtime.controlled_executor import contract, contract_hash, instance, state
from solo_harness.runtime.controlled_unified_prompts import _card, _selected_facts, guided_question, judge_prompt, tutor_prompt
from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, V051TutorOutput
from types import SimpleNamespace

V2, V3 = "EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3"
C2 = contract("C2", V3)
RAW_BY_VERSION = {v: {m["id"]: m for cell in contract("C2", v)["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t} for v in (V2, V3)}
RAW = RAW_BY_VERSION[V3]
MOVES = {mid: {**{k: x for k, x in m.items() if k != "exact_delivery"}, "contract_id": V3} for mid, m in RAW.items()}
MOVES_V2 = {mid: {**{k: x for k, x in m.items() if k != "exact_delivery"}, "contract_id": V2} for mid, m in RAW_BY_VERSION[V2].items()}
P2 = [i for i in MOVES if "-P2-" in i]


def _tutor(move_id, dialogue=(), *, mode="MOVE", doubt=None, version=V3):
    sub = move_id.split("-")[0]
    move = (MOVES if version == V3 else MOVES_V2)[move_id]
    return tutor_prompt(None, {}, list(dialogue), None, instance(sub, move_id.split("-")[1], version), move, int(move_id[-2:]) - 1, response_mode=mode, pending_doubt=doubt)


def _context(prompt):
    return json.loads(prompt.split("[ACTIVE_MOVE_CONTEXT]")[1].split("[OUTPUT_SCHEMA]")[0])


def _dialogue(move_id, *roles):
    rows = []
    for i, role in enumerate(roles, 1):
        row = {"id": f"m{i}", "role": role, "content": "text", "instructional_trace": None}
        if role == "TUTOR" and i == 1:
            row["instructional_trace"] = {"pilot_move_id": move_id, "pilot_response_mode": "MOVE"}
        rows.append(row)
    return rows


@pytest.mark.parametrize("version", [V2, V3])
@pytest.mark.parametrize("move_id", list(MOVES))
def test_prompt_facts_are_the_pinned_move_scoped_facts_and_never_the_authored_script(move_id, version):
    from solo_harness.runtime import c2_answer_isolation as isolation
    prompt = _tutor(move_id, version=version)
    ctx = _context(prompt)
    move = (MOVES if version == V3 else MOVES_V2)[move_id]
    full = _selected_facts(move)
    # the only permitted difference: V3 question-stage isolation of a P2 move (the authoritative checks are in test_c2_answer_isolation.py)
    expected = isolation.question_stage_facts(move, full) if (version == V3 and isolation.isolation_applies(move)) else full
    assert ctx["verified_facts_for_active_move_only"] == expected
    assert ctx["source_contract_sha256"] == contract_hash(SimpleNamespace(subsection_id=move_id.split("-")[0], instructional_state={"controlled_executor": {"contract_id": version}}))
    assert ctx["runtime_rules"]["no_mastery_gate"] is True and ctx["runtime_rules"]["no_later_move_content"] is True
    script = RAW_BY_VERSION[version][move_id]["exact_delivery"]
    assert script not in prompt and "exact_delivery" not in prompt
    judge = judge_prompt(None, {}, [], instance(move_id.split("-")[0], move_id.split("-")[1], version), move, int(move_id[-2:]) - 1, int(move_id[-2:]) == 5, {})
    assert script not in judge and "verified_facts_FOR_REVIEW_NOT_PROOF" in judge and "no mastery or assessment gate" in judge


@pytest.mark.parametrize("move_id", P2)
def test_p2_question_is_the_authored_question_and_the_first_turn_is_flagged_as_a_question_turn(move_id):
    question = guided_question(MOVES[move_id])
    assert question.count("?") >= 1 and question[-1] in "?."                              # V3 delivers the WHOLE authored question (four have two parts)
    assert guided_question(MOVES_V2[move_id]).count("?") == 1                              # V2 delivered only up to the first question mark
    ctx = _context(_tutor(move_id))
    assert ctx["first_guided_question_turn"] is True and ctx["active_move"]["guided_question"] == question
    after = _context(_tutor(move_id, _dialogue(move_id, "TUTOR", "LEARNER")))
    assert after["first_guided_question_turn"] is False                                   # once the learner has replied, the Tutor explains


@pytest.mark.parametrize("move_id", [i for i in MOVES if "-P1-" in i or "-P3-" in i])
def test_p1_and_p3_have_no_question_turn(move_id):
    ctx = _context(_tutor(move_id))
    assert ctx["first_guided_question_turn"] is False and ctx["active_move"]["guided_question"] is None


def test_the_tutor_rules_forbid_revealing_the_answer_and_gating_on_correctness():
    rules = _tutor("C2.3-P2-M03").split("[ACTIVE_MOVE_CONTEXT]")[0]
    assert "without\nrevealing its answer" in rules and "set ready_for_judge=false" in rules
    assert "even when wrong or\nunsure" in rules and "no correctness or mastery gate" in rules
    assert "Do not invent examples or\nscientific guarantees" in rules


def test_v2_question_stage_context_for_c2_3_contained_the_answer_and_v3_does_not():
    """Historical finding verified on the real builder: under V2 the only guard was a sentence in the system prompt.  V3 withholds the answer."""
    for mid in ("C2.3-P2-M02", "C2.3-P2-M03"):
        assert "R1C2" in json.dumps(_context(_tutor(mid, version=V2))["verified_facts_for_active_move_only"]), mid      # V2: the changed / located cell
        assert "R2C3" not in json.dumps(_context(_tutor(mid, version=V3))["verified_facts_for_active_move_only"]), mid  # V3: withheld
    m04_v2 = _context(_tutor("C2.3-P2-M04", version=V2))
    assert {"correction", "corrected_grid"} <= set(m04_v2["verified_facts_for_active_move_only"])
    assert "R1C2" in m04_v2["active_move"]["delivery_requirement"]
    m04_v3 = _context(_tutor("C2.3-P2-M04", version=V3))
    assert not {"correction", "corrected_grid"} & set(m04_v3["verified_facts_for_active_move_only"])


def test_judge_schema_is_unchanged_and_cannot_express_mastery():
    assert set(ConversationJudgeOutput.model_fields) == {"decision", "guidance"}
    assert set(ConversationJudgeOutput.model_json_schema()["properties"]["decision"]["enum"]) == {"CONTINUE", "ADVANCE", "HOLD"}
    assert set(V051TutorOutput.model_fields) >= {"learner_message", "ready_for_judge"}


# ------------------------------------------------------------------- runtime reaction to scripted replies (no mastery gate)
@pytest.mark.parametrize("reply", ["I do not know", "Row 9 and column 9 fail", "The changed cell is at row 1, column 2", "?"])
def test_a_full_p2_study_advances_through_every_guided_move_whatever_the_learner_answers(monkeypatch, reply):
    """Verified with the scripted LLM through the real engine (all four sections): correctness never gates progression.  The harness
    asserts, for every guided move of every section, that the move reaches APPROVED_AWAITING_NEXT after the learner's reply."""
    original = harness.AIExecutionRuntime.reserve_tutor
    substituted = []

    def patched(self, db, session_id, *args, learner_text=None, **kwargs):
        if learner_text == "I do not know":
            learner_text = reply
            substituted.append(reply)
        return original(self, db, session_id, *args, learner_text=learner_text, **kwargs)

    monkeypatch.setattr(harness.AIExecutionRuntime, "reserve_tutor", patched)
    db = harness._db()
    try:
        harness._run_complete_study(db, "P2")
    finally:
        harness._close_db(db)
    assert len(substituted) >= 20                                                        # every guided move of C1-C4 used the chosen reply
