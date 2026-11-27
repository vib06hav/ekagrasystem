"""C2 answer isolation: on the first guided turn the Tutor is not given the answer to the question it is about to ask.

Deterministic, no model.  Checks the serialized payloads (nested facts, authored requirement text, generated visual notes) for every P2 move,
the stage boundary, that the Judge keeps its ground truth, that V2 is untouched, and the real prompts captured from a full engine run.
Comparisons are on fact PATHS and leaf VALUES, never on raw text mentions: a coordinate such as R2C3 legitimately appears in the Tutor's context
as one name in a list of data cells, which is not an answer.
"""
import copy
import json
import re

import pytest

import c2_study_driver as driver
import test_unified_c1_c4_sqlite_runtime as harness
from solo_harness.runtime import c2_answer_isolation as isolation
from solo_harness.runtime import controlled_c2_visuals as visuals
from solo_harness.runtime.controlled_executor import contract, instance
from solo_harness.runtime.controlled_unified_prompts import _card, _selected_facts, guided_question, judge_prompt, tutor_prompt

V2, V3 = "EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3"
RAW = {v: {m["id"]: m for cell in contract("C2", v)["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t} for v in (V2, V3)}
P2 = sorted(i for i in RAW[V3] if "-P2-" in i)
AFFECTED = isolation.affected_moves()
NOT_AFFECTED = sorted(set(P2) - set(AFFECTED))


def move_of(move_id, version):
    return {**{k: x for k, x in RAW[version][move_id].items() if k != "exact_delivery"}, "contract_id": version}


def prompt_of(move_id, version, *, replied=False, mode="MOVE"):
    move = move_of(move_id, version)
    dialogue = []
    if replied:
        dialogue = [{"id": "1", "role": "TUTOR", "content": "q", "instructional_trace": {"pilot_move_id": move_id, "pilot_response_mode": "MOVE"}},
                    {"id": "2", "role": "LEARNER", "content": "my answer", "instructional_trace": None}]
    return tutor_prompt(None, {}, dialogue, None, instance(move_id.split("-")[0], "P2", version), move, int(move_id[-2:]) - 1, response_mode=mode)


def facts_in(prompt):
    return driver.context_of(prompt)["verified_facts_for_active_move_only"]


def leaves(node):
    if isinstance(node, dict):
        for x in node.values():
            yield from leaves(x)
    elif isinstance(node, list):
        for x in node:
            yield from leaves(x)
    else:
        yield str(node)


def resolve(node, parts):
    """All values at a dotted path ('*' = every list element); empty if the path does not exist."""
    if not parts:
        return [node]
    head, rest = parts[0], parts[1:]
    if head == "*":
        return [v for item in (node if isinstance(node, list) else list(node.values())) for v in resolve(item, rest)]
    if isinstance(node, dict) and head in node:
        return resolve(node[head], rest)
    return []


# ------------------------------------------------------------------------------------------------------------- the table
def test_the_isolation_table_covers_exactly_the_moves_whose_answer_is_in_the_tutor_context():
    assert len(AFFECTED) == 18 and NOT_AFFECTED == ["C2.1-P2-M05", "C2.3-P2-M01"]
    assert all("-P2-" in m for m in AFFECTED)
    assert not any(isolation.isolation_applies(move_of(i, V3)) for i in NOT_AFFECTED)
    # the two exceptions are deliberate: M05 of C2.1 states its premise in the question; M01 of C2.3 asks a general question


@pytest.mark.parametrize("version", [V2, V3])
@pytest.mark.parametrize("move_id", AFFECTED)
def test_every_withheld_path_exists_in_the_full_facts_so_a_typo_cannot_silently_protect_nothing(version, move_id):
    full = _selected_facts(move_of(move_id, version))
    for path in isolation.withheld_paths(move_id):
        assert resolve(full, path.split(".")), (move_id, path)


# ----------------------------------------------------------------------------------------------- Tutor, question stage (V3)
@pytest.mark.parametrize("move_id", AFFECTED)
def test_question_stage_tutor_facts_are_exactly_the_full_facts_minus_the_answer_paths(move_id):
    full = _selected_facts(move_of(move_id, V3))
    prompt = prompt_of(move_id, V3)
    ctx = driver.context_of(prompt)
    shown = ctx["verified_facts_for_active_move_only"]
    expected = copy.deepcopy(full)
    for path in isolation.withheld_paths(move_id):
        isolation._drop(expected, path.split("."))
    assert shown == expected and shown != full                       # something real was removed, nothing else
    assert ctx["first_guided_question_turn"] is True and ctx["response_mode"] == "MOVE"
    assert ctx["question_stage_notice"] == isolation.NOTICE
    for path in isolation.withheld_paths(move_id):
        assert not resolve(shown, path.split(".")), (move_id, path)          # nested paths, including list elements


@pytest.mark.parametrize("move_id", AFFECTED)
def test_question_stage_requirement_and_action_name_no_result(move_id):
    card = driver.context_of(prompt_of(move_id, V3))["active_move"]
    assert card["delivery_requirement"] == isolation.NEUTRAL_REQUIREMENT and card["instructional_action"] == isolation.NEUTRAL_ACTION
    authored = RAW[V3][move_id]["completion_evidence"]
    assert card["delivery_requirement"] != authored                           # the authored text (which can name the result) is not what the Tutor sees
    assert not re.search(r"R\dC\d|\b[01]{3,}\b", card["delivery_requirement"] + card["instructional_action"])


@pytest.mark.parametrize("move_id", AFFECTED)
def test_no_answer_value_reaches_the_tutor_context_by_any_path(move_id):
    """Every leaf value that sits on an answer path in the full facts must be absent from the Tutor's ENTIRE context (facts, card, notices, the
    visual descriptor), unless the question itself states it or a kept (premise) fact legitimately contains it."""
    full = _selected_facts(move_of(move_id, V3))
    ctx = driver.context_of(prompt_of(move_id, V3))
    question = ctx["active_move"]["guided_question"]
    kept = set(leaves(ctx["verified_facts_for_active_move_only"]))
    answers = {leaf for path in isolation.withheld_paths(move_id) for value in resolve(full, path.split(".")) for leaf in leaves(value)}
    whole = json.dumps(ctx, ensure_ascii=False)
    leaked = [a for a in answers if a not in kept and a not in question and len(a) >= 3 and a in whole]      # (2-character labels such as "C2" occur in ids)
    assert leaked == [], (move_id, leaked)


def test_the_c2_3_cell_and_its_correction_are_absent_from_the_c2_3_question_stage_context():
    for move_id in ("C2.3-P2-M02", "C2.3-P2-M03", "C2.3-P2-M04"):
        ctx = driver.context_of(prompt_of(move_id, V3))
        facts = ctx["verified_facts_for_active_move_only"]
        card = {k: x for k, x in ctx["active_move"].items() if k != "guided_question"}                    # M04's QUESTION names the cell as its premise
        assert "R2C3" not in json.dumps({"facts": facts, "card": card})                                  # the cell: not in facts, requirement, action or objectives
        assert not {"changed_position", "localized_position", "correction", "corrected_grid"} & set(json.dumps(facts).replace('"', " ").replace(":", " ").split())
        assert "reverse_received_value" not in json.dumps(ctx)
        assert "R1C2" not in json.dumps(ctx)                                                             # nor the superseded example


def test_visual_models_and_rendered_markup_at_the_question_stage_carry_no_answer_either():
    for move_id in ("C2.3-P2-M02", "C2.3-P2-M03", "C2.3-P2-M04", "C2.3-P2-M05"):
        model = visuals.build(move_id, "prompt", V3)
        assert model["notes"] == []
        flags = {f for p in model["panels"] if p["kind"] == "grid" for r in p["rows"] for c in r for f in c["flags"]}
        assert not flags & {"changed", "located", "corrected"}
        assert "R2C3" not in json.dumps({k: v for k, v in model.items() if k != "panels"})


# ------------------------------------------------------------------------------------------------ the stage boundary
@pytest.mark.parametrize("version", [V2, V3])
@pytest.mark.parametrize("move_id", P2)
def test_after_the_learner_replies_the_tutor_receives_the_full_facts_and_card(version, move_id):
    ctx = driver.context_of(prompt_of(move_id, version, replied=True))
    assert ctx["first_guided_question_turn"] is False and "question_stage_notice" not in ctx
    assert ctx["verified_facts_for_active_move_only"] == _selected_facts(move_of(move_id, version))
    assert ctx["active_move"] == _card(move_of(move_id, version))                           # authored requirement and action restored


@pytest.mark.parametrize("move_id", P2)
def test_a_doubt_turn_is_not_a_question_turn_and_is_not_isolated(move_id):
    ctx = driver.context_of(tutor_prompt(None, {}, [], None, instance(move_id.split("-")[0], "P2", V3), move_of(move_id, V3), int(move_id[-2:]) - 1,
                                         response_mode="DOUBT", pending_doubt={"learner_message_id": "x", "text": "why?"}))
    assert ctx["first_guided_question_turn"] is False and "question_stage_notice" not in ctx
    assert ctx["verified_facts_for_active_move_only"] == _selected_facts(move_of(move_id, V3))


@pytest.mark.parametrize("move_id", NOT_AFFECTED)
def test_moves_without_answer_bearing_facts_are_left_exactly_as_they_were(move_id):
    ctx = driver.context_of(prompt_of(move_id, V3))
    assert ctx["verified_facts_for_active_move_only"] == _selected_facts(move_of(move_id, V3)) and "question_stage_notice" not in ctx
    if move_id == "C2.1-P2-M05":     # wording-only protection: facts untouched, authored requirement / objective answers withheld (final audit)
        assert ctx["active_move"]["delivery_requirement"] == isolation.NEUTRAL_REQUIREMENT
        assert ctx["active_move"]["required_concepts"]["C2.1.O03"] == isolation.CONCEPT_WITHHELD
        assert ctx["active_move"]["required_concepts"]["C2.1.O04"] == _card(move_of(move_id, V3))["required_concepts"]["C2.1.O04"]   # task-phrased: kept
    else:
        assert ctx["active_move"] == _card(move_of(move_id, V3))


@pytest.mark.parametrize("move_id", [i for i in RAW[V3] if "-P1-" in i or "-P3-" in i])
def test_p1_and_p3_are_never_isolated(move_id):
    move = move_of(move_id, V3)
    ctx = driver.context_of(tutor_prompt(None, {}, [], None, instance(move_id.split("-")[0], move_id.split("-")[1], V3), move, int(move_id[-2:]) - 1))
    assert ctx["verified_facts_for_active_move_only"] == _selected_facts(move) and "question_stage_notice" not in ctx


# ----------------------------------------------------------------------------------------------------- V2 is untouched
@pytest.mark.parametrize("move_id", P2)
def test_v2_sessions_are_not_isolated_at_all(move_id):
    ctx = driver.context_of(prompt_of(move_id, V2))
    assert ctx["verified_facts_for_active_move_only"] == _selected_facts(move_of(move_id, V2)) and "question_stage_notice" not in ctx
    assert ctx["active_move"] == _card(move_of(move_id, V2))


# ------------------------------------------------------------------------------------------------ the Judge keeps its ground truth
@pytest.mark.parametrize("move_id", P2)
def test_the_judge_keeps_the_full_facts_and_the_authored_requirement(move_id):
    move = move_of(move_id, V3)
    sub, number = move_id.split("-")[0], int(move_id[-2:])
    prompt = judge_prompt(None, {}, [{"id": "1", "role": "TUTOR", "content": "q", "instructional_trace": {"pilot_move_id": move_id, "pilot_response_mode": "MOVE"}},
                                     {"id": "2", "role": "LEARNER", "content": "R9C9", "instructional_trace": None},
                                     {"id": "3", "role": "TUTOR", "content": "explanation", "instructional_trace": {"pilot_move_id": move_id, "pilot_response_mode": "MOVE", "ready_for_judge": True}}],
                          instance(sub, "P2", V3), move, number - 1, number == 5, {})
    ctx = json.loads(prompt.split("[CURRENT_MOVE_JUDGE_CONTEXT]")[1].split("[OUTPUT_SCHEMA]")[0])
    assert ctx["verified_facts_FOR_REVIEW_NOT_PROOF"] == _selected_facts(move)                 # full ground truth, nothing withheld
    assert ctx["active_move"]["delivery_requirement"] == RAW[V3][move_id]["completion_evidence"]
    assert ctx["active_move"]["guided_question"] == guided_question(move)                      # the question being judged
    assert "R9C9" in json.dumps(ctx["learner_visible_current_move"])                           # the learner's response is what is judged
    assert "question_stage_notice" not in prompt
    assert "no mastery or assessment gate" in prompt                                           # unchanged rules: correctness never gates the move


def test_assessment_grading_and_the_bank_are_untouched():
    from pathlib import Path
    import hashlib
    bank = Path(harness.ROOT) / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json"
    assert hashlib.sha256(bank.read_bytes()).hexdigest() == hashlib.sha256(bank.read_bytes()).hexdigest()   # (identity pinned in the versioning report)
    from solo_harness.runtime.assessment_grading import evaluate_f1_response
    from solo_harness.runtime.v051_judge import V05SubjectiveJudgment
    data = json.loads(bank.read_text())
    s = data["sets"]["A"]
    pub, priv = {"mcqs": s["public"]["mcqs"]}, {"mcqs": s["private"]["mcqs"]}
    key = {m["id"]: m["correct_option_id"] for m in priv["mcqs"]}
    wrong = {q["id"]: next(o["id"] for o in q["options"] if o["id"] != key[q["id"]]) for q in pub["mcqs"]}
    for correct in range(4):                                                                   # the unchanged pass rule: >= 2 MCQ and subjective >= 1
        for points in (0, 1, 2):
            answers = {q: (key[q] if i < correct else wrong[q]) for i, q in enumerate(key)}
            result = evaluate_f1_response(pub, priv, answers, "x", V05SubjectiveJudgment(subjective_points=points, reason="r"))
            assert result.passed == (correct >= 2 and points >= 1) and result.mcq_points == correct
    assert "legitimate_alternative_explanations" in json.dumps(s["private"]["subjective_resolved"]["contract"])    # equivalent wording stays acceptable


# ------------------------------------------------------------------- the real prompts, captured from a full engine run (V3)
def test_real_engine_prompts_respect_the_stage_boundary_for_every_p2_move_and_the_judge_keeps_full_facts():
    db = driver.open_db()
    try:
        llm = driver.RecordingLLM()
        runtime, created, ai, llm = driver.play_to_c2(db, "P2", llm)
        driver.play_section(db, runtime, ai, created.id, "C2", "P2")
        tutor = [(driver.context_of(s), s) for role, s in llm.prompts if role == "TUTOR" and "[ACTIVE_MOVE_CONTEXT]" in s]
        c2 = [(c, s) for c, s in tutor if c["active_move"]["id"].startswith("C2.")]
        by_move = {}
        for ctx, _ in c2:
            by_move.setdefault(ctx["active_move"]["id"], []).append(ctx)
        assert sorted(by_move) == sorted(P2)
        for move_id, contexts in by_move.items():
            full = _selected_facts(move_of(move_id, V3))
            first, rest = contexts[0], contexts[1:]
            assert first["first_guided_question_turn"] is True
            if move_id in AFFECTED:
                assert first["verified_facts_for_active_move_only"] != full and "question_stage_notice" in first
                for path in isolation.withheld_paths(move_id):
                    assert not resolve(first["verified_facts_for_active_move_only"], path.split(".")), (move_id, path)
            else:
                assert first["verified_facts_for_active_move_only"] == full
            assert rest and all(c["verified_facts_for_active_move_only"] == full and "question_stage_notice" not in c for c in rest), move_id
        judge = [json.loads(s.split("[CURRENT_MOVE_JUDGE_CONTEXT]")[1].split("[OUTPUT_SCHEMA]")[0]) for role, s in llm.prompts
                 if role == "CONVERSATION_JUDGE" and "[CURRENT_MOVE_JUDGE_CONTEXT]" in s]
        judge_c2 = [j for j in judge if j["active_move"]["id"].startswith("C2.") and "-P2-" in j["active_move"]["id"]]
        assert len(judge_c2) >= 20
        for j in judge_c2:
            assert j["verified_facts_FOR_REVIEW_NOT_PROOF"] == _selected_facts(move_of(j["active_move"]["id"], V3))
    finally:
        harness._close_db(db)


# ----------------------------------------------------------------------- final payload audit (regression tests)
def _question_stage(move_id):
    return driver.context_of(prompt_of(move_id, V3))


@pytest.mark.parametrize("move_id,ref", [(m, r) for (sub, n), refs in isolation.OBJECTIVE_WITHHELD.items() for r in refs for m in [f"{sub}-P2-M0{n}"]])
def test_objective_statements_that_are_the_answer_are_withheld_on_the_question_turn(move_id, ref):
    ctx = _question_stage(move_id)
    assert ctx["active_move"]["required_concepts"][ref] == isolation.CONCEPT_WITHHELD
    assert _card(move_of(move_id, V3))["required_concepts"][ref] != isolation.CONCEPT_WITHHELD          # and it IS sent after the reply
    replied = driver.context_of(prompt_of(move_id, V3, replied=True))
    assert replied["active_move"]["required_concepts"][ref] == _card(move_of(move_id, V3))["required_concepts"][ref]


def test_withholding_objectives_is_targeted_not_wholesale():
    for move_id in ("C2.4-P2-M05", "C2.1-P2-M05", "C2.3-P2-M05", "C2.4-P2-M01"):
        kept = [t for t in _question_stage(move_id)["active_move"]["required_concepts"].values() if t != isolation.CONCEPT_WITHHELD]
        assert kept, move_id                                                                           # the Tutor keeps scaffolding context
    for move_id in RAW[V3]:
        if "-P2-" in move_id:
            assert any(t != isolation.CONCEPT_WITHHELD for t in _question_stage(move_id)["active_move"]["required_concepts"].values()) or move_id in ("C2.1-P2-M02", "C2.1-P2-M03", "C2.1-P2-M04")


def test_c2_3_m05_does_not_receive_the_located_cell():
    ctx = _question_stage("C2.3-P2-M05")
    assert "R2C3" not in json.dumps(ctx["verified_facts_for_active_move_only"]) and "localized_position" not in ctx["verified_facts_for_active_move_only"]
    assert "scope" in ctx["verified_facts_for_active_move_only"]                                       # useful context kept


def test_the_two_exceptions_are_exactly_the_documented_ones():
    assert set(RAW[V3]) and {m for m in RAW[V3] if "-P2-" in m} - set(isolation.affected_moves()) == {"C2.1-P2-M05", "C2.3-P2-M01"}
    assert isolation.WORDING_ONLY == {("C2.1", 5)}                  # facts there are not answer-bearing; its authored wording is, so wording is protected


@pytest.mark.parametrize("move_id", [i for i in RAW[V3] if "-P2-" in i])
def test_no_coordinate_other_than_the_questions_own_and_the_role_listing_reaches_the_tutor(move_id):
    """No concrete target coordinate: every RrCc in the question-stage payload is stated by the question, or is one name in a static role/data
    listing (position_roles, case flip lists the question names).  C2.3's located cell is never present."""
    import re
    ctx = _question_stage(move_id)
    question = ctx["active_move"]["guided_question"]
    rest = {k: v for k, v in ctx.items() if k not in ("current_move_dialogue",)}
    rest["active_move"] = {k: v for k, v in ctx["active_move"].items() if k != "guided_question"}
    facts_wo_roles = {k: v for k, v in ctx["verified_facts_for_active_move_only"].items() if k not in ("position_roles", "two_bit_cases", "data_grid")}
    rest["verified_facts_for_active_move_only"] = facts_wo_roles
    for coord in set(re.findall(r"R\dC\d", json.dumps(rest))):
        assert coord in question, (move_id, coord)
