"""C2 Phase 4.1 (contract V4, a CANDIDATE that is not active): C2-026/029 case selection, the three dense moves, prerequisite sequencing, and
V2/V3 compatibility.  Deterministic, local, no provider."""
import json
import re
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader, StrictUndefined

import c2_study_driver as driver
from solo_harness.runtime import c2_answer_isolation as isolation
from solo_harness.runtime import controlled_c2_visuals as visuals
from solo_harness.runtime import controlled_executor as executor
from solo_harness.runtime.controlled_executor import contract, instance, visual_descriptor
from solo_harness.runtime.controlled_unified_prompts import _selected_facts, guided_question, judge_prompt, tutor_prompt

V2, V3, V4 = "EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3", "EKAGRAAI_CONTROLLED_C2_V4"
RAW = {v: {m["id"]: m for cell in contract("C2", v)["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t} for v in (V2, V3, V4)}
ROOT = Path(__file__).resolve().parents[1]
ENV = Environment(loader=FileSystemLoader(str(ROOT / "src/solo_harness/templates")), undefined=StrictUndefined, autoescape=True)
PEDS = ("P1", "P2", "P3")


def mv(move_id, version=V4):
    return {**{k: x for k, x in RAW[version][move_id].items() if k != "exact_delivery"}, "contract_id": version}


def names(move_id, version, key):
    return [c["name"] for c in _selected_facts(mv(move_id, version)).get(key, [])]


def prompts(move_id, version, replied=False):
    dialogue = [{"id": "t", "role": "TUTOR", "content": "q", "instructional_trace": {"pilot_move_id": move_id, "pilot_response_mode": "MOVE"}}]
    if replied:
        dialogue += [{"id": "l", "role": "LEARNER", "content": "x", "instructional_trace": None}]
    sub, ped, num = move_id.split("-")
    move = mv(move_id, version)
    tutor = tutor_prompt(None, {}, dialogue, None, instance(sub, ped, version), move, int(num[1:]) - 1)
    judge = judge_prompt(None, {}, dialogue, instance(sub, ped, version), move, int(num[1:]) - 1, num == "M05", {})
    return tutor, judge


# ======================================================================================================== C2-026 / C2-029 : case selection
def test_v3_still_has_the_documented_behaviour_and_v4_fixes_it():
    for ped in PEDS:
        assert "alternative_one_flip_position_1" in names(f"C2.1-{ped}-M02", V3, "cases")          # V3 (frozen): M05's example reaches M02
        assert "alternative_one_flip_position_1" in names(f"C2.1-{ped}-M04", V3, "cases")
        assert "alternative_one_flip_position_1" not in names(f"C2.1-{ped}-M02", V4, "cases")
        assert "alternative_one_flip_position_1" not in names(f"C2.1-{ped}-M04", V4, "cases")
    assert names("C2.4-P3-M02", V3, "two_bit_cases") == ["same_row"]                                 # V3: P3's contrast gets one case, not two


@pytest.mark.parametrize("ped,expected", [("P1", ["one_flip_position_3"]), ("P2", ["one_flip_position_3"]),
                                          ("P3", ["one_flip_position_3", "two_flips_positions_2_and_5"])])
def test_c2_1_m02_has_exactly_its_own_cases(ped, expected):
    assert names(f"C2.1-{ped}-M02", V4, "cases") == expected


def test_c2_1_m04_has_the_three_cases_it_compares_and_m05_keeps_the_alternative():
    for ped in PEDS:
        assert names(f"C2.1-{ped}-M04", V4, "cases") == ["one_flip_position_3", "two_flips_positions_2_and_5", "three_flips_positions_1_2_and_5"]
        assert "alternative_one_flip_position_1" in names(f"C2.1-{ped}-M05", V4, "cases")           # its legitimate home
        assert names(f"C2.1-{ped}-M05", V4, "cases") == names(f"C2.1-{ped}-M05", V3, "cases")


@pytest.mark.parametrize("ped", PEDS)
@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_the_alternative_frame_is_in_no_serialized_tutor_or_judge_prompt_before_m05(ped, n):
    move_id = f"C2.1-{ped}-M0{n}"
    for replied in (False, True):
        for text in prompts(move_id, V4, replied):
            assert "001101" not in text and "alternative_one_flip_position_1" not in text, (move_id, replied)
    assert "001101" in prompts(f"C2.1-{ped}-M02", V3, True)[0]                                       # and V3 does carry it (the defect)


def test_authored_content_and_visuals_before_m05_do_not_contain_the_alternative_frame():
    for ped in PEDS:
        for n in (1, 2, 3, 4):
            move_id = f"C2.1-{ped}-M0{n}"
            assert "001101" not in RAW[V4][move_id]["exact_delivery"], move_id
            for stage in ("prompt", "complete"):
                assert "001101" not in json.dumps(visuals.build(move_id, stage, V4)), (move_id, stage)


def _mentioned(text):
    return set(re.findall(r"\b[01]{6}\b", text)) | set(re.findall(r"R\dC\d", text))


def test_no_case_reaches_a_move_unless_an_earlier_or_current_authored_text_of_that_pedagogy_shows_it():
    """Generic guard: a case in a move's facts must be mentioned by that move's own authored text or by an earlier move of the same pedagogy."""
    for sub, key, tokens in (("C2.1", "cases", lambda c: {c["received_frame"]}),
                             ("C2.4", "two_bit_cases", lambda c: set(c["flipped_positions"]))):
        for ped in PEDS:
            shown = set()
            for n in range(1, 6):
                move_id = f"{sub}-{ped}-M0{n}"
                shown |= _mentioned(RAW[V4][move_id]["exact_delivery"])
                for case in _selected_facts(mv(move_id)).get(key, []):
                    assert tokens(case) <= shown, (move_id, case["name"])


@pytest.mark.parametrize("n,expected", [(2, ["same_row", "same_column"]), (3, ["same_row", "same_column", "different_rows_and_columns"]),
                                        (4, ["same_row", "same_column", "different_rows_and_columns"])])
def test_c2_4_p3_contrast_moves_receive_the_cases_they_contrast(n, expected):
    assert names(f"C2.4-P3-M0{n}", V4, "two_bit_cases") == expected


def test_p1_and_p2_c2_4_selection_is_unchanged():
    for ped in ("P1", "P2"):
        for n, case in ((2, "same_row"), (3, "same_column"), (4, "different_rows_and_columns")):
            assert names(f"C2.4-{ped}-M0{n}", V4, "two_bit_cases") == [case] == names(f"C2.4-{ped}-M0{n}", V3, "two_bit_cases")


# ============================================================================================================ prerequisite sequencing
def test_non_uniqueness_is_demonstrated_before_the_consolidation_move_in_every_pedagogy():
    first = {}
    for ped in PEDS:
        for n in range(1, 6):
            if "R1C2 and R2C1" in RAW[V4][f"C2.4-{ped}-M0{n}"]["exact_delivery"]:
                first.setdefault(ped, n)
    assert first == {"P1": 4, "P2": 4, "P3": 3}                                                       # the demonstration, then (later) the synthesis
    for ped in PEDS:
        assert "R1C2 and R2C1" not in RAW[V3][f"C2.4-{ped}-M03"]["exact_delivery"] + RAW[V3][f"C2.4-{ped}-M04"]["exact_delivery"]


def test_the_demonstration_is_in_the_tutor_facts_the_visual_and_the_judge_card_but_not_at_the_p2_question_turn():
    for ped, n in (("P1", 4), ("P2", 4), ("P3", 3)):
        move_id = f"C2.4-{ped}-M0{n}"
        assert "non_uniqueness_demo" in _selected_facts(mv(move_id))
        notes = " ".join(visuals.build(move_id, "complete", V4)["notes"])
        assert "R1C2 and R2C1" in notes and "not which two cells changed" in notes
        assert "non_uniqueness_demo" not in _selected_facts(mv(move_id, V3))                            # V3 is untouched
        assert "R1C2 and R2C1" not in " ".join(visuals.build(move_id, "complete", V3)["notes"])
    # P2 question turn: neither the tutor facts nor the visual carry it
    tutor, _ = prompts("C2.4-P2-M04", V4, replied=False)
    assert "non_uniqueness_demo" not in tutor and "R1C2" not in tutor.split("[ACTIVE_MOVE_CONTEXT]")[1]
    assert not visuals.build("C2.4-P2-M04", "prompt", V4)["notes"]
    after, _ = prompts("C2.4-P2-M04", V4, replied=True)
    assert "non_uniqueness_demo" in after                                                              # after the reply the Tutor has what it needs
    judge = prompts("C2.4-P2-M04", V4, replied=False)[1]
    assert "non_uniqueness_demo" in judge


def test_c2_3_assumption_is_demonstrated_in_m03_in_every_pedagogy_before_it_is_questioned_in_m05():
    sentence = "The receiver sees only which groups failed, not how many cells flipped."
    for ped in PEDS:
        assert sentence in RAW[V4][f"C2.3-{ped}-M03"]["exact_delivery"] and sentence not in RAW[V3][f"C2.3-{ped}-M03"]["exact_delivery"]
        assert re.search(r"exactly[- ]one", RAW[V4][f"C2.3-{ped}-M03"]["exact_delivery"].lower())
        assert all(sentence not in RAW[V4][f"C2.3-{ped}-M0{n}"]["exact_delivery"] for n in (1, 2))      # it is not in M01-M02: M03 is where it first appears


def test_the_two_p2_m05_questions_ask_only_what_was_demonstrated():
    q23, q24 = guided_question(mv("C2.3-P2-M05")), guided_question(mv("C2.4-P2-M05"))
    assert "prove" not in q23 and "assume" in q23 and "R2C3" in q23                                    # evaluate -> recall the demonstrated assumption
    assert "what can full 2D parity guarantee" not in q24 and "failed checks alone not tell" in q24
    assert guided_question(mv("C2.3-P2-M05", V3)).startswith("Do one failed row")                      # V3 unchanged
    for q in (q23, q24):
        assert q.count("?") == 1                                                                       # still one question


@pytest.mark.parametrize("mid", ["C2.3-P2-M05", "C2.4-P2-M05"])
def test_the_reframed_questions_do_not_contain_their_own_answer(mid):
    ctx = driver.context_of(prompts(mid, V4)[0])
    question = ctx["active_move"]["guided_question"]
    for banned in ("unique", "detects every", "not unique", "only one cell", "exactly one cell flipped", "exactly one transmitted"):
        assert banned not in question.lower(), (mid, banned)


# ================================================================================================================ the three dense moves
DENSE = ("C2.4-P1-M05", "C2.4-P2-M05", "C2.4-P3-M04")
MATH = {  # what each dense move must still say, before and after
    "C2.4-P1-M05": ["same row", "same column", "different rows and", "detects every", "single parity misses", "unique localization", "C3"],
    "C2.4-P2-M05": ["same row", "same column", "different rows and", "detects every", "single parity misses", "unique localization", "C3"],
    "C2.4-P3-M04": ["same row", "same column", "different row", "detects every", "single parity misses", "C3"],
}


@pytest.mark.parametrize("mid", DENSE)
def test_dense_moves_keep_every_important_mathematical_statement(mid):
    for version in (V3, V4):
        text = RAW[version][mid]["exact_delivery"].lower().replace("-", " ")
        for needle in MATH[mid]:
            assert needle.lower() in text, (version, mid, needle)


@pytest.mark.parametrize("mid", DENSE)
def test_dense_moves_are_ordered_and_no_sentence_got_longer_than_before(mid):
    text = RAW[V4][mid]["exact_delivery"]
    assert re.search(r"\bFirst\b", text) or "in order" in text.lower() or "Same row:" in text
    longest = lambda t: max(len(sentence.split()) for sentence in re.split(r"(?<=[.?!])\s+", t))
    assert longest(text) <= longest(RAW[V3][mid]["exact_delivery"]) + 8                            # no new wall of text
    ref = {m for m in RAW[V4][mid]["required_content_refs"]}
    assert ref == set(RAW[V3][mid]["required_content_refs"])                                          # same objectives


def test_dense_move_changes_add_no_learner_interaction_and_no_move():
    assert len(RAW[V4]) == len(RAW[V3]) == 60 and list(RAW[V4]) == list(RAW[V3])
    for mid, move in RAW[V4].items():
        assert move["learner_response_policy"] == RAW[V3][mid]["learner_response_policy"], mid
    assert RAW[V4]["C2.4-P1-M05"]["learner_response_policy"] == "model" and "Ask" not in RAW[V4]["C2.4-P1-M05"]["exact_delivery"]
    assert RAW[V4]["C2.4-P3-M04"]["learner_response_policy"] == "compare" and "Ask" not in RAW[V4]["C2.4-P3-M04"]["exact_delivery"]
    assert len(re.findall(r"\bAsk\s*:", RAW[V4]["C2.4-P2-M05"]["exact_delivery"])) == 1               # one response opportunity, as before
    for mid in RAW[V4]:                                                                                # P3 stays non-interactive in all 20 moves
        if "-P3-" in mid:
            assert guided_question(mv(mid)) is None and "hint_ladder" not in RAW[V4][mid]


def render(move_id, stage="complete", version=V4):
    move = {**{k: x for k, x in RAW[version][move_id].items() if k != "exact_delivery"}, "contract_id": version}
    return ENV.get_template("partials/session/controlled_c11_visual.html").render(item={"visual": visual_descriptor(move, {}, stage)})


@pytest.mark.parametrize("mid", DENSE)
def test_dense_moves_render_with_a_real_table_and_no_script(mid):
    html = render(mid)
    assert "<table" in html and "<script" not in html and html.count("<figure") == 1
    assert "Failed groups" in html and "Flipped cells" in html


def test_p1_p2_m05_tables_show_the_non_unique_explanations_only_after_the_reply():
    assert "different two-cell pairs" in render("C2.4-P1-M05") and "different two-cell pairs" in render("C2.4-P2-M05", "complete")
    prompt = render("C2.4-P2-M05", "prompt")
    assert "different two-cell pairs" not in prompt and "Detected" not in prompt and "Explanations that fit" not in prompt   # verdict and non-unique explanations hidden
    assert "Failed groups" in prompt                                                                   # the three cases' outcomes were shown in M02-M04: a learner-visible premise
    assert "different two-cell pairs" not in render("C2.4-P3-M04")                                  # P3's dense move states detection; the limit is M05's


def test_m04_complete_stage_renders_the_demonstration_and_the_prompt_stage_does_not():
    assert "R1C2 and R2C1" in render("C2.4-P1-M04") and "R1C2 and R2C1" in render("C2.4-P2-M04", "complete") and "R1C2 and R2C1" in render("C2.4-P3-M03")
    assert "R1C2 and R2C1" not in render("C2.4-P2-M04", "prompt")
    assert "R1C2 and R2C1" not in render("C2.4-P1-M04", version=V3)


# ======================================================================================================== V4 leakage under the new texts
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


@pytest.mark.parametrize("mid", [i for i in RAW[V4] if "-P2-" in i])
def test_v4_question_stage_payload_has_no_answer_leaf_and_no_unexplained_coordinate(mid):
    from test_c2_hint_ladder import _answer_leaves                                                        # same path-walker as the hint tests
    ctx = driver.context_of(prompts(mid, V4)[0])
    question = ctx["active_move"]["guided_question"]
    facts = ctx["verified_facts_for_active_move_only"]
    kept = set(_leaves(facts, []))                                                                        # premises that legitimately remain
    body = json.dumps({**ctx, "active_move": {k: v for k, v in ctx["active_move"].items() if k != "guided_question"}})
    for leaf in _answer_leaves(mid):
        assert leaf in question or leaf in kept or leaf not in body, (mid, leaf)
    premise = json.dumps({k: v for k, v in facts.items() if k in ("position_roles", "data_grid")}) + json.dumps(
        [c.get("flipped_positions") for c in facts.get("two_bit_cases", [])])
    for coord in set(re.findall(r"R\dC\d", body)):
        assert coord in question or coord in premise, (mid, coord)
    assert "non_uniqueness_demo" not in facts


# ================================================================================================= V2/V3 compatibility and the 60 moves
def test_v4_stays_inactive_and_v2_v3_are_byte_identical():
    import hashlib
    studies = ROOT / "src/solo_harness/studies"
    assert executor.ACTIVE_CONTRACT_ID["C2"] == V3 and contract("C2")["contract_id"] == V3
    assert hashlib.sha256((studies / "controlled_c2_contracts.json").read_bytes()).hexdigest().startswith("c174aee4")
    assert hashlib.sha256((studies / "controlled_c2_contracts_v3.json").read_bytes()).hexdigest().startswith("e16748d6")


@pytest.mark.parametrize("version", [V2, V3, V4])
def test_all_60_moves_build_prompts_and_visuals_for_every_version_and_stage(version):
    for mid in RAW[version]:
        for stage in ("prompt", "complete"):
            model = visuals.build(mid, stage, version)
            assert model["panels"], (version, mid, stage)
        tutor, judge = prompts(mid, version)
        assert "[ACTIVE_MOVE_CONTEXT]" in tutor and "[CURRENT_MOVE_JUDGE_CONTEXT]" in judge


def test_v2_and_v3_prompts_are_unchanged_by_the_new_policies():
    for version in (V2, V3):
        policy = contract("C2", version).get("prompt_policy", {})
        assert not policy.get("exact_case_selection") and not policy.get("prerequisite_demonstrations") and not policy.get("hint_ladder")
    for mid in ("C2.1-P2-M02", "C2.1-P1-M04", "C2.4-P3-M03", "C2.4-P1-M04"):
        facts = _selected_facts(mv(mid, V3))
        assert "non_uniqueness_demo" not in facts


# ================================================================================ real engine: a whole V4 C2 section, every pedagogy
@pytest.mark.parametrize("pedagogy", PEDS)
def test_real_engine_plays_all_20_c2_moves_under_v4_and_records_the_contract(pedagogy, monkeypatch):
    monkeypatch.setitem(executor.ACTIVE_CONTRACT_ID, "C2", V4)                                             # test-only: V4 stays inactive in the product
    db = driver.open_db()
    try:
        runtime, created, ai, llm = driver.play_to_c2(db, pedagogy)
        played = driver.play_section(db, runtime, ai, created.id, "C2", pedagogy)
        assert len(played) == 20 and played[0].startswith("C2.1-") and played[-1] == "C2.4-" + pedagogy + "-M05"
        rows = [driver._active(db, created.id, sub) or None for sub in ("C2.1", "C2.2", "C2.3", "C2.4")]
        from sqlalchemy import select
        from solo_harness.db.models import SubsectionProgress
        bound = {executor.bound_contract_id(r) for r in db.scalars(select(SubsectionProgress).where(SubsectionProgress.session_id == created.id,
                                                                                              SubsectionProgress.subsection_id.like("C2.%")))}
        assert bound == {V4}
        c2_prompts = [p for role, p in llm.prompts if role == "TUTOR" and "C2." in p.split("[ACTIVE_MOVE_CONTEXT]")[-1][:400]]
        assert all(contract_hash_v4 in p for p in c2_prompts for contract_hash_v4 in [executor.contract_sha256(contract("C2", V4))]) and c2_prompts
        assert (pedagogy == "P2") == any('"hint_policy"' in p for p in c2_prompts)                          # only P2 gets a hint policy
        assert not any("001101" in p for p in c2_prompts if any(f"C2.1-{pedagogy}-M0{n}" in p for n in (1, 2, 3, 4)) and f"C2.1-{pedagogy}-M05" not in p)
    finally:
        closer = getattr(driver.harness, "_close_db", None)
        if closer:
            closer(db)
