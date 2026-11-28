"""C2 Phase 4 (C2-022): the progressive hint ladder (contract V4, a CANDIDATE that is not active).

Deterministic; no model, no network.  Covers the contract data, the answer-safety of every hint level, the deterministic ladder state,
what the Tutor / Judge prompts carry, V2 / V3 byte-compatibility, and one real-engine multi-turn run with a scripted Tutor.
"""
import copy
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

import c2_study_driver as driver
from solo_harness.runtime import c2_answer_isolation as isolation
from solo_harness.runtime import controlled_executor as executor
from solo_harness.runtime.controlled_executor import contract, contract_sha256, instance
from solo_harness.runtime.controlled_unified_prompts import _selected_facts, guided_question, hint_state, judge_prompt, tutor_prompt

V2, V3, V4 = "EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3", "EKAGRAAI_CONTROLLED_C2_V4"
RAW = {v: {m["id"]: m for cell in contract("C2", v)["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t} for v in (V2, V3, V4)}
P2 = [i for i in RAW[V4] if "-P2-" in i]
ROOT = Path(__file__).resolve().parents[1]
# The ten authored hints that Phase 3's review found state their own answer (they are NOT delivered by the ladder).
ANSWER_GIVING = {"C2.1-P2-M04", "C2.1-P2-M05", "C2.2-P2-M01", "C2.2-P2-M04", "C2.3-P2-M01", "C2.3-P2-M04", "C2.3-P2-M05", "C2.4-P2-M01", "C2.4-P2-M03", "C2.4-P2-M05"}


def move_of(move_id, version=V4):
    return {**{k: x for k, x in RAW[version][move_id].items() if k != "exact_delivery"}, "contract_id": version}


def prompt(move_id, replies=0, version=V4, doubt=False):
    dialogue = [{"id": "t0", "role": "TUTOR", "content": "q", "instructional_trace": {"pilot_move_id": move_id, "pilot_response_mode": "MOVE"}}]
    for i in range(replies):
        dialogue += [{"id": f"l{i}", "role": "LEARNER", "content": "I am not sure", "instructional_trace": None},
                     {"id": f"t{i + 1}", "role": "TUTOR", "content": "hint", "instructional_trace": {"pilot_move_id": move_id, "pilot_response_mode": "MOVE"}}]
    dialogue = dialogue[:-1] if replies else dialogue
    return tutor_prompt(None, {}, dialogue, None, instance(move_id.split("-")[0], "P2", version), move_of(move_id, version), int(move_id[-2:]) - 1)


# ----------------------------------------------------------------------------------------------------------------- V4 identity / V3 safety
def test_v4_is_a_registered_candidate_that_is_not_active():
    assert executor.ACTIVE_CONTRACT_ID["C2"] == V3 and executor.LEGACY_CONTRACT_ID["C2"] == V2
    assert contract("C2", V4)["contract_id"] == V4 and contract("C2", V4)["supersedes"] == V3 and contract("C2")["contract_id"] == V3
    assert contract("C2", V4)["status"].startswith("CANDIDATE_NOT_ACTIVE")


def test_v2_and_v3_files_are_byte_identical_to_their_committed_versions():
    studies = ROOT / "src/solo_harness/studies"
    pins = {"controlled_c2_contracts.json": "c174aee42768504036fe3e027754c32d82ace14e03b6032a284eae02293068dd",
            "controlled_c2_contracts_v3.json": "e16748d69f0f441e5a376a51b10b49086bf20d58761b283314d093644ef3c384"}
    for name, digest in pins.items():
        assert hashlib.sha256((studies / name).read_bytes()).hexdigest() == digest, name
    assert contract_sha256(contract("C2", V2)).startswith("11f96f6c") and contract_sha256(contract("C2", V3)).startswith("e81e7e6a")


def test_v4_file_equals_the_builders_output():
    assert subprocess.run([sys.executable, str(ROOT / "tools/research/build_c2_contract_v4.py"), "--check"], env={"PYTHONPATH": str(ROOT / "src"), "PATH": ""},
                          capture_output=True).returncode == 0


def test_v4_differs_from_v3_only_by_the_declared_changes():
    a, b = copy.deepcopy(contract("C2", V3)), copy.deepcopy(contract("C2", V4))
    for key in ("contract_id", "supersedes", "status", "prompt_policy", "v4_changes", "v4_text_changes"):
        a.pop(key, None), b.pop(key, None)
    declared = set(contract("C2", V4)["v4_text_changes"])                                       # "<move>.<field>"
    for cell in b["subsections"].values():
        for ped in cell["moves_by_pedagogy"].values():
            for move in ped:
                move.pop("hint_ladder", None)
    assert b["fixed_cases"]["C2.4"].pop("non_uniqueness_demo")["also_produced_by"] == ["R1C2", "R2C1"]
    moves_a = {m["id"]: m for cell in a["subsections"].values() for ped in cell["moves_by_pedagogy"].values() for m in ped}
    moves_b = {m["id"]: m for cell in b["subsections"].values() for ped in cell["moves_by_pedagogy"].values() for m in ped}
    seen = set()
    for mid in moves_a:
        for field in moves_a[mid]:
            if moves_a[mid][field] != moves_b[mid][field]:
                seen.add(f"{mid}.{field}")
    assert seen == declared, (seen ^ declared)                                                 # every difference is declared, nothing else changed
    for mid in moves_a:
        moves_b[mid] = dict(moves_a[mid])
    # Phase 4.3 (O-3): V4 adds one fixed-case key (the assumption-only text for C2.3-M01); every other fixed case is identical.
    assert b["fixed_cases"]["C2.3"].pop("exactly_one_flip_assumption") == "Exactly one transmitted cell has flipped."
    assert a["fixed_cases"] == b["fixed_cases"] and a["control_boundary"] == b["control_boundary"]
    assert {m["id"]: m["required_content_refs"] for m in moves_a.values()} == {m["id"]: m["required_content_refs"] for m in moves_b.values()}
    assert contract("C2", V4)["prompt_policy"] == {**contract("C2", V3)["prompt_policy"], "hint_ladder": True, "question_stage_isolation_profile": "p4",
                                                    "exact_case_selection": True, "prerequisite_demonstrations": True, "sequenced_condition": True, "display_facts": True}


# ------------------------------------------------------------------------------------------------------------------------ ladder data
def test_every_p2_move_has_a_two_or_three_level_ladder_and_p1_p3_have_none():
    for mid, move in RAW[V4].items():
        if "-P2-" in mid:
            levels = move["hint_ladder"]["levels"]
            assert 2 <= len(levels) <= 3 and [x["level"] for x in levels] == list(range(1, len(levels) + 1)), mid
            assert levels[0]["kind"] == "orientation" and all(x["source"] in ("authored", "derived") and x["rationale"] for x in levels)
        else:
            assert "hint_ladder" not in move, mid


def test_authored_levels_are_verbatim_from_the_authored_hint_and_the_ten_answer_giving_ones_are_withheld():
    withheld = set()
    for mid in P2:
        ladder, delivery = RAW[V4][mid]["hint_ladder"], RAW[V4][mid]["exact_delivery"]
        authored_hint = delivery.split("Hint", 1)[1].split("Fallback", 1)[0].split("Follow through", 1)[0]
        for level in ladder["levels"]:
            if level["source"] == "authored":
                assert level["text"] in authored_hint, mid
        if "withheld_authored_hint" in ladder:
            withheld.add(mid)
            text = ladder["withheld_authored_hint"]["text"]
            assert text in authored_hint and ladder["withheld_authored_hint"]["reason"]
            assert all(text != level["text"] for level in ladder["levels"])
            assert all(level["source"] == "derived" for level in ladder["levels"]), mid          # nothing authored is delivered on a withheld move
    assert withheld == ANSWER_GIVING


def test_hint_text_is_never_the_authored_script_or_fallback():
    for mid in P2:
        fallback = RAW[V4][mid]["exact_delivery"].split("Fallback:", 1)[-1] if "Fallback:" in RAW[V4][mid]["exact_delivery"] else RAW[V4][mid]["exact_delivery"].split("Follow through:", 1)[-1]
        words_fb = re.findall(r"\w+", fallback.lower())
        grams = {tuple(words_fb[i:i + 5]) for i in range(len(words_fb) - 4)}
        for level in RAW[V4][mid]["hint_ladder"]["levels"]:
            w = re.findall(r"\w+", level["text"].lower())
            assert not any(tuple(w[i:i + 5]) in grams for i in range(len(w) - 4)), (mid, level["level"], "reuses 5 words of the fallback explanation")


# ----------------------------------------------------------------------------------------------------------------------- answer safety
def _leaves(node, acc):
    if isinstance(node, dict):
        for x in node.values():
            _leaves(x, acc)
    elif isinstance(node, list):
        for x in node:
            _leaves(x, acc)
    else:
        acc.append(str(node))
    return acc


def _answer_leaves(mid):
    facts, found = _selected_facts(move_of(mid)), []
    for path in isolation.withheld_paths(mid, "p4"):
        values = [facts]
        for part in path.split("."):
            nxt = []
            for n in values:
                if part == "*":
                    nxt += n if isinstance(n, list) else list(n.values()) if isinstance(n, dict) else []
                elif isinstance(n, dict) and part in n:
                    nxt.append(n[part])
            values = nxt
        for v in values:
            found += _leaves(v, [])
    return {x for x in found if len(x) >= 3}


@pytest.mark.parametrize("mid", P2)
def test_no_hint_level_reveals_the_answer(mid):
    question = guided_question(move_of(mid))
    answers = _answer_leaves(mid)
    for level in RAW[V4][mid]["hint_ladder"]["levels"]:
        text = level["text"]
        for leaf in answers:
            assert leaf in question or leaf not in text, (mid, level["level"], f"answer value {leaf!r}")
        for coord in re.findall(r"R\dC\d", text):
            assert coord in question, (mid, level["level"], coord)                                    # no target coordinate the question does not give
        for bits in re.findall(r"\b[01]{3,}\b", text):
            assert bits in question, (mid, level["level"], bits)                                       # no bit string the question does not give
        assert not re.search(r"\b(?:the answer is|is the answer|the correct answer)\b", text, re.I)


# Concept-level answer checks (the answer is a statement, so a value scan cannot see it): phrases that would state each move's conclusion.
FORBIDDEN = {
    "C2.1-P2-M04": ["odd number of flips", "even number of flips", "odd flips", "even flips"],
    "C2.1-P2-M05": ["does not identify", "not a position", "cannot identify", "cannot localize", "does not reveal"],
    "C2.2-P2-M01": ["rows and columns", "two-dimensional", "2d", "grid"],
    "C2.2-P2-M04": ["corner belongs", "both the bottom row and", "two checking groups", "shared corner"],
    "C2.3-P2-M01": ["its row and column", "row and column that contain"],
    "C2.3-P2-M04": ["reverse", "flip it back", "change it to 0", "restore"],
    "C2.3-P2-M05": ["do not prove", "does not prove", "only under the assumption", "cannot conclude", "assumption holds", "exactly one", "one cell flipped",
                    "single cell flipped", "only one cell", "how many cells"],
    "C2.4-P2-M01": ["single parity misses", "does not detect", "stays satisfied", "passes"],
    "C2.4-P2-M03": ["rows 1 and 2 fail", "column 1 passes", "column 1 contains both", "each affected row contains one"],
    "C2.4-P2-M05": ["detects every", "cannot uniquely", "not unique", "ambiguous", "cannot correct", "detection but", "r1c2", "r2c1", "also fit", "another pair"],
}


@pytest.mark.parametrize("mid", sorted(FORBIDDEN))
def test_no_level_on_an_answer_giving_move_states_its_conclusion(mid):
    for level in RAW[V4][mid]["hint_ladder"]["levels"]:
        low = level["text"].lower()
        assert not any(p in low for p in FORBIDDEN[mid]), (mid, level["level"], level["text"])


# --------------------------------------------------------------------------------------------------------------------- ladder state/delivery
def test_ladder_state_depends_only_on_the_number_of_learner_replies():
    move = move_of("C2.3-P2-M02")
    levels = move["hint_ladder"]["levels"]
    scoped = lambda n: [{"role": "TUTOR"}] + [{"role": r} for _ in range(n) for r in ("LEARNER", "TUTOR")][: 2 * n - 1 if n else 0]
    assert hint_state(move, scoped(0)) == {"ladder_length": 3, "learner_replies_this_move": 0, "stage": "ask", "permitted_hint": None}
    for n in (1, 2, 3):
        state = hint_state(move, scoped(n))
        assert state["stage"] == "hint_if_needed" and state["permitted_hint"]["level"] == n and state["permitted_hint"]["text"] == levels[n - 1]["text"]
    assert hint_state(move, scoped(4))["stage"] == "explain" and hint_state(move, scoped(9))["permitted_hint"] is None


@pytest.mark.parametrize("mid", P2)
def test_the_tutor_receives_exactly_the_current_level_and_no_other(mid):
    levels = RAW[V4][mid]["hint_ladder"]["levels"]
    first = driver.context_of(prompt(mid, 0))
    assert first["hint_policy"]["stage"] == "ask" and first["hint_policy"]["permitted_hint"] is None
    for n in range(1, len(levels) + 1):
        text = prompt(mid, n)
        ctx = driver.context_of(text)
        assert ctx["hint_policy"]["permitted_hint"]["text"] == levels[n - 1]["text"] and ctx["hint_policy"]["stage"] == "hint_if_needed"
        for j, other in enumerate(levels, 1):
            if j != n and other["text"] != levels[n - 1]["text"]:
                assert other["text"] not in text, (mid, n, j)                                          # later (and earlier) levels are not sent
        assert "withheld_authored_hint" not in text and "hint_ladder" not in text                       # the ladder / the answer-giving hint never reach the Tutor
    final = driver.context_of(prompt(mid, len(levels) + 1))
    assert final["hint_policy"]["stage"] == "explain" and final["hint_policy"]["permitted_hint"] is None


def test_the_hint_rules_are_in_the_prompt_only_when_the_policy_is_on():
    assert "Hint ladder (this move)" in prompt("C2.2-P2-M02", 1)
    for version in (V2, V3):
        assert "Hint ladder" not in prompt("C2.2-P2-M02", 1, version) and "hint_policy" not in prompt("C2.2-P2-M02", 1, version)


@pytest.mark.parametrize("mid", [i for i in RAW[V4] if "-P1-" in i or "-P3-" in i])
def test_p1_and_p3_are_not_given_a_hint_policy(mid):
    sub, ped, num = mid.split("-")
    text = tutor_prompt(None, {}, [], None, instance(sub, ped, V4), move_of(mid), int(num[1:]) - 1)
    assert "hint_policy" not in text and "Hint ladder" not in text                                     # P3 stays non-interactive


def test_a_doubt_turn_has_no_hint_policy():
    move = move_of("C2.2-P2-M02")
    text = tutor_prompt(None, {}, [{"id": "t", "role": "TUTOR", "content": "q", "instructional_trace": {"pilot_move_id": move["id"], "pilot_response_mode": "MOVE"}}],
                        None, instance("C2.2", "P2", V4), move, 1, response_mode="DOUBT", pending_doubt={"learner_message_id": "x", "text": "why?"})
    assert "hint_policy" not in text


# --------------------------------------------------------------------------------------------------- isolation, Judge, C2.4-M05 profile
# Moves whose V4 question-stage context legitimately differs from V3: C2.4-M05 (profile p4), C2.1-M04 (exact cases), C2.3-M05 and C2.4-M05 (reframed
# question), C2.4-M04 (the demonstration is withheld at its own question turn, so it must be absent here too).
@pytest.mark.parametrize("mid", [i for i in P2 if i not in ("C2.4-P2-M05", "C2.1-P2-M04", "C2.3-P2-M05", "C2.3-P2-M01")])   # M01: Phase 4.3 O-3 (see test_c2_phase43_o3_sequence.py)
def test_question_stage_isolation_for_v4_equals_v3_on_every_other_move(mid):
    a, b = driver.context_of(prompt(mid, 0, V3)), driver.context_of(prompt(mid, 0, V4))
    for key in ("verified_facts_for_active_move_only", "active_move", "question_stage_notice", "first_guided_question_turn"):
        assert a.get(key) == b.get(key), (mid, key)


def test_c2_4_m05_question_stage_withholds_the_per_case_evidence_and_answer_framing_objectives():
    v3, v4 = (driver.context_of(prompt("C2.4-P2-M05", 0, v)) for v in (V3, V4))
    case3 = v3["verified_facts_for_active_move_only"]["two_bit_cases"]
    assert all("failed_rows" in c for c in case3)                                                       # V3 (documented residual): outcomes were sent
    for case in v4["verified_facts_for_active_move_only"]["two_bit_cases"]:
        assert set(case) == {"name", "flipped_positions"}                                               # premises only: which cells flip, and the relationship
    text = json.dumps(v4)
    for forbidden in ("failed_rows", "failed_columns", "passing_affected", "other_groups", "guarantee", "limitation"):
        assert forbidden not in json.dumps(v4["verified_facts_for_active_move_only"])
    objectives = v4["active_move"]["required_concepts"]
    assert set(objectives.values()) == {isolation.CONCEPT_WITHHELD}                                      # all five either state or frame the answer
    assert v4["question_stage_notice"] and "C2.4.O02" in objectives


def test_c2_4_m05_after_the_reply_the_tutor_has_the_full_evidence_again_and_the_judge_always_does():
    after = driver.context_of(prompt("C2.4-P2-M05", 1, V4))
    assert any("failed_rows" in c for c in after["verified_facts_for_active_move_only"]["two_bit_cases"])
    assert "guarantee" in after["verified_facts_for_active_move_only"] and "limitation" in after["verified_facts_for_active_move_only"]
    for mid in P2:
        move = move_of(mid)
        judge = judge_prompt(None, {}, [], instance(mid.split("-")[0], "P2", V4), move, int(mid[-2:]) - 1, int(mid[-2:]) == 5, {})
        ctx = json.loads(judge.split("[CURRENT_MOVE_JUDGE_CONTEXT]")[1].split("[OUTPUT_SCHEMA]")[0])
        assert ctx["verified_facts_FOR_REVIEW_NOT_PROOF"] == _selected_facts(move)                      # complete ground truth
        assert ctx["active_move"]["delivery_requirement"] == RAW[V4][mid]["completion_evidence"]
        assert not any(level["text"] in json.dumps(ctx, ensure_ascii=False) for level in RAW[V4][mid]["hint_ladder"]["levels"])   # the Judge is not given the ladder


def test_the_two_documented_exceptions_still_have_no_answer_in_their_v4_payload():
    for mid in ("C2.3-P2-M01", "C2.1-P2-M05"):
        ctx = driver.context_of(prompt(mid, 0, V4))
        ladder_text = " ".join(l["text"] for l in RAW[V4][mid]["hint_ladder"]["levels"])
        assert ladder_text not in json.dumps(ctx)                                                       # no ladder text on the question turn
        assert ctx["hint_policy"]["stage"] == "ask"


# -------------------------------------------------------------------------------------- real engine: a scripted Tutor that gives each hint
class HintingLLM(driver.RecordingLLM):
    """Tutor returns the permitted hint (ready_for_judge=False) while stage is hint_if_needed and the learner is 'unsure'."""

    async def send(self, prepared):
        from solo_harness.runtime.ai import RawLLMResponse
        request = prepared.request
        system = request.messages[0].content
        if request.logical_role == "TUTOR" and "[ACTIVE_MOVE_CONTEXT]" in system:
            ctx = driver.context_of(system)
            policy = ctx.get("hint_policy") or {}
            if True:
                if policy.get("stage") == "ask" and ctx.get("first_guided_question_turn"):
                    payload = {"learner_message": ctx["active_move"]["guided_question"], "ready_for_judge": False}
                elif policy.get("stage") == "hint_if_needed" and ctx["active_move"]["id"] == "C2.1-P2-M02":
                    payload = {"learner_message": "HINT " + policy["permitted_hint"]["text"], "ready_for_judge": False}
                else:
                    payload = None
                if payload:
                    self.tutor_count[ctx["active_move"]["id"]] += 1                                   # keep the scripted base Tutor's own per-move count aligned
                    self.prompts.append((request.logical_role, system))
                    return RawLLMResponse(None, 200, json.dumps(payload), {"choices": [{"message": {"parsed": payload}}]}, payload, "stop", False, {}, 1)
        return await super().send(prepared)


def test_real_engine_delivers_one_hint_per_learner_turn_then_explains_and_advances(monkeypatch):
    import asyncio
    from sqlalchemy import select
    from solo_harness.db.models import SubsectionProgress
    monkeypatch.setitem(executor.ACTIVE_CONTRACT_ID, "C2", V4)
    db = driver.open_db()
    try:
        llm = HintingLLM()
        runtime, created, ai, llm = driver.play_to_c2(db, "P2", llm)
        sid = created.id
        driver.play_section(db, runtime, ai, sid, "C2", "P2", stop_after_move="C2.1-P2-M01")
        active = driver._active(db, sid, "C2.1")
        runtime.continue_controlled_c11_move(db, sid, executor.state(active)["approval_version"])
        # C2.1-P2-M02: the ask, then three unsure replies, then the explanation
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, sid)))
        seen = []
        for _ in range(3):
            active = driver._active(db, sid, "C2.1")
            assert executor.state(active)["status"] == "AWAITING_LEARNER"
            asyncio.run(ai.execute(db, ai.reserve_tutor(db, sid, learner_text="I am not sure")))
            db.refresh(active)
        hints = [json.loads(p.split("[ACTIVE_MOVE_CONTEXT]")[1].split("[OUTPUT_SCHEMA]")[0]) for role, p in llm.prompts
                 if role == "TUTOR" and "C2.1-P2-M02" in p and '"hint_policy"' in p]
        stages = [(h["hint_policy"]["stage"], (h["hint_policy"]["permitted_hint"] or {}).get("level")) for h in hints]
        assert stages[:4] == [("ask", None), ("hint_if_needed", 1), ("hint_if_needed", 2), ("hint_if_needed", 3)], stages
        assert executor.state(active)["status"] == "AWAITING_LEARNER"                                   # still the same question, no gate, no advance
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, sid, learner_text="Still not sure")))           # fourth reply: hints exhausted -> explanation
        db.refresh(active)
        assert executor.state(active)["status"] == "APPROVED_AWAITING_NEXT"
        last = [json.loads(p.split("[ACTIVE_MOVE_CONTEXT]")[1].split("[OUTPUT_SCHEMA]")[0]) for role, p in llm.prompts if role == "TUTOR" and "C2.1-P2-M02" in p][-1]
        assert last["hint_policy"]["stage"] == "explain" and last["hint_policy"]["permitted_hint"] is None
    finally:
        harness_close = getattr(driver.harness, "_close_db", None)
        if harness_close:
            harness_close(db)
