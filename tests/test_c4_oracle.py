"""Offline tests for the C4 V2 mathematical oracle (Stage 1). No database, web, Judge or provider access.

The fixtures below are INVENTED checking systems (X, Y, Z) that appear in no assessment set: tracked tests never carry
the private bank's systems, corruptions or accepted answers. Their expected values were computed independently of the
oracle by exhaustive enumeration, and every count-based result is also cross-checked against the oracle's bitwise
recomputation. The real Set A/B/C cases are read from the private, git-ignored bank at test time by the bank-backed
tests at the end of this file, which are skipped when that bank is not installed.
"""
from __future__ import annotations

import itertools
import json
from pathlib import Path

import pytest

from solo_harness.runtime import c4_oracle as o

P = tuple(f"P{i}" for i in range(1, 8))

SPEC = {
    "X": {
        "s1": ("0100111", {"G1": ["P2", "P4", "P6"], "G2": ["P3", "P5", "P6"], "G3": ["P1", "P2", "P3", "P7"]}),
        "s2": ("1001011", {"G1": ["P1", "P2", "P3", "P4"], "G2": ["P1", "P2", "P5", "P6"], "G3": ["P1", "P3", "P5", "P7"]}),
        "q1": (["P1", "P4"], ("G1", "G3")),
        "q2": [(["P4"], True), (["P1", "P7"], False), (["P1", "P2", "P3", "P5"], True)],
        "q3_g4": ["P1", "P2", "P4", "P8"],
        "q3": [(["P3", "P4", "P6", "P7"], True), (["P1", "P2", "P5", "P6"], False)],
        "part1": (["P1", "P3"], {"G1": 2, "G2": 1, "G3": 2}, ("G2",)),
        "g4": ["P1", "P2", "P8"],
        "f": (["P1", "P3", "P5", "P7"], {"G1": 2, "G2": 2, "G3": 4}, 1),
        "odd": ["P1 P2 P7", "P1 P3 P6", "P1 P4 P5", "P2 P3 P5", "P2 P4 P6", "P3 P4 P7", "P5 P6 P7", "P1 P2 P3 P4 P5 P6 P7"],
        "still": ["P1 P2 P7", "P3 P4 P7", "P5 P6 P7", "P1 P2 P3 P4", "P1 P2 P5 P6", "P3 P4 P5 P6", "P1 P2 P3 P4 P5 P6 P7"],
    },
    "Y": {
        "s1": ("1000110", {"G1": ["P1", "P6", "P7"], "G2": ["P2", "P4", "P7"], "G3": ["P3", "P4", "P5", "P6"]}),
        "s2": ("1000011", {"G1": ["P2", "P3", "P6", "P7"], "G2": ["P1", "P3", "P5", "P7"], "G3": ["P4", "P5", "P6", "P7"]}),
        "q1": (["P1", "P3"], ("G1", "G3")),
        "q2": [(["P4"], True), (["P3", "P5"], False), (["P1", "P2", "P3", "P5"], True)],
        "q3_g4": ["P1", "P2", "P3", "P8"],
        "q3": [(["P1", "P4", "P5", "P7"], True), (["P2", "P3", "P6", "P7"], False)],
        "part1": (["P1", "P3"], {"G1": 1, "G2": 2, "G3": 0}, ("G1",)),
        "g4": ["P1", "P2", "P8"],
        "f": (["P1", "P3", "P4", "P6"], {"G1": 2, "G2": 2, "G3": 2}, 1),
        "odd": ["P1 P2 P3", "P1 P4 P5", "P1 P6 P7", "P2 P4 P6", "P2 P5 P7", "P3 P4 P7", "P3 P5 P6", "P1 P2 P3 P4 P5 P6 P7"],
        "still": ["P1 P2 P3", "P3 P4 P7", "P3 P5 P6", "P1 P2 P4 P7", "P1 P2 P5 P6", "P4 P5 P6 P7", "P1 P2 P3 P4 P5 P6 P7"],
    },
    "Z": {
        "s1": ("1000011", {"G1": ["P4", "P6", "P7"], "G2": ["P1", "P5", "P6"], "G3": ["P1", "P2", "P3", "P7"]}),
        "s2": ("1010010", {"G1": ["P1", "P4", "P6", "P7"], "G2": ["P2", "P4", "P5", "P7"], "G3": ["P3", "P5", "P6", "P7"]}),
        "q1": (["P1", "P7"], ("G1", "G2")),
        "q2": [(["P4"], True), (["P1", "P3", "P4", "P6"], False), (["P1", "P2", "P3", "P5"], True)],
        "q3_g4": ["P1", "P2", "P3", "P8"],
        "q3": [(["P1", "P4", "P5", "P7"], True), (["P1", "P3", "P4", "P6"], False)],
        "part1": (["P1", "P4"], {"G1": 2, "G2": 1, "G3": 0}, ("G2",)),
        "g4": ["P1", "P2", "P8"],
        "f": (["P1", "P4", "P6", "P7"], {"G1": 4, "G2": 2, "G3": 2}, 1),
        "odd": ["P1 P2 P4", "P1 P3 P6", "P1 P5 P7", "P2 P3 P5", "P2 P6 P7", "P3 P4 P7", "P4 P5 P6", "P1 P2 P3 P4 P5 P6 P7"],
        "still": ["P1 P2 P4", "P3 P4 P7", "P4 P5 P6", "P1 P2 P3 P7", "P1 P2 P5 P6", "P3 P5 P6 P7", "P1 P2 P3 P4 P5 P6 P7"],
    },
}
SETS = sorted(SPEC)


