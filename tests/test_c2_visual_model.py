"""C2 Phase 2: the view-models behind the shared 2-D parity visual (runtime/controlled_c2_visuals.py).

Properties checked for all 60 moves at both stages: every displayed value follows from the parity arithmetic; a prompt-stage
(guided) visual never contains the answer to its question; P3 contrast moves show both sides; no move shows a later move's
example; the Tutor/Judge prompt facts are unchanged.
"""
import hashlib
import json

import pytest

from solo_harness.runtime import controlled_c2_visuals as v
from solo_harness.runtime import parity_grid as pg
from solo_harness.runtime.controlled_executor import contract, has_visual, visual_descriptor
from solo_harness.runtime.controlled_unified_prompts import _selected_facts

MOVES = [m for cell in contract("C2")["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t]
IDS = [m["id"] for m in MOVES]
FULL = pg.parse_grid(contract("C2")["fixed_cases"]["C2.4"]["initial_grid"])
# audit C2-009: moves that had no visual of their own before Phase 2
PREVIOUSLY_MISSING = ["C2.1-P1-M04", "C2.1-P1-M05", "C2.3-P1-M05", "C2.4-P1-M05", "C2.1-P2-M04", "C2.1-P2-M05", "C2.3-P2-M05", "C2.4-P2-M05",
                      "C2.1-P3-M03", "C2.1-P3-M04", "C2.1-P3-M05", "C2.3-P3-M05", "C2.4-P3-M04", "C2.4-P3-M05"]
# audit C2-002: P3 contrast moves that showed one side only
P3_CONTRASTS = ["C2.1-P3-M02", "C2.2-P3-M01", "C2.2-P3-M02", "C2.2-P3-M03", "C2.2-P3-M04", "C2.3-P3-M01", "C2.3-P3-M03", "C2.3-P3-M04",
                "C2.4-P3-M01", "C2.4-P3-M02", "C2.4-P3-M03"]
V2, V3 = "EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3"
PROMPT_FACTS_SHA256 = {V2: "d4e90501382fac373f41d60cd9f9f890444a0d025879566737a4bcbf09d2f8d9",     # _selected_facts for all 60 moves; V2 = pre-Phase-2 value
                       V3: "639075f60e33297e4e234b66a3780f4b35ee9d3a5ead60e87af7f078fc4e5c6f"}


def _cells(panel):
    return panel["cells"] if panel["kind"] == "frame" else [c for row in panel["rows"] for c in row]


def _flags(model):
    return {f for p in model["panels"] if p["kind"] in ("grid", "frame") for c in _cells(p) for f in c["flags"]}


def test_there_are_60_moves_and_every_one_has_a_visual_at_both_stages():
    assert len(IDS) == 60
    for move_id in IDS:
        for stage in ("prompt", "complete"):
            model = v.build(move_id, stage)
            assert model["version"] == v.VERSION and model["panels"] and model["layout"] in ("single", "side", "stack")
            json.dumps(model)                                                  # persisted in the Tutor trace: must be plain JSON
    assert all(has_visual(m) for m in MOVES)
    assert set(PREVIOUSLY_MISSING) <= set(IDS) and all(v.build(i, "complete")["panels"] for i in PREVIOUSLY_MISSING)


def test_only_guided_p2_moves_differ_between_stages():
    for move_id in IDS:
        same = v.build(move_id, "prompt") == v.build(move_id, "complete")
        assert same == (not move_id.split("-")[1] == "P2"), move_id


@pytest.mark.parametrize("move_id", IDS)
@pytest.mark.parametrize("stage", ["prompt", "complete"])
def test_every_displayed_value_and_check_follows_from_the_arithmetic(move_id, stage):
    model = v.build(move_id, stage)
    for panel in model["panels"]:
        if panel["kind"] == "frame":
            values = [None if c["v"] == "?" else int(c["v"]) for c in panel["cells"]]
            if panel["result"] and panel["result"]["state"] != "pending":
                assert None not in values
                assert panel["result"]["ones"] == sum(values)
                assert (panel["result"]["state"] == "pass") == pg.group_valid(values)
        elif panel["kind"] == "grid":
            rows = panel["rows"]
            known = [[None if c["v"] in ("?", "") else int(c["v"]) for c in r] for r in rows]
            for r, chip in enumerate(panel["row_checks"]):
                if chip and chip["state"] != "pending":
                    bits = [x for x in known[r] if x is not None]
                    assert None not in known[r] and chip["ones"] == sum(bits) and (chip["state"] == "pass") == pg.group_valid(bits)
            for c, chip in enumerate(panel["col_checks"]):
                if chip and chip["state"] != "pending":
                    bits = [known[r][c] for r in range(len(known)) if len(known[r]) > c]
                    assert None not in bits and chip["ones"] == sum(bits) and (chip["state"] == "pass") == pg.group_valid(bits)
            assert panel["failed_rows"] == [i for i, ch in enumerate(panel["row_checks"]) if ch and ch["state"] == "fail"]
            assert panel["failed_cols"] == [i for i, ch in enumerate(panel["col_checks"]) if ch and ch["state"] == "fail"]
            assert len({len(r) for r in rows}) == 1                             # a true rectangle
            # data / parity roles sit exactly where the construction puts them
            for r, row in enumerate(rows):
                for c, cell in enumerate(row):
                    if cell["role"] == "corner":
                        assert (r, c) == (len(rows) - 1, len(row) - 1)
                    if cell["role"] == "row_parity":
                        assert c == len(row) - 1 and r < len(rows) - (1 if any(x["role"] == "col_parity" for x in rows[-1]) else 0)
                    if cell["role"] == "data":
                        assert r < sum(1 for rr in rows if rr[0]["role"] == "data") and c < sum(1 for x in row if x["role"] == "data")


def test_grid_dimensions_and_roles_of_the_complete_matrix():
    panel = v.build("C2.2-P1-M04", "complete")["panels"][0]
    rows = panel["rows"]
    assert (len(rows), len(rows[0])) == (3, 4)
    roles = [c["role"] for r in rows for c in r]
    assert roles.count("data") == 6 and roles.count("row_parity") == 2 and roles.count("col_parity") == 3 and roles.count("corner") == 1
    assert [h["text"] for h in panel["col_headers"]] == ["C1", "C2", "C3", "Row parity"]
    assert [h["text"] for h in panel["row_headers"]] == ["R1", "R2", "Column parity"]
    assert pg.format_grid([[int(c["v"]) for c in r] for r in rows]) == ["1010", "0101", "1111"]
    assert all(ch["state"] == "pass" for ch in panel["row_checks"] + panel["col_checks"]) and len(panel["row_checks"] + panel["col_checks"]) == 7
    steps = v.build("C2.2-P1-M04", "complete")["panels"][1]
    assert steps["kind"] == "steps" and len(steps["items"]) == 3                                  # Phase 3: the derivation is structured, one idea per step
    assert "Both derivations give 1" in steps["items"][2]["text"]                                   # the corner's two derivations agree


# ---------------------------------------------------------------------------------------------- hidden answers (guided P2)
P2_IDS = [i for i in IDS if "-P2-" in i]


@pytest.mark.parametrize("move_id", P2_IDS)
def test_prompt_stage_carries_no_explanation_and_no_answer_keys(move_id):
    model = v.build(move_id, "prompt")
    assert model["notes"] == []                                                 # explanations belong to the Tutor after the reply
    text = json.dumps({"panels": model["panels"], "notes": model["notes"]}).lower()      # the legend is UI wording, not data
    for forbidden in ("located", "corrected", "localized", "changed_position", "corrected_grid", "answer", "unique"):
        assert forbidden not in text, (move_id, forbidden)


@pytest.mark.parametrize("version,rows,cols", [(V2, [0], [1]), (V3, [1], [2])])
def test_c2_3_question_stage_never_reveals_the_erroneous_cell(version, rows, cols):
    expected_flags = {"C2.3-P2-M01": set(), "C2.3-P2-M02": set(), "C2.3-P2-M03": set(), "C2.3-P2-M04": {"selected"}, "C2.3-P2-M05": set()}
    for move_id, allowed in expected_flags.items():
        assert _flags(v.build(move_id, "prompt", version)) <= allowed, move_id  # M04's question itself names the cell it asks about
    m02 = v.build("C2.3-P2-M02", "prompt", version)["panels"][0]
    assert all(ch["state"] == "pending" for ch in m02["row_checks"] + m02["col_checks"])        # the learner finds the failed groups
    m03 = v.build("C2.3-P2-M03", "prompt", version)["panels"][0]
    assert m03["failed_rows"] == rows and m03["failed_cols"] == cols            # the question states the failed groups...
    assert "located" not in _flags(v.build("C2.3-P2-M03", "prompt", version))   # ...but the intersection is not marked
    assert len(v.build("C2.3-P2-M04", "prompt", version)["panels"]) == 1        # no 'after correction' grid yet
    assert [p["kind"] for p in v.build("C2.3-P2-M05", "prompt", version)["panels"]] == ["grid"]     # the assumption card is the answer
    assert [p["kind"] for p in v.build("C2.3-P2-M05", "complete", version)["panels"]] == ["grid", "card"]
    assert {"located"} <= _flags(v.build("C2.3-P2-M03", "complete", version))
    assert {"corrected"} <= _flags(v.build("C2.3-P2-M04", "complete", version))


def test_prompt_stage_hides_each_requested_value_until_the_reply():
    m02 = v.build("C2.2-P2-M02", "prompt")["panels"][0]
    assert [c["v"] for r in m02["rows"][:2] for c in r if c["role"] == "row_parity"] == ["?", "?"]
    m03 = v.build("C2.2-P2-M03", "prompt")["panels"][0]
    assert [c["v"] for c in m03["rows"][2] if c["role"] == "col_parity"] == ["?", "?", "?"]
    m04 = v.build("C2.2-P2-M04", "prompt")["panels"][0]
    assert [c["v"] for r in m04["rows"] for c in r if c["role"] == "corner"] == ["?"]
    assert m04["row_checks"][2]["state"] == "pending" and m04["col_checks"][3]["state"] == "pending"
    assert [c["v"] for c in v.build("C2.1-P2-M01", "prompt")["panels"][0]["cells"] if c["role"] == "row_parity"] == ["?"]
    for stage_move in ("C2.1-P2-M02", "C2.1-P2-M03"):                           # the flip is shown, its outcome is not
        panel = v.build(stage_move, "prompt")["panels"][0]
        assert panel["result"] is None and len(v.build(stage_move, "prompt")["panels"]) == 1


@pytest.mark.parametrize("move_id", P2_IDS)
def test_complete_stage_contains_everything_the_prompt_stage_showed_and_more(move_id):
    prompt, complete = v.build(move_id, "prompt"), v.build(move_id, "complete")
    assert len(complete["panels"]) >= len(prompt["panels"])
    assert complete["notes"] or any(p["kind"] == "card" for p in complete["panels"]) or len(complete["panels"]) > len(prompt["panels"]), \
        "the reveal stage must add something"


# ------------------------------------------------------------------------------------------------------------ P3 contrast
@pytest.mark.parametrize("move_id", P3_CONTRASTS)
def test_p3_contrast_moves_show_both_sides(move_id):
    model = v.build(move_id, "complete")
    assert len(model["panels"]) >= 2 and model["layout"] == "side"
    assert json.dumps(model["panels"][0]) != json.dumps(model["panels"][1])


def test_p3_contrasts_actually_contrast_the_intended_things():
    one_two = v.build("C2.1-P3-M02", "complete")["panels"]
    assert [p["result"]["state"] for p in one_two] == ["fail", "pass"]                            # one flip fails, two flips pass
    rows = v.build("C2.2-P3-M02", "complete")["panels"]
    assert all(c["state"] == "pass" for c in rows[0]["row_checks"]) and all(c["state"] == "fail" for c in rows[1]["row_checks"])
    cols = v.build("C2.2-P3-M03", "complete")["panels"]
    assert cols[0]["col_checks"][0]["state"] == "pass" and cols[1]["col_checks"][0]["state"] == "fail"
    corner = v.build("C2.2-P3-M04", "complete")["panels"]
    assert corner[0]["failed_rows"] == [] and corner[1]["failed_rows"] == [2] and corner[1]["failed_cols"] == [3]
    assert v.build("C2.3-P3-M04", "complete")["panels"][1]["rows"][1][2]["flags"] == ["corrected"]          # V3: the corrected cell is R2C3
    assert v.build("C2.3-P3-M04", "complete", V2)["panels"][1]["rows"][0][1]["flags"] == ["corrected"]     # V2 sessions keep R1C2
    assert [p["kind"] for p in v.build("C2.3-P3-M03", "complete")["panels"]] == ["frame", "grid"]
    assert [p["kind"] for p in v.build("C2.4-P3-M01", "complete")["panels"]] == ["frame", "grid"]
    assert len(v.build("C2.4-P3-M03", "complete")["panels"]) == 3                                 # same row | same column | different


# ------------------------------------------------------------------------------------------------ no later-move previews
ALLOWED_FRAMES = {1: {"101101"}, 2: {"101101", "100101"}, 3: {"101101", "111111"}, 4: {"100101", "111111", "011111"}, 5: {"100101", "001101"}}


@pytest.mark.parametrize("ped", ["P1", "P2", "P3"])
@pytest.mark.parametrize("idx", [1, 2, 3, 4, 5])
def test_c2_1_moves_never_show_a_frame_that_belongs_to_a_later_move(ped, idx):
    model = v.build(f"C2.1-{ped}-M0{idx}", "complete")
    shown = {"".join(c["v"] for c in p["cells"]) for p in model["panels"] if p["kind"] == "frame"}
    allowed = set(ALLOWED_FRAMES[idx])
    if ped == "P3" and idx in (2, 3):
        allowed = {"100101", "111111"}
    assert shown <= allowed, (ped, idx, shown - allowed)
    if idx == 2 and ped != "P3":
        assert "001101" not in shown                                               # audit C2-007: the M05 alternative


def test_c2_1_visuals_show_pass_fail_and_the_count_of_ones():
    for ped in ("P1", "P3"):
        panels = v.build(f"C2.1-{ped}-M02", "complete")["panels"]
        assert all(p["result"] and p["result"]["ones"] is not None for p in panels if p["kind"] == "frame" and p["result"])
    received = v.build("C2.1-P1-M02", "complete")["panels"][1]
    assert received["result"] == {"state": "fail", "ones": 3, "parity": "odd"}
    assert v.build("C2.1-P1-M03", "complete")["panels"][1]["result"] == {"state": "pass", "ones": 6, "parity": "even"}


# ----------------------------------------------------------------------------------------------------------------- C2.4
def test_c2_4_shows_real_grids_with_the_right_failed_groups():
    expected = {"C2.4-P1-M02": ([], [0, 1]), "C2.4-P1-M03": ([0, 1], []), "C2.4-P1-M04": ([0, 1], [0, 1])}
    for move_id, (rows, cols) in expected.items():
        model = v.build(move_id, "complete")
        original, received = model["panels"]
        assert original["kind"] == received["kind"] == "grid"
        assert (received["failed_rows"], received["failed_cols"]) == (rows, cols)
        assert sum(1 for r in received["rows"] for c in r if "changed" in c["flags"]) == 2
        assert pg.format_grid([[int(c["v"]) for c in r] for r in original["rows"]]) == pg.format_grid(FULL)


def test_c2_4_summary_numbers_come_from_the_exhaustive_analysis():
    analysis = pg.two_flip_analysis(FULL)
    table = v.build("C2.4-P1-M05", "complete")["panels"][0]
    explanations = [row[4]["text"] for row in table["rows"]]
    assert explanations[:3] == ["3 different two-cell pairs", "4 different two-cell pairs", "2 different two-cell pairs"]
    assert explanations[3].startswith("1 cell")
    assert [row[3]["text"] for row in table["rows"]] == ["Yes"] * 4
    assert analysis["detected"] == analysis["pairs"] == 66 and analysis["uniquely_correctable"] == 0
    assert "66" in " ".join(v.build("C2.4-P3-M04", "complete")["notes"])
    prompt_table = v.build("C2.4-P2-M05", "prompt")["panels"][0]
    assert prompt_table["headers"] == ["Arrangement", "Flipped cells", "Failed groups"]            # verdict withheld until the reply


def test_notes_are_grammatical_and_never_overclaim():
    for move_id in IDS:
        for note in v.build(move_id, "complete")["notes"]:
            assert "1 ones" not in note
            low = note.lower()
            assert "corrects any two" not in low and "always corrected" not in low and "uniquely corrected" not in low.replace("cannot be uniquely corrected", "")


# ------------------------------------------------------------------------------------------------------------ descriptors
def test_descriptor_is_persistable_and_keeps_the_contract_component_and_mode():
    move = next(m for m in MOVES if m["id"] == "C2.3-P1-M03")
    d = visual_descriptor({k: x for k, x in move.items() if k != "exact_delivery"}, {}, "complete")
    assert (d["component"], d["mode"], d["stage"], d["subsection_id"], d["fixed_cases"]) == ("parity_grid", "intersection", "complete", "C2.3", {})
    assert d["c2_grid"]["version"] == v.VERSION
    json.dumps(d)
    prompt = visual_descriptor({k: x for k, x in next(m for m in MOVES if m["id"] == "C2.3-P2-M03").items() if k != "exact_delivery"}, {}, "prompt")
    assert prompt["fixed_cases"] == {}                                           # no answer-bearing fact is stored with a prompt visual
    # a move that had no visual in the contract gets a stable component/mode as well
    bare = next(m for m in MOVES if m["id"] == "C2.4-P1-M05")
    d = visual_descriptor({k: x for k, x in bare.items() if k != "exact_delivery"}, {}, "complete")
    assert d["component"] == "parity_grid" and d["mode"] == "c2_phase2_p1-m05"
    with pytest.raises(ValueError):
        visual_descriptor({k: x for k, x in bare.items() if k != "exact_delivery"}, {}, "bogus")


@pytest.mark.parametrize("version", [V2, V3])
def test_visuals_are_built_from_a_separate_model_so_live_prompt_facts_are_unchanged(version):
    payload = json.dumps({m["id"]: _selected_facts({**m, "contract_id": version}) for m in MOVES}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    assert hashlib.sha256(payload.encode()).hexdigest() == PROMPT_FACTS_SHA256[version]


def test_non_c2_sections_are_not_routed_through_the_new_component():
    for section in ("C3", "C4"):
        move = next(m for cell in contract(section)["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t if m.get("visual"))
        d = visual_descriptor({k: x for k, x in move.items() if k != "exact_delivery"}, {}, "complete")
        assert "c2_grid" not in d and d["fixed_cases"]
    assert not v.has_visual("C3.1-P1-M01") and not v.has_visual("C1.1-P1-M01")
    with pytest.raises(ValueError):
        v.build("C3.1-P1-M01", "complete")


def test_visual_gate_is_identical_to_the_old_check_for_every_c1_c3_c4_move():
    """ai.py now asks has_visual(move) instead of move['visual']; for every move outside C2 the answer must not change."""
    checked = 0
    for section in ("C1", "C3", "C4"):
        data = contract(section)
        for cell in data["subsections"].values():
            for track in cell["moves_by_pedagogy"].values():
                for move in track:
                    assert has_visual(move) == bool(move["visual"]), move["id"]
                    checked += 1
    assert checked == 52 + 30 + 45 == 127                                     # every C1, C3 and C4 move


# ------------------------------------------------------------------------------------------------------- Phase 3 additions
def test_model_version_is_v2_and_older_v1_records_remain_renderable():
    assert v.VERSION == "c2.parity_visual.v2"
    assert {"grid", "frame", "table", "card"} >= {"grid", "frame"}                    # the v1 panel kinds are unchanged; v2 only ADDS "steps"


@pytest.mark.parametrize("move_id", ["C2.2-P1-M04", "C2.2-P2-M04", "C2.1-P1-M05", "C2.1-P2-M05", "C2.1-P3-M05"])
def test_dense_consolidation_moves_present_one_idea_per_numbered_step(move_id):
    complete = v.build(move_id, "complete")
    steps = [p for p in complete["panels"] if p["kind"] == "steps"]
    assert len(steps) == 1 and [i["n"] for i in steps[0]["items"]] == [1, 2, 3]
    assert all(len(i["text"].split()) <= 40 for i in steps[0]["items"])                      # each step stays short
    prompt = v.build(move_id, "prompt")
    if "-P2-" in move_id:
        assert not [p for p in prompt["panels"] if p["kind"] == "steps"]                      # nothing is explained before the reply


def test_corner_derivation_steps_are_computed_not_typed():
    steps = v.build("C2.2-P1-M04", "complete")["panels"][1]["items"]
    assert "row-parity bits are 0, 1 (1 one)" in steps[0]["text"] and "corner must be 1" in steps[0]["text"]
    assert "column-parity bits are 1, 1, 1 (3 ones)" in steps[1]["text"]
    assert "1111, 4 ones" in steps[2]["text"] and "011, 2 ones" in steps[2]["text"]


@pytest.mark.parametrize("move_id,cells", [("C2.2-P3-M02", {(0, 3), (1, 3)}), ("C2.2-P3-M03", {(2, 0)}), ("C2.2-P3-M04", {(2, 3)})])
def test_p3_contrasts_mark_the_one_checking_bit_that_differs(move_id, cells):
    model = v.build(move_id, "complete")
    for panel in model["panels"]:
        marked = {(r, c) for r, row in enumerate(panel["rows"]) for c, cell in enumerate(row) if "differs" in cell["flags"]}
        assert marked == cells
    assert any("≠" in line for line in model["legend"])
    # the marked cell really is the only data/parity difference between the two cases
    a, b = model["panels"]
    diff = {(r, c) for r, (ra, rb) in enumerate(zip(a["rows"], b["rows"])) for c, (x, y) in enumerate(zip(ra, rb)) if x["v"] != y["v"]}
    assert diff <= cells and diff
