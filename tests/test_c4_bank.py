"""C4 V2.0 review-candidate bank (Stage 3): structure, oracle-backed validation, public/private separation, scoring
contract, deterministic generation and rejection of invalid banks. Offline only: no provider, database or network.

The bank and its builder are private, git-ignored content files; these tests are skipped when they are not present.
No set's systems, corruptions, keys or accepted answers are written here: the exact approved content is pinned by the
bank's SHA-256 (which also sits in the public manifest), and every fact is checked against the oracle at test time.
"""
from __future__ import annotations

import copy
import hashlib
import itertools
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from private_banks import BANK_DIR, NO_BANKS
from solo_harness.runtime import c4_bank as B
from solo_harness.runtime import c4_contract_judge as J
from solo_harness.runtime import c4_oracle as O
from solo_harness.runtime.assessment_snapshot import _leaks

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "local-artifacts" / "c4_content_development" / "v2_0"
NAME = "EKAGRAAI_C4_ASSESSMENT_BANK_A_B_C_V2.0_3MCQ_1SUB_REVIEW_CANDIDATE.json"
BANK_FILE = BANK_DIR / NAME
BUILDER = DEV / "scripts" / "build_c4_v2_0.py"
BANK_SHA = "0b6867d33aaac00af33934ab148d90111ec3f1fa22aae0639da22e47247d8000"
needs_bank = pytest.mark.skipif(not BANK_FILE.is_file(), reason=NO_BANKS)
needs_builder = pytest.mark.skipif(not BUILDER.is_file(), reason="private C4 V2.0 builder is not installed")
pytestmark = needs_bank

@pytest.fixture(scope="module")
def raw():
    return BANK_FILE.read_bytes()


@pytest.fixture
def bank(raw):
    return json.loads(raw)


def sub(bank, s):
    return bank["sets"][s]["private"]["subjectives_resolved"][0]


# --------------------------------------------------------------------------- identity and schema
def test_bank_hash_is_the_recorded_one(raw):
    assert hashlib.sha256(raw).hexdigest() == BANK_SHA


def test_bank_passes_the_c4_validator(bank):
    assert B.validate_bank(bank) == []


def test_top_level_metadata(bank):
    assert (bank["transition_id"], bank["solo_from"], bank["solo_to"], bank["solo_target"]) == \
        ("C4", "Relational", "Extended Abstract", "R_to_EA")
    assert "PENDING" in bank["status"] and "approved_by" not in bank and bank.get("approved") is not True
    assert bank["blueprint"]["questions_per_set"] == {"mcq": 3, "subjective": 1}
    assert [s["slot"] for s in bank["blueprint"]["slots"]] == ["MCQ1", "MCQ2", "MCQ3", "SUB1"]
    assert {s["slot"]: (s["role"], s["subsections"]) for s in bank["blueprint"]["slots"]} == B.ROLES
    assert [g["id"] for g in bank["blueprint"]["coverage_gaps"]] == ["C4.1.O01", "C4.1.O05", "C4.3.O06"]
    assert bank["scoring"]["subjective"]["possible_points_per_item"] == [0, 1, 2, None]
    assert sorted(bank["sets"]) == ["A", "B", "C"]
    prov = bank["provenance"]
    assert prov["curriculum_ground_truth_verified"]["matches"] is True
    assert prov["tracked_sources"]["curriculum_ground_truth"]["sha256"] == \
        "73d444c32f050d004a49467a7fd028a825e5225f42a9e3ec148f8798e13777cd"
    assert {u["name"] for u in prov["unavailable_sources"]} == {"EKAGRAAI_C4_ALL_45_MOVE_CONTRACTS_V1.json",
                                                                "C4 V1.0 assessment candidate"}
    assert all(u["status"] == "ABSENT_NOT_RECONSTRUCTED" for u in prov["unavailable_sources"])