def s1(set_id):
    seq, groups = SPEC[set_id]["s1"]
    return o.build_system(P, seq, groups)


def s2(set_id):
    seq, groups = SPEC[set_id]["s2"]
    return o.build_system(P, seq, groups)


def g4(set_id):
    return o.build_added_group(s2(set_id), "G4", SPEC[set_id]["g4"])


def sets_of(words):
    return [tuple(w.split()) for w in words]


def all_flip_sets():
    return [()] + [c for n in range(1, 8) for c in itertools.combinations(P, n)]


# --------------------------------------------------------------------------- systems and added groups
@pytest.mark.parametrize("set_id", SETS)
def test_both_systems_build_and_every_group_passes_as_sent(set_id):
    for system in (s1(set_id), s2(set_id)):
        assert system.positions == P and system.group_names == ("G1", "G2", "G3")
        assert all(o.group_results(system, ()).values()) and all(o.bitwise_group_results(system, ()).values())


@pytest.mark.parametrize("set_id", SETS)
def test_group_memberships_are_exactly_the_specified_ones(set_id):
    for key, system in (("s1", s1(set_id)), ("s2", s2(set_id))):
        assert {n: set(m) for n, m in system.groups} == {n: set(m) for n, m in SPEC[set_id][key][1].items()}


@pytest.mark.parametrize("set_id", SETS)
def test_added_groups_and_p8_make_the_group_pass_as_sent(set_id):
    for system, members in ((s1(set_id), SPEC[set_id]["q3_g4"]), (s2(set_id), SPEC[set_id]["g4"])):
        added = o.build_added_group(system, "G4", members)
        assert added.extra_position == "P8" and added.members == frozenset(members) - {"P8"}
        assert added.extra_value == 1                      # every fixture G4 holds an odd number of 1s among P1-P7
        assert o.added_group_passes(system, added, ()) and o.bitwise_added_group_passes(system, added, ())


# --------------------------------------------------------------------------- MCQ facts (System 1)
@pytest.mark.parametrize("set_id", SETS)
def test_q1_failing_groups(set_id):
    flips, failing = SPEC[set_id]["q1"]
    assert o.failing_groups(s1(set_id), flips) == failing and o.is_detected(s1(set_id), flips)


@pytest.mark.parametrize("set_id", SETS)
def test_q2_case_detection(set_id):
    assert [o.is_detected(s1(set_id), c) for c, _ in SPEC[set_id]["q2"]] == [d for _, d in SPEC[set_id]["q2"]]
    assert not any(len(c) % 2 and not d for c, d in SPEC[set_id]["q2"])      # no odd-size undetected case shown


