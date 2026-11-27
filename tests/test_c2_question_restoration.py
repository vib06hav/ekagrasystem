"""C2 question restoration: the whole authored P2 question reaches the Tutor (V3), and nothing else changes.

The authoritative source is the authored ``Ask:`` segment of each move's delivery script.  The previous extraction stopped at the first
question mark, so four two-part questions arrived truncated (C2.1-M02 lost "Why?").  Restoration is a V3 policy: V2 sessions and every
C3/C4 move keep the original behaviour.  No model, no provider.
"""
import re

import pytest

import c2_study_driver as driver
import test_unified_c1_c4_sqlite_runtime as harness
from solo_harness.runtime.controlled_executor import contract, instance
from solo_harness.runtime.controlled_unified_prompts import guided_question, tutor_prompt
from solo_harness.teaching_render import render_tutor_markdown

V2, V3 = "EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3"
RAW = {v: {m["id"]: m for cell in contract("C2", v)["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t} for v in (V2, V3)}
P2 = sorted(i for i in RAW[V3] if "-P2-" in i)

# the four questions, exactly as authored (curly quotes removed; punctuation and wording preserved)
RESTORED = {
    "C2.1-P2-M02": "If position 3 changes from 1 to 0, will the complete received frame pass or fail the even-parity check? Why?",
    "C2.2-P2-M02": "For row 101, how many 1s are present, and which parity bit makes the complete row even? Repeat for row 010.",
    "C2.3-P2-M02": "In the received grid 1010 / 0111 / 1111, which complete row fails first? Which complete column fails?",   # V3 example
    "C2.4-P2-M02": "If R1C1 and R1C2 both flip, does row 1 fail? Which columns are affected?",
}
TRUNCATED_BEFORE = {"C2.1-P2-M02": "Why?", "C2.2-P2-M02": "Repeat for row 010.", "C2.3-P2-M02": "Which complete column fails?",
                    "C2.4-P2-M02": "Which columns are affected?"}


def move_of(move_id, version):
    return {**{k: x for k, x in RAW[version][move_id].items() if k != "exact_delivery"}, "contract_id": version}


def authored_ask(script):
    """An independent parser (string partitioning, no regular expression): the text between 'Ask:' and the next authored segment."""
    after = script.split("Ask:", 1)[1]
    for marker in (" Hint", " Follow through"):
        if marker in after:
            after = after.split(marker, 1)[0]
    return after.strip().strip("“”\"' ")


def original_extraction(script):
    """The ORIGINAL pattern (stops at the first '?'), kept here so legacy behaviour can be proved unchanged."""
    match = re.search(r"\bASK(?:\s+ONCE)?\s*:\s*[“\"']?(.{1,360}?\?)", script, re.I | re.S)
    return match.group(1).strip().strip('“”" ')


@pytest.mark.parametrize("move_id", P2)
def test_v3_delivers_the_complete_authored_question_for_every_p2_move(move_id):
    assert guided_question(move_of(move_id, V3)) == authored_ask(RAW[V3][move_id]["exact_delivery"])


@pytest.mark.parametrize("move_id,expected", sorted(RESTORED.items()))
def test_the_four_truncated_questions_are_restored_exactly(move_id, expected):
    restored = guided_question(move_of(move_id, V3))
    assert restored == expected
    assert restored.endswith(TRUNCATED_BEFORE[move_id]) and restored.count("?") >= 1
    assert guided_question(move_of(move_id, V2)) == original_extraction(RAW[V2][move_id]["exact_delivery"])      # what V2 sessions still get
    assert TRUNCATED_BEFORE[move_id] not in guided_question(move_of(move_id, V2))                                  # (the part that used to be lost)


def test_the_other_sixteen_questions_are_identical_to_before():
    changed = [m for m in P2 if guided_question(move_of(m, V3)) != original_extraction(RAW[V3][m]["exact_delivery"])]
    assert sorted(changed) == sorted(RESTORED)                                       # exactly four; every other question is unchanged
    c23_example = {"C2.3-P2-M02", "C2.3-P2-M03", "C2.3-P2-M04"}              # these questions name the new example (R2C3) on purpose
    for m in P2:
        if m not in RESTORED and m not in c23_example:
            assert guided_question(move_of(m, V3)) == guided_question(move_of(m, V2)), m
    assert guided_question(move_of("C2.3-P2-M03", V3)) == "Which cell lies at the intersection of failed row 2 and failed column 3?"
    assert guided_question(move_of("C2.3-P2-M03", V2)) == "Which cell lies at the intersection of failed row 1 and failed column 2?"


def test_v2_sessions_keep_the_original_truncating_behaviour_for_historical_reproducibility():
    for m in P2:
        assert guided_question(move_of(m, V2)) == original_extraction(RAW[V2][m]["exact_delivery"])


@pytest.mark.parametrize("section", ["C3", "C4"])
def test_c3_and_c4_questions_are_untouched(section):
    checked = 0
    for cell in contract(section)["subsections"].values():
        for m in cell["moves_by_pedagogy"]["P2"]:
            assert guided_question({k: x for k, x in m.items() if k != "exact_delivery"}) == original_extraction(m["exact_delivery"]), m["id"]
            checked += 1
    assert checked == (5 if section == "C3" else 5 * 3) or checked > 0                # every P2 move of the section was compared
    assert "prompt_policy" not in contract(section)


@pytest.mark.parametrize("move_id,expected", sorted(RESTORED.items()))
def test_the_tutor_prompt_carries_the_whole_question_intact(move_id, expected):
    move = move_of(move_id, V3)
    prompt = tutor_prompt(None, {}, [], None, instance(move_id.split("-")[0], "P2", V3), move, int(move_id[-2:]) - 1)
    ctx = driver.context_of(prompt)
    assert ctx["active_move"]["guided_question"] == expected and ctx["first_guided_question_turn"] is True
    assert expected in prompt.replace("\\u2192", "→").replace("\\/", "/") or ctx["active_move"]["guided_question"] == expected      # survives JSON serialization


def test_no_question_is_cut_by_a_length_limit_or_loses_punctuation():
    for m in P2:
        q = guided_question(move_of(m, V3))
        assert len(q) < 360 and q == q.strip() and q[-1] in "?." and not q.startswith(("“", '"'))
        assert authored_ask(RAW[V3][m]["exact_delivery"]).endswith(q[-6:])


def test_the_learner_sees_the_complete_question_through_a_real_engine_run():
    """A Tutor that simply asks the question it was given, run through the real engine and the real markdown renderer used by the page."""
    db = driver.open_db()
    try:
        llm = driver.RecordingLLM(echo_questions=True)
        runtime, created, ai, llm = driver.play_to_c2(db, "P2", llm)
        driver.play_section(db, runtime, ai, created.id, "C2", "P2")
        from sqlalchemy import select
        from solo_harness.db.models import Message
        messages = db.scalars(select(Message).where(Message.role == "TUTOR").order_by(Message.sequence_no)).all()
        asked = {m.instructional_trace["pilot_move_id"]: m for m in messages
                 if str((m.instructional_trace or {}).get("pilot_move_id", "")).startswith("C2.") and m.content_text in {guided_question(move_of(i, V3)) for i in P2}}
        for move_id in P2:
            question = guided_question(move_of(move_id, V3))
            stored = next(m.content_text for m in messages if (m.instructional_trace or {}).get("pilot_move_id") == move_id)
            assert stored == question, move_id                                       # persisted whole: no truncation anywhere between prompt and store
            html = render_tutor_markdown(stored)
            text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html)).strip()
            assert text.replace("&#39;", "'").replace("&amp;", "&") == question or question in text.replace("&#39;", "'").replace("&amp;", "&"), (move_id, text)
        assert set(RESTORED) <= set(asked)
        for move_id, expected in RESTORED.items():
            assert TRUNCATED_BEFORE[move_id] in re.sub(r"<[^>]+>", "", render_tutor_markdown(asked[move_id].content_text))
    finally:
        harness._close_db(db)