def test_tracked_sources_recorded_in_the_bank_are_unchanged(bank):
    for entry in bank["provenance"]["tracked_sources"].values():
        assert hashlib.sha256((ROOT / entry["path"]).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == entry["sha256"], entry["path"]


@pytest.mark.parametrize("s", B.SETS)
def test_set_structure_ids_roles_and_refs(bank, s):
    data = bank["sets"][s]
    pub, prv = data["public"], data["private"]
    assert set(pub) == {"notation", "mcqs", "subjectives"} and set(prv) == {"mcqs", "subjectives_resolved"}
    assert [q["id"] for q in pub["mcqs"]] == [q["id"] for q in prv["mcqs"]] == ["MCQ1", "MCQ2", "MCQ3"]
    assert [q["id"] for q in pub["subjectives"]] == [q["id"] for q in prv["subjectives_resolved"]] == ["SUB1"]
    for q in pub["mcqs"]:
        assert set(q) == {"id", "stem", "options", "arrangement"} and [o["id"] for o in q["options"]] == list("ABCD")
        assert len({o["text"] for o in q["options"]}) == 4
    assert set(pub["subjectives"][0]) == {"id", "prompt", "arrangement"}
    for q in prv["mcqs"]:
        assert (q["role"], q["subsection_refs"]) == B.ROLES[q["id"]]
        assert q["proposed_content_refs"]["status"].startswith("LOCAL_MAPPING_PROPOSAL")
    contract = sub(bank, s)["contract"]
    assert (contract["shared_role"], contract["mapped_locked_subsections"]) == B.ROLES["SUB1"]
    assert contract["solo_target"] == "R_to_EA" and contract["transition_id"] == "C4"


# --------------------------------------------------------------------------- MCQs and arrangements
@pytest.mark.parametrize("s", B.SETS)
def test_mcq_keys_are_the_approved_ones_and_the_only_true_options(bank, s):
    pub, prv = bank["sets"][s]["public"]["mcqs"], bank["sets"][s]["private"]["mcqs"]
    for p, q in zip(pub, prv):
        assert q["correct_option_id"] in B.OPTION_IDS
        texts = [o["text"] for o in p["options"]]
        assert q["correct_answer"] == texts["ABCD".index(q["correct_option_id"])]
        recomputed = B.mcq_oracle(p["id"], p["stem"], texts, B._system(p["arrangement"]))
        assert recomputed == q["oracle"] and recomputed["true_options"] == [q["correct_option_id"]]


@pytest.mark.parametrize("s", B.SETS)
def test_arrangements_are_valid_and_consistent(bank, s):
    pub = bank["sets"][s]["public"]
    s1 = pub["mcqs"][0]["arrangement"]
    assert all(q["arrangement"] == s1 for q in pub["mcqs"]) and s1["label"] == "System 1"
    s2 = pub["subjectives"][0]["arrangement"]
    assert s2["label"] == "System 2" and s2 == sub(bank, s)["case"]["system"] and s2["sent_sequence"] != s1["sent_sequence"]
    for a in (s1, s2):
        assert set(a) == B.ARRANGEMENT_KEYS and a["positions"] == list(B.POSITIONS) and list(a["groups"]) == ["G1", "G2", "G3"]
        system = B._system(a)
        assert not O.is_detected(system, [])                      # every group passes as sent


# --------------------------------------------------------------------------- subjective: case, oracle data, prompt
@pytest.mark.parametrize("s", B.SETS)
def test_subjective_case_matches_the_approved_specification(bank, s):
    item = sub(bank, s)
    case, ref = item["case"], item["offline_oracle_reference"]
    c4 = J.build_case(case)
    assert len(case["part1_flips"]) == 2 and case["part1_flips"] == ref["part1"]["flips"]
    assert len(case["fixed_corruption_f"]) == 4 and case["fixed_corruption_f"] == ref["fixed_corruption_f"]["flips"]
    members = case["added_group"]["members"]
    assert case["added_group"] == {"name": "G4", "members": members, "extra_position": "P8"}
    assert len(members) == 3 and members[-1] == "P8" and members == ref["g4"]["members"]
    assert ref["part1"]["failing_groups"] == list(O.failing_groups(c4.system, c4.part1_flips))
    assert len(ref["part1"]["failing_groups"]) == 1
    assert ref["fixed_corruption_f"]["detected_by_g1_g3"] is False and ref["fixed_corruption_f"]["detected_by_g4"] is True
    assert ref["fixed_corruption_f"]["g4_count"] == 1 and ref["g4"]["extra_value"] == 1
    assert ref["counts"] == {"undetected": 15, "odd_size_undetected": 8, "still_undetected_with_g4": 7,
                             "odd_size_detected_by_g4": 4, "smallest_undetected_size": 3}
    prompt = bank["sets"][s]["public"]["subjectives"][0]["prompt"]
    for part in ("Part 1.", "Part 2.", "Part 3.", "Part 4.", "(a)", "(b)"):
        assert part in prompt
    assert f"Part 1. {case['part1_flips'][0]} and {case['part1_flips'][1]} flip;" in prompt


@pytest.mark.parametrize("s", B.SETS)
def test_accepted_constructions_agree_with_the_oracle(bank, s):
    item = sub(bank, s)
    c4 = J.build_case(item["case"])
    ref = item["offline_oracle_reference"]
    for c in ref["accepted_part3_constructions"]:
        assert O.validate_part3(c4.system, c, c4.part1_flips).valid and "P8" not in c
    for c in ref["accepted_part4b_constructions"]:
        r = O.validate_part4b(c4.system, c4.added, c, [])
        assert r.valid and "P8" not in c
    odd = [list(c) for c in O.undetected_corruptions(c4.system) if len(c) % 2]
    assert ref["accepted_part3_constructions"] == odd
    two = ref["score_2_reference"]
    assert two["part3"] != two["part4b"]
    assert O.validate_part3(c4.system, two["part3"], c4.part1_flips).valid
    assert O.validate_part4b(c4.system, c4.added, two["part4b"], [two["part3"]]).valid


def test_sets_are_structurally_parallel(bank):
    shapes = set()
    for s in B.SETS:
        ref = sub(bank, s)["offline_oracle_reference"]
        shapes.add((json.dumps(ref["counts"], sort_keys=True), len(ref["part1"]["failing_groups"]), ref["part1"]["g4_overlap"],
                    len(ref["fixed_corruption_f"]["flips"]), ref["fixed_corruption_f"]["g4_count"]))
        assert set(ref["part1"]["flips"]) <= set(ref["fixed_corruption_f"]["flips"])
    assert len(shapes) == 1


# --------------------------------------------------------------------------- public / private separation
@pytest.mark.parametrize("s", B.SETS)
def test_no_private_data_in_public_fields(bank, s):
    data = bank["sets"][s]
    public = {k: v for k, v in data["public"].items() if k != "notation"}
    assert _leaks(public, "public") is None
    flat = json.dumps(data["public"], ensure_ascii=False)
    for word in ("correct_option_id", "correct_answer", "offline", "accepted_part", "score_2", "rationale", "oracle"):
        assert word not in flat
    # The SUB1 prompt names only the Part 1 pair, G4 and F - never an accepted Part 3 / Part 4(b) answer.
    item = sub(bank, s)
    prompt = data["public"]["subjectives"][0]["prompt"]
    named = [sorted(re.findall(r"P\d", m)) for m in re.findall(r"(?:Part 1\.|flips) ([P\d, and]+?)(?: flip;| and passes)", prompt)]
    assert named == [sorted(item["case"]["part1_flips"]), sorted(item["case"]["fixed_corruption_f"])]
    ref = item["offline_oracle_reference"]
    assert not any(sorted(c) in named for c in ref["accepted_part3_constructions"] + ref["accepted_part4b_constructions"])


@pytest.mark.parametrize("s", B.SETS)
def test_judge_facing_item_carries_no_answers_or_offline_material(bank, s):
    item = sub(bank, s)
    assert J.check_item(item["contract"], item["case"]) == []
    judge_facing = json.dumps({"contract": item["contract"], "case": item["case"]}, ensure_ascii=False)
    assert "accepted_part" not in judge_facing and "score_2_reference" not in judge_facing and "offline" not in judge_facing
    assert set(item["case"]) == {"system", "part1_flips", "added_group", "fixed_corruption_f"}


# --------------------------------------------------------------------------- scoring contract
@pytest.mark.parametrize("s", B.SETS)
def test_scoring_contract_is_the_approved_policy(bank, s):
    contract = sub(bank, s)["contract"]
    assert contract["assessment_mode"] == J.MODE and contract["output_schema"] == J.SCHEMA_NAME
    assert contract["scoring_rule"]["id"] == J.SCORING_RULE_ID and contract["scoring_rule"]["formula"] == J.SCORING_FORMULA
    assert contract["validator_version"] == J.VALIDATOR_VERSION
    assert set(contract["element_scoring_anchors"]) == set(J.ELEMENTS) and set(contract["score_anchor"]) == {"0", "1", "2"}
    policy = contract["hold_policy"]
    element_codes = {h["code"] for h in policy["element_holds"]}
    global_codes = {h["code"] for h in policy["global_holds"]}
    assert element_codes == {J.HOLD_VAGUE, J.HOLD_P1_SLIP, J.HOLD_P1_INCONSISTENT, J.HOLD_SLIP}
    assert global_codes == {J.HOLD_BLANK, J.HOLD_LABELS, J.HOLD_UNMAPPED, J.HOLD_RETRACTION, J.HOLD_SYSTEM, J.HOLD_GRADER,
                            J.HOLD_DISAGREEMENT}
    assert "never 0" in policy["meaning_of_null"]
    for key in ("multiple_examples_rule", "retraction_rule", "contradiction_rule", "slip_definition"):
        assert contract[key].strip()
    assert "exactly one stated count differs" in contract["slip_definition"]


# --------------------------------------------------------------------------- invalid banks are rejected
def _sub1(b, s="A"):
    return b["sets"][s]["private"]["subjectives_resolved"][0]


def _flip_first_bit(seq):
    return ("1" if seq[0] == "0" else "0") + seq[1:]


def _other_key(b, s="A"):
    key = b["sets"][s]["private"]["mcqs"][0]["correct_option_id"]
    return next(k for k in B.OPTION_IDS if k != key)


def _changed_stem(stem):
    """Swap the first position label in the stem for one the stem does not mention."""
    first = re.search(r"\bP[1-7]\b", stem).group(0)
    unused = next(p for p in B.POSITIONS if not re.search(rf"\b{p}\b", stem))
    return stem.replace(first, unused, 1)


def _system1_set_sent(b, s):
    for q in b["sets"][s]["public"]["mcqs"]:
        q["arrangement"]["sent_sequence"] = _flip_first_bit(q["arrangement"]["sent_sequence"])


def _system1_change_g1(b, s):
    for q in b["sets"][s]["public"]["mcqs"]:
        g1 = q["arrangement"]["groups"]["G1"]
        q["arrangement"]["groups"]["G1"] = sorted(set(g1) ^ {"P7"}, key=B.POSITIONS.index)


def _other_pair(item):
    current = sorted(item["case"]["part1_flips"])
    return next(list(c) for c in itertools.combinations(B.POSITIONS, 2) if list(c) != current)


MUTATIONS = {
    "wrong MCQ key": lambda b: b["sets"]["A"]["private"]["mcqs"][0].__setitem__("correct_option_id", _other_key(b)),
    "MCQ stem changed": lambda b: b["sets"]["B"]["public"]["mcqs"][0].__setitem__(
        "stem", _changed_stem(b["sets"]["B"]["public"]["mcqs"][0]["stem"])),
    "System 1 sent bit flipped": lambda b: _system1_set_sent(b, "A"),
    "System 1 group changed": lambda b: _system1_change_g1(b, "C"),
    "arrangement missing": lambda b: b["sets"]["A"]["public"]["mcqs"][1].pop("arrangement"),
    "invented position label": lambda b: b["sets"]["A"]["public"]["mcqs"][1].__setitem__(
        "stem", re.sub(r"Case 1: P[1-7]", "Case 1: P9", b["sets"]["A"]["public"]["mcqs"][1]["stem"], count=1)),
    "case Part 1 differs from prompt": lambda b: _sub1(b)["case"].__setitem__("part1_flips", _other_pair(_sub1(b))),
    "F detected by G1-G3": lambda b: _sub1(b, "B")["case"].__setitem__(                  # any 2-flip set is detected
        "fixed_corruption_f", list(_sub1(b, "B")["case"]["part1_flips"])),
    "G4 without P8": lambda b: _sub1(b, "C")["case"]["added_group"].__setitem__(
        "members", [m for m in _sub1(b, "C")["case"]["added_group"]["members"] if m != "P8"]),
    "case system differs from display": lambda b: _sub1(b)["case"]["system"].__setitem__(
        "sent_sequence", _flip_first_bit(_sub1(b)["case"]["system"]["sent_sequence"])),
    "accepted constructions tampered": lambda b: _sub1(b)["offline_oracle_reference"]["accepted_part3_constructions"].pop(),
    "4(b) list tampered": lambda b: _sub1(b, "B")["offline_oracle_reference"]["accepted_part4b_constructions"].append(["P1"]),
    "score-2 reference reuses Part 3": lambda b: _sub1(b)["offline_oracle_reference"]["score_2_reference"].__setitem__(
        "part4b", list(_sub1(b)["offline_oracle_reference"]["score_2_reference"]["part3"])),
    "score-2 reference uses P8": lambda b: _sub1(b)["offline_oracle_reference"]["score_2_reference"].__setitem__(
        "part4b", list(_sub1(b)["offline_oracle_reference"]["score_2_reference"]["part3"]) + ["P8"]),
    "solo target R_to_E": lambda b: b.__setitem__("solo_target", "R_to_E"),
    "contract solo target": lambda b: _sub1(b)["contract"].__setitem__("solo_target", "R_to_E"),
    "role changed": lambda b: b["sets"]["A"]["private"]["mcqs"][2].__setitem__("role", "something_else"),
    "subsection changed": lambda b: b["sets"]["A"]["private"]["mcqs"][0].__setitem__("subsection_refs", ["C4.2"]),
    "coverage gap dropped": lambda b: b["blueprint"]["coverage_gaps"].pop(),
    "scoring formula changed": lambda b: _sub1(b)["contract"]["scoring_rule"].__setitem__("formula", "points = 2"),
    "offline key in contract": lambda b: _sub1(b)["contract"].__setitem__("offline_notes", "x"),
    "oracle stored wrongly": lambda b: b["sets"]["C"]["private"]["mcqs"][1]["oracle"]["facts"].__setitem__("detected", [True] * 3),
    "prompt part label missing": lambda b: b["sets"]["A"]["public"]["subjectives"][0].__setitem__(
        "prompt", b["sets"]["A"]["public"]["subjectives"][0]["prompt"].replace("Part 3.", "Next,")),
}


@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_invalid_banks_are_rejected(bank, name):
    broken = copy.deepcopy(bank)
    MUTATIONS[name](broken)
    assert broken != bank, name                                                  # the mutation really changed something
    assert B.validate_bank(broken), name


# --------------------------------------------------------------------------- deterministic generation
@needs_builder
def test_builder_is_deterministic_and_reproduces_the_recorded_bank(tmp_path):
    outputs = []
    for i in (1, 2):
        out = tmp_path / f"bank{i}.json"
        result = subprocess.run([sys.executable, str(BUILDER), str(out)], cwd=ROOT, capture_output=True, text=True,
                                env={"PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"})
        assert result.returncode == 0, result.stdout + result.stderr
        outputs.append(out.read_bytes())
    assert outputs[0] == outputs[1]
    assert hashlib.sha256(outputs[0]).hexdigest() == BANK_SHA