@pytest.mark.parametrize("set_id", SETS)
def test_q3_added_group_detects_exactly_the_keyed_corruption(set_id):
    system = s1(set_id)
    added = o.build_added_group(system, "G4", SPEC[set_id]["q3_g4"])
    for flips, detected in SPEC[set_id]["q3"]:
        evaluation = o.evaluate_corruption(system, flips, added)
        assert len(flips) == 4 and not evaluation.detected                     # passes G1-G3
        assert evaluation.detected_with_added is detected
        assert evaluation.added_count == (1 if detected else 2)


# --------------------------------------------------------------------------- Q4 facts (System 2)
@pytest.mark.parametrize("set_id", SETS)
def test_part1_counts_and_failing_group(set_id):
    flips, counts, failing = SPEC[set_id]["part1"]
    assert o.group_flip_counts(s2(set_id), flips) == counts
    assert o.failing_groups(s2(set_id), flips) == failing


@pytest.mark.parametrize("set_id", SETS)
def test_fixed_corruption_f_passes_g1_g3_and_fails_g4(set_id):
    flips, counts, in_g4 = SPEC[set_id]["f"]
    evaluation = o.evaluate_corruption(s2(set_id), flips, g4(set_id))
    assert evaluation.counts == counts and evaluation.failing == () and not evaluation.detected
    assert evaluation.added_count == in_g4 and evaluation.added_passes is False and evaluation.detected_with_added
    assert not o.bitwise_added_group_passes(s2(set_id), g4(set_id), flips)


@pytest.mark.parametrize("set_id", SETS)
def test_undetected_structure_matches_the_enumerated_values(set_id):
    system, added = s2(set_id), g4(set_id)
    undetected = o.undetected_corruptions(system)
    assert len(undetected) == 15 and min(map(len, undetected)) == 3
    assert [c for c in undetected if len(c) % 2] == sets_of(SPEC[set_id]["odd"])
    assert list(o.still_undetected_corruptions(system, added)) == sets_of(SPEC[set_id]["still"])
    assert sum(not o.added_group_passes(system, added, c) for c in sets_of(SPEC[set_id]["odd"])) == 4


@pytest.mark.parametrize("set_id", SETS)
def test_count_method_agrees_with_bitwise_simulation_for_every_flip_set(set_id):
    for system, added in ((s1(set_id), o.build_added_group(s1(set_id), "G4", SPEC[set_id]["q3_g4"])),
                          (s2(set_id), g4(set_id))):
        for flips in all_flip_sets():
            assert o.group_results(system, flips) == o.bitwise_group_results(system, flips)
            assert o.added_group_passes(system, added, flips) == o.bitwise_added_group_passes(system, added, flips)


# --------------------------------------------------------------------------- Part 3
@pytest.mark.parametrize("set_id", SETS)
def test_every_accepted_part3_construction_is_valid(set_id):
    part1 = SPEC[set_id]["part1"][0]
    for flips in sets_of(SPEC[set_id]["odd"]):
        result = o.validate_part3(s2(set_id), list(reversed(flips)), part1)    # order never matters
        assert result.valid and result.reasons == () and result.flips == flips


@pytest.mark.parametrize("set_id", SETS)
def test_part3_valid_set_is_exactly_the_odd_undetected_set(set_id):
    part1 = SPEC[set_id]["part1"][0]
    valid = [c for c in o.all_corruptions(s2(set_id)) if o.validate_part3(s2(set_id), c, part1).valid]
    assert valid == sets_of(SPEC[set_id]["odd"])


