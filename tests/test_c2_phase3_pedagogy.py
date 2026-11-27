"""C2 Phase 3: pedagogy and research-validity tests (updated for the approved V3 contract).

* PASSING tests protect the research design in BOTH contract versions (move structure, policies) and record the historical V2 findings
  that motivated V3 (the repeated example, the answer in the question-stage context, the truncated questions).
* Tests named ``..._resolved_in_v3`` assert that the approved changes achieved what the Phase 3 findings asked for.
* STRICT expected-failures remain only for the hint findings (C2-022), which were not part of the approved changes.
"""
import hashlib
import json
import re

import pytest

from solo_harness.runtime import controlled_executor as executor
from solo_harness.runtime import parity_grid as pg
from solo_harness.runtime.controlled_executor import contract, instance
from solo_harness.runtime.controlled_unified_prompts import _card, _selected_facts, guided_question, tutor_prompt

V2, V3 = "EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3"
RAW = {v: {m["id"]: m for cell in contract("C2", v)["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t} for v in (V2, V3)}
MOVES = RAW[V3]
P2 = [i for i in MOVES if "-P2-" in i]
FIXED = {v: contract("C2", v)["fixed_cases"] for v in (V2, V3)}
FULL = pg.parse_grid(FIXED[V3]["C2.4"]["initial_grid"])


def move_of(move_id, version):
    return {**{k: x for k, x in RAW[version][move_id].items() if k != "exact_delivery"}, "contract_id": version}


# ------------------------------------------------------------------------------------------------------ research protection
@pytest.mark.parametrize("version", [V2, V3])
def test_the_instructional_structure_the_research_depends_on_is_identical_in_both_versions(version):
    policies = {"P1": "model", "P2": "guided", "P3": "compare"}
    data = contract("C2", version)
    assert len([m for c in data["subsections"].values() for t in c["moves_by_pedagogy"].values() for m in t]) == 60
    for sid, cell in data["subsections"].items():
        for ped, moves in cell["moves_by_pedagogy"].items():
            assert [m["id"] for m in moves] == [f"{sid}-{ped}-M0{i}" for i in range(1, 6)]
            assert {m["learner_response_policy"] for m in moves} == {policies[ped]}     # P1 observe / P2 one response / P3 contrast (P3 stays non-interactive)
    assert data["control_boundary"]["judge"].endswith("never mastery")


@pytest.mark.parametrize("version", [V2, V3])
def test_p2_moves_never_gate_progression_on_correctness_and_always_carry_hint_and_fallback(version):
    for mid in P2:
        text = RAW[version][mid]["exact_delivery"]
        assert len(re.findall(r"\bAsk\s*:", text)) == 1, mid                              # exactly one learner response opportunity
        assert "Hint" in text and ("Fallback" in text or "Follow through" in text), mid
        assert re.search(r"[Cc]ontinue (?:to the next move )?regardless", text), mid      # no mastery gate


@pytest.mark.parametrize("version", [V2, V3])
def test_every_curriculum_objective_is_covered_by_every_pedagogy(version):
    for sid, cell in contract("C2", version)["subsections"].items():
        legend = set(cell["content_reference_legend"])
        for ped, moves in cell["moves_by_pedagogy"].items():
            assert legend <= {r for m in moves for r in m["required_content_refs"]}, (sid, ped)


def test_p3_stays_non_interactive_and_p1_p3_have_no_question_turn_in_v3():
    for mid, move in MOVES.items():
        if "-P3-" in mid:
            assert move["learner_response_policy"] == "compare" and "Ask" not in move["exact_delivery"].split(":")[0]
    for mid in MOVES:
        if "-P1-" in mid or "-P3-" in mid:
            assert guided_question(move_of(mid, V3)) is None


# ------------------------------------------------------------- C2-004: the historical finding and its resolution
def test_historical_v2_repeated_the_c2_2_example_in_c2_3():
    old, new = FIXED[V2]["C2.2"]["receiver_corruption"], FIXED[V2]["C2.3"]["receiver_corruption"]
    assert old["changed_position"] == new["changed_position"] == "R1C2" and old["received_grid"] == new["received_grid"] and old["failed_groups"] == new["failed_groups"]


def test_c2_3_example_is_independent_of_the_c2_2_example_resolved_in_v3():
    old, new = FIXED[V3]["C2.2"]["receiver_corruption"], FIXED[V3]["C2.3"]["receiver_corruption"]
    assert FIXED[V3]["C2.2"] == FIXED[V2]["C2.2"]                                           # the C2.2 example itself is untouched
    assert new["changed_position"] != old["changed_position"] and new["received_grid"] != old["received_grid"]
    assert not set(new["failed_groups"]) & set(old["failed_groups"])                         # no failed group in common: memory cannot answer M02
    received = pg.parse_grid(new["received_grid"])
    assert pg.locate_single(received) == (1, 2) and pg.correct(received, (1, 2)) == FULL    # unique intersection R2C3; reversing it restores the grid
    assert new["failed_groups"] == ["R2", "C3"] and new["received_grid"] == ["1010", "0111", "1111"]
    assert "R2C3" not in {p for case in FIXED[V3]["C2.4"]["two_bit_cases"] for p in case["flipped_positions"]}


@pytest.mark.parametrize("move_id", ["C2.3-P2-M03", "C2.3-P2-M04"])
def test_c2_3_authored_requirements_do_not_name_the_cell_resolved_in_v3(move_id):
    assert re.search(r"R\dC\d", RAW[V2][move_id]["completion_evidence"])                    # historical: they did
    assert not re.search(r"R\dC\d", RAW[V3][move_id]["completion_evidence"])


# ----------------------------------------------------------------------------------------------- question-stage exposure
ANSWER_KEYS = {"C2.1": {"result", "ones_count"}, "C2.2": {"changed_position", "corner_parity_bit", "row_parity_bits", "column_parity_bits"},
               "C2.3": {"changed_position", "localized_position", "correction", "corrected_grid"}, "C2.4": {"guarantee", "limitation"}}
# Historical (V2) finding, kept as a record: verified facts the Tutor received on the FIRST guided turn that contain the answer.
V2_QUESTION_STAGE_EXPOSURE = {
    "C2.1-P2-M02": {"ones_count", "result"}, "C2.1-P2-M03": {"ones_count", "result"}, "C2.1-P2-M04": {"ones_count", "result"},
    "C2.1-P2-M05": {"ones_count", "result"}, "C2.2-P2-M02": {"row_parity_bits"}, "C2.2-P2-M03": {"column_parity_bits"},
    "C2.2-P2-M04": {"corner_parity_bit"}, "C2.2-P2-M05": {"changed_position"}, "C2.3-P2-M02": {"changed_position"},
    "C2.3-P2-M03": {"changed_position", "localized_position"}, "C2.3-P2-M04": {"corrected_grid", "correction"},
    "C2.3-P2-M05": {"localized_position"}, "C2.4-P2-M05": {"guarantee", "limitation"}}


def _keys(obj, acc):
    if isinstance(obj, dict):
        for k, x in obj.items():
            acc.add(k)
            _keys(x, acc)
    elif isinstance(obj, list):
        for x in obj:
            _keys(x, acc)
    return acc


def _context(move_id, version):
    move = move_of(move_id, version)
    prompt = tutor_prompt(None, {}, [], None, instance(move_id.split("-")[0], "P2", version), move, int(move_id[-2:]) - 1)
    return json.loads(prompt.split("[ACTIVE_MOVE_CONTEXT]")[1].split("[OUTPUT_SCHEMA]")[0])


def test_v2_question_stage_exposure_is_still_exactly_the_recorded_inventory():
    found = {mid: leaked for mid in P2 for leaked in [_keys(_context(mid, V2)["verified_facts_for_active_move_only"], set()) & ANSWER_KEYS[mid.split("-")[0]]] if leaked}
    assert found == V2_QUESTION_STAGE_EXPOSURE                                              # V2 sessions behave exactly as before (13 of 20 by these keys)


# The fact keys that ARE the answer to their move's question, per move.  (The full, authoritative table is c2_answer_isolation.WITHHELD, checked in
# test_c2_answer_isolation.py; this is the independent spot-check recorded from the Phase 3 finding.)
ANSWER_KEY_BY_MOVE = {"C2.1-P2-M02": {"cases"}, "C2.1-P2-M03": {"cases"}, "C2.2-P2-M02": {"row_parity_bits"}, "C2.2-P2-M03": {"column_parity_bits"},
                      "C2.2-P2-M04": {"corner_parity_bit"}, "C2.3-P2-M03": {"localized_position"}, "C2.3-P2-M04": {"correction", "corrected_grid"},
                      "C2.3-P2-M05": {"condition"}, "C2.4-P2-M01": {"single_parity_comparison"}, "C2.4-P2-M05": {"guarantee", "limitation"}}


def test_question_stage_tutor_context_is_free_of_the_answer_keys_resolved_in_v3():
    for mid, keys in ANSWER_KEY_BY_MOVE.items():
        assert not _keys(_context(mid, V3)["verified_facts_for_active_move_only"], set()) & keys, mid
        assert keys <= _keys(_context(mid, V2)["verified_facts_for_active_move_only"], set()), mid     # and they WERE there in V2
    for mid in ("C2.3-P2-M02", "C2.3-P2-M03", "C2.3-P2-M04"):
        assert "R2C3" not in json.dumps(_context(mid, V3)["verified_facts_for_active_move_only"])
        assert "R2C3" not in json.dumps({k: x for k, x in _context(mid, V3)["active_move"].items() if k != "guided_question"})


# ------------------------------------------------------------------------------------------------------------ hint inventory
# Heuristic, documented rubric: does the single authored hint already state the answer (or the key idea of it) to its own question?
ANSWER_PHRASES = {
    "C2.1-P2-M01": r"101101", "C2.1-P2-M02": r"\bfail", "C2.1-P2-M03": r"\bpass", "C2.1-P2-M04": r"odd.{0,40}even|even.{0,40}odd",
    "C2.1-P2-M05": r"violation, not a position|not a position",
    "C2.2-P2-M01": r"more than one row", "C2.2-P2-M02": r"\bR1C4\b", "C2.2-P2-M03": r"\bparity bit of 1\b", "C2.2-P2-M04": r"bottom row and the rightmost column",
    "C2.2-P2-M05": r"row 1 and column 2",
    "C2.3-P2-M01": r"row and column that contain", "C2.3-P2-M02": r"row 1.{0,20}column 2", "C2.3-P2-M03": r"R\dC\d",
    "C2.3-P2-M04": r"reverse the received value", "C2.3-P2-M05": r"assumption",
    "C2.4-P2-M01": r"even number of bits", "C2.4-P2-M02": r"columns? 1 and 2", "C2.4-P2-M03": r"column 1 contains both|each affected row contains one flip",
    "C2.4-P2-M04": r"rows? 1 and 2", "C2.4-P2-M05": r"noticing that an error exists"}
HINT_GIVES_THE_ANSWER = {"C2.1-P2-M04", "C2.1-P2-M05", "C2.2-P2-M01", "C2.2-P2-M04", "C2.3-P2-M01", "C2.3-P2-M04", "C2.3-P2-M05", "C2.4-P2-M01",
                         "C2.4-P2-M03", "C2.4-P2-M05"}


def _hint(move_id):
    return re.search(r"Hint\s*(?:, if needed)?\s*:\s*[“\"]?(.*?)[”\"]?\s*(?:Fallback|Follow through)\s*:", MOVES[move_id]["exact_delivery"], re.S).group(1)


def test_every_p2_move_has_exactly_one_hint_level_so_there_is_no_hint_ladder():
    for mid in P2:
        assert len(re.findall(r"\bHint\b", MOVES[mid]["exact_delivery"])) == 1, mid


def test_inventory_of_hints_that_already_state_their_own_answer():
    flagged = {mid for mid in P2 if re.search(ANSWER_PHRASES[mid], _hint(mid), re.I)}
    assert flagged == HINT_GIVES_THE_ANSWER                                              # 10 of 20 (heuristic rubric, see the review)


@pytest.mark.xfail(strict=True, reason="C2-PH-01: half of the P2 hints state the answer; a graded hint ladder needs a contract change (approval)")
@pytest.mark.parametrize("move_id", sorted(HINT_GIVES_THE_ANSWER))
def test_TARGET_a_hint_does_not_state_the_answer(move_id):
    assert not re.search(ANSWER_PHRASES[move_id], _hint(move_id), re.I)


# -------------------------------------------------------------- authored questions truncated before the Tutor sees them (resolved)
def _authored_ask(version, move_id):
    after = RAW[version][move_id]["exact_delivery"].split("Ask:", 1)[1]
    for marker in (" Hint", " Follow through"):
        after = after.split(marker, 1)[0]
    return after.strip().strip("“”\"' ")


TRUNCATED_QUESTIONS_V2 = {"C2.1-P2-M02": "Why?", "C2.2-P2-M02": "Repeat for row 010.", "C2.3-P2-M02": "Which complete column fails?",
                          "C2.4-P2-M02": "Which columns are affected?"}


def test_v2_still_truncates_exactly_the_four_recorded_questions():
    lost = {}
    for mid in P2:
        asked, authored = guided_question(move_of(mid, V2)), _authored_ask(V2, mid)
        if authored != asked and authored.startswith(asked):
            lost[mid] = authored[len(asked):].strip()
    assert lost == TRUNCATED_QUESTIONS_V2


def test_the_tutor_receives_the_whole_authored_question_resolved_in_v3():
    for mid in P2:
        assert guided_question(move_of(mid, V3)) == _authored_ask(V3, mid), mid