@pytest.mark.parametrize("set_id", SETS)
def test_part3_rejections_carry_specific_reasons(set_id):
    system, part1 = s2(set_id), SPEC[set_id]["part1"][0]
    even_undetected = sets_of(SPEC[set_id]["still"])[3]                       # a 4-flip undetected corruption
    assert o.validate_part3(system, even_undetected, part1).reasons == (o.EVEN_SIZE,)
    odd_detected = ("P1",)
    assert o.validate_part3(system, odd_detected, part1).reasons == (o.DETECTED_BY_ORIGINAL_GROUPS,)
    same = o.validate_part3(system, list(reversed(part1)), part1)
    assert o.SAME_AS_PART1 in same.reasons and not same.valid
    assert o.validate_part3(system, [], part1).reasons == (o.EMPTY,)
    assert o.validate_part3(system, ["P1", "P1", "P2"], part1).reasons == (o.DUPLICATE_POSITION,)
    assert o.validate_part3(system, ["P1", "P12", "P2"], part1).reasons == (o.INVALID_POSITION,)
    assert o.validate_part3(system, ["P1", "P2", "P8"], part1).reasons == (o.INVALID_POSITION,)   # no P8 before Part 4
    assert o.validate_part3(system, ["P1", 2, "P7"], part1).reasons == (o.INVALID_POSITION,)
    assert o.validate_part3(system, ["p1", "P2", "P7"], part1).reasons == (o.INVALID_POSITION,)  # labels are exact


# --------------------------------------------------------------------------- Part 4(b)
@pytest.mark.parametrize("set_id", SETS)
def test_every_still_undetected_corruption_is_a_valid_part4b(set_id):
    for flips in sets_of(SPEC[set_id]["still"]):
        result = o.validate_part4b(s2(set_id), g4(set_id), flips, [])
        assert result.valid and result.evaluation.added_passes and result.evaluation.added_count % 2 == 0


@pytest.mark.parametrize("set_id", SETS)
def test_part4b_must_differ_from_every_part3_construction(set_id):
    system, added = s2(set_id), g4(set_id)
    odd, still = sets_of(SPEC[set_id]["odd"]), sets_of(SPEC[set_id]["still"])
    for part3 in odd:
        alternatives = [c for c in still if o.validate_part4b(system, added, c, [part3]).valid]
        assert len(alternatives) >= 6 and part3 not in alternatives
        if part3 in still:                                                    # reuse is rejected, nothing else
            assert o.validate_part4b(system, added, list(reversed(part3)), [part3]).reasons == (o.SAME_AS_PART3,)
    reused = still[0]
    several = [odd[1], ["P9", *reused], list(reused)]                         # malformed entries compare on known positions
    assert o.SAME_AS_PART3 in o.validate_part4b(system, added, reused, several).reasons
    assert o.validate_part4b(system, added, reused, [odd[1]] if odd[1] != reused else []).valid


@pytest.mark.parametrize("set_id", SETS)
def test_part4b_rejections_carry_specific_reasons(set_id):
    system, added = s2(set_id), g4(set_id)
    flips_f = SPEC[set_id]["f"][0]
    assert o.validate_part4b(system, added, flips_f, []).reasons == (o.DETECTED_BY_ADDED_GROUP,)
    assert o.validate_part4b(system, added, ["P1"], []).reasons[0] == o.DETECTED_BY_ORIGINAL_GROUPS
    still = list(sets_of(SPEC[set_id]["still"])[0])
    assert o.validate_part4b(system, added, still + ["P8"], []).reasons == (o.CONTAINS_EXTRA_POSITION,)
    assert o.validate_part4b(system, added, [], []).reasons == (o.EMPTY,)
    assert o.validate_part4b(system, added, still + [still[0]], []).reasons == (o.DUPLICATE_POSITION,)
    assert o.validate_part4b(system, added, still + ["P0"], []).reasons == (o.INVALID_POSITION,)


@pytest.mark.parametrize("set_id", SETS)
def test_part4b_added_group_justification_result(set_id):
    system, added = s2(set_id), g4(set_id)
    flips = sets_of(SPEC[set_id]["still"])[3]
    true_count = o.added_group_flip_count(system, added, flips)
    assert o.validate_part4b(system, added, flips, []).added_justification == "not_supplied"
    assert o.validate_part4b(system, added, flips, [], stated_added_count=true_count).added_justification == "consistent"
    wrong = o.validate_part4b(system, added, flips, [], stated_added_count=true_count + 1)
    assert wrong.added_justification == "inconsistent" and wrong.valid           # never changes validity
    assert o.validate_part4b(system, added, flips, [], stated_added_count=True).added_justification == "inconsistent"


# --------------------------------------------------------------------------- input handling and boundaries
def test_flip_input_errors_raise_for_low_level_functions():
    system = s2("X")
    for bad in (["P1", "P1"], ["P12"], ["P8"], [1], ["p1"]):
        with pytest.raises(o.C4OracleError):
            o.group_flip_counts(system, bad)
    with pytest.raises(o.C4OracleError):
        o.added_group_passes(system, g4("X"), ["P1", "P8"])                   # P8 never flips
    with pytest.raises(o.C4OracleError):
        o.evaluate_corruption(system, ["P8"], g4("X"))


def test_empty_corruption_changes_nothing():
    system, added = s2("Y"), g4("Y")
    evaluation = o.evaluate_corruption(system, [], added)
    assert evaluation.counts == {"G1": 0, "G2": 0, "G3": 0} and not evaluation.detected
    assert evaluation.added_count == 0 and evaluation.added_passes and not evaluation.detected_with_added
    assert o.received_bits(system, []) == system.sent


def test_single_flip_is_always_detected_and_parity_of_size_alone_does_not_decide():
    for set_id in SETS:
        system = s2(set_id)
        assert all(o.is_detected(system, [p]) for p in P)
        sizes = {len(c) % 2: set() for c in o.all_corruptions(system)}
        for c in o.all_corruptions(system):
            sizes[len(c) % 2].add(o.is_detected(system, c))
        assert sizes[0] == {True, False} and sizes[1] == {True, False}       # odd and even sets are each both


@pytest.mark.parametrize("bad", [
    lambda: o.build_system(P, "0000111", SPEC["X"]["s1"][1]),                 # sent sequence violates a group
    lambda: o.build_system(P, "010011", SPEC["X"]["s1"][1]),                  # wrong length
    lambda: o.build_system(P, "01001x1", SPEC["X"]["s1"][1]),                 # not 0/1
    lambda: o.build_system(("P1", "P1", *P[2:]), "0100111", SPEC["X"]["s1"][1]),
    lambda: o.build_system(P, "0100111", {"G1": ["P1", "P9"]}),
    lambda: o.build_system(P, "0100111", {"G1": ["P1", "P1"]}),
    lambda: o.build_system(P, "0100111", {}),
])
def test_invalid_system_definitions_raise(bad):
    with pytest.raises(o.C4OracleError):
        bad()


@pytest.mark.parametrize("members", [["P1", "P2"], ["P1", "P2", "P8", "P8"], ["P8"], ["P1", "P9", "P8"]])
def test_invalid_added_groups_raise(members):
    with pytest.raises(o.C4OracleError):
        o.build_added_group(s2("X"), "G4", members)


def test_added_group_name_and_extra_position_rules():
    with pytest.raises(o.C4OracleError):
        o.build_added_group(s2("X"), "G1", ["P1", "P2", "P8"])                # name clash
    with pytest.raises(o.C4OracleError):
        o.build_added_group(s2("X"), "G4", ["P1", "P2"], extra_position="P2")  # extra must be new


def test_compare_stated_counts():
    true = {"G1": 2, "G2": 3, "G3": 2}
    result = o.compare_stated_counts(true, {"G1": 2, "G2": 2, "G3": None})
    assert result.mismatched == ("G2",) and result.unstated == ("G3",)
    assert o.compare_stated_counts(true, {"G1": True, "G2": 3, "G3": 2}).mismatched == ("G1",)
    assert o.compare_stated_counts(true, true).mismatched == () == o.compare_stated_counts(true, true).unstated


def test_results_are_deterministic_and_order_independent():
    system, added = s2("Z"), g4("Z")
    flips = ["P7", "P4", "P1", "P6"]
    first = o.evaluate_corruption(system, flips, added)
    for permutation in itertools.permutations(flips):
        assert o.evaluate_corruption(system, permutation, added) == first
    assert o.all_corruptions(system) == o.all_corruptions(system)
    assert o.validate_part4b(system, added, sets_of(SPEC["Z"]["still"])[4], [["P1", "P3", "P6"]]) == \
        o.validate_part4b(system, added, sets_of(SPEC["Z"]["still"])[4], [["P6", "P3", "P1"]])


# --------------------------------------------------------------------------- real Set A/B/C cases (private bank)
# The C3 convention: real assessment cases are read from the private, git-ignored bank at test time and are never
# written into a tracked file. Every stored fact is recomputed with the oracle (count method and bitwise simulation).
ROOT = Path(__file__).resolve().parents[1]
BANK_FILE = ROOT / "local-artifacts" / "c4_content_development" / "v2_0" / \
    "EKAGRAAI_C4_ASSESSMENT_BANK_A_B_C_V2.0_3MCQ_1SUB_REVIEW_CANDIDATE.json"
needs_bank = pytest.mark.skipif(not BANK_FILE.is_file(), reason="private C4 V2.0 bank is not installed")
BANK_SETS = ("A", "B", "C")


@pytest.fixture(scope="module")
def real_bank():
    return json.loads(BANK_FILE.read_text(encoding="utf-8"))


def _real(bank, set_id):
    item = bank["sets"][set_id]["private"]["subjectives_resolved"][0]
    case, ref = item["case"], item["offline_oracle_reference"]
    sys_def = case["system"]
    system = o.build_system(sys_def["positions"], sys_def["sent_sequence"], sys_def["groups"])
    added = o.build_added_group(system, case["added_group"]["name"], case["added_group"]["members"],
                                case["added_group"]["extra_position"])
    mcq_arr = bank["sets"][set_id]["public"]["mcqs"][0]["arrangement"]
    system1 = o.build_system(mcq_arr["positions"], mcq_arr["sent_sequence"], mcq_arr["groups"])
    return case, ref, system, added, system1


@needs_bank
@pytest.mark.parametrize("set_id", BANK_SETS)
def test_real_part1_f_and_g4_facts_agree_with_the_oracle(real_bank, set_id):
    case, ref, system, added, _ = _real(real_bank, set_id)
    part1 = case["part1_flips"]
    assert o.group_flip_counts(system, part1) == ref["part1"]["group_counts"]
    assert list(o.failing_groups(system, part1)) == ref["part1"]["failing_groups"] and len(ref["part1"]["failing_groups"]) == 1
    evaluation = o.evaluate_corruption(system, case["fixed_corruption_f"], added)
    assert evaluation.counts == ref["fixed_corruption_f"]["group_counts"] and not evaluation.detected
    assert evaluation.added_count == ref["fixed_corruption_f"]["g4_count"] == 1 and evaluation.detected_with_added
    assert not o.bitwise_added_group_passes(system, added, case["fixed_corruption_f"])
    assert added.extra_position == "P8" and added.extra_value == ref["g4"]["extra_value"] == 1
    assert o.added_group_passes(system, added, ()) and o.bitwise_added_group_passes(system, added, ())


@needs_bank
@pytest.mark.parametrize("set_id", BANK_SETS)
def test_real_undetected_structure_and_accepted_constructions_agree_with_the_oracle(real_bank, set_id):
    case, ref, system, added, _ = _real(real_bank, set_id)
    undetected = o.undetected_corruptions(system)
    odd = [c for c in undetected if len(c) % 2]
    still = list(o.still_undetected_corruptions(system, added))
    assert len(undetected) == 15 and min(map(len, undetected)) == 3 and len(odd) == 8 and len(still) == 7
    assert [list(c) for c in odd] == ref["accepted_part3_constructions"]
    assert [list(c) for c in still] == ref["accepted_part4b_constructions"]
    assert sum(not o.added_group_passes(system, added, c) for c in odd) == 4
    valid3 = [c for c in o.all_corruptions(system) if o.validate_part3(system, c, case["part1_flips"]).valid]
    assert valid3 == odd
    assert all(o.validate_part4b(system, added, c, []).valid for c in still)


@needs_bank
@pytest.mark.parametrize("set_id", BANK_SETS)
def test_real_systems_count_method_agrees_with_bitwise_simulation(real_bank, set_id):
    _, _, system, added, system1 = _real(real_bank, set_id)
    for sys_obj in (system, system1):
        assert all(o.group_results(sys_obj, ()).values())
        for flips in all_flip_sets():
            assert o.group_results(sys_obj, flips) == o.bitwise_group_results(sys_obj, flips)
    for flips in all_flip_sets():
        assert o.added_group_passes(system, added, flips) == o.bitwise_added_group_passes(system, added, flips)
