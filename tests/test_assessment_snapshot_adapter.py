"""Phase 3.1: backward-compatible assessment snapshot adapter (standalone, no DB)."""
import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from solo_harness.runtime.assessment_persistence import public_projection
from solo_harness.runtime.assessment_snapshot import (
    FIXED_1, FIXED_2, NATIVE_1, V04_NATIVE_2, PRIVATE_KEYS, SnapshotValidationError,
    UnknownSchemaVersionError, normalize_snapshot,
)
from solo_harness.runtime.fixed_assessment import construct_fixed_assessment
from solo_harness.studies.scientific_v051 import load_scientific_v051
from solo_harness.studies.v051_native_compiler import compile_v051

ROOT = Path(__file__).resolve().parents[1]
_COMPILED = None


def _compiled():
    global _COMPILED
    if _COMPILED is None:
        _COMPILED = compile_v051(load_scientific_v051(ROOT / "studies/networks_error_detection_parity_f1/v0.5"))
    return _COMPILED


def real(section, set_id="A"):
    form = next(f for f in _compiled().assessment_families[section]["forms"] if f["fixed_bank_set_id"] == set_id)
    package = construct_fixed_assessment(_compiled(), form)
    return package["public"], package["private"]


def opts(n=4):
    return [{"id": chr(65 + i), "text": f"option {i}"} for i in range(n)]


V04_ANCHOR = {"zero": "none", "one": "partial", "two": "full"}   # v0.4 YAML blueprint item keys
CONTRACT = {"id": "S", "type": "SUBJECTIVE", "score_anchor": {"0": "none", "1": "partial", "2": "full"}}


def legacy_fixed1(n_mcq=3):
    pub = {"mcqs": [{"id": f"MCQ{i}", "stem": f"stem {i}", "options": opts()} for i in range(1, n_mcq + 1)],
           "subjective": {"id": "SUB1", "prompt": "explain"}}
    prv = {"mcqs": [{"id": f"MCQ{i}", "correct_option_id": "B", "role": "r", "subsection_refs": ["x"],
                     "oracle": {"k": 1}} for i in range(1, n_mcq + 1)],
           "subjective_resolved": {"contract": deepcopy(CONTRACT), "case": {"oracle": {"a": 1}}}}
    return pub, prv


def legacy_native1():
    pub, _ = legacy_fixed1()
    prv = {"mcqs": [{"id": f"MCQ{i}", "correct_option_id": "C", "contract": {"id": "m"}, "verified_case": {"v": 1}}
                    for i in range(1, 4)],
           "subjective_resolved": {"contract": deepcopy(CONTRACT), "case": {"c": 1}}}
    return pub, prv


def legacy_v04():
    pub, _ = legacy_fixed1()
    pub["instructions"] = "Answer all four questions."
    prv = {"mcqs": [{"id": f"MCQ{i}", "correct_option_id": "D", "slot_id": f"s{i}", "instance_id": "i",
                     "oracle": {"o": 1}} for i in range(1, 4)],
           "subjective_resolved": {"slot": {"type": "SUBJECTIVE", "id": "s", "score_anchor": deepcopy(V04_ANCHOR)}, "case": {"public": {}, "oracle": {}}},
           "assessment_call_audit": [{"id": "MCQ1", "writer_call_id": "w"}, {"id": "SUB1", "writer_call_id": "w"}]}
    return pub, prv


def new_format(n_mcq=6, n_sub=2):
    pq, vq = [], []
    for i in range(1, n_mcq + 1):
        pq.append({"id": f"M{i}", "order": i, "type": "MCQ", "stem": f"stem {i}", "options": opts()})
        vq.append({"id": f"M{i}", "order": i, "type": "MCQ", "correct_option_id": "A",
                   "solo": {"level": "unistructural"}})
    for j in range(1, n_sub + 1):
        o = n_mcq + j
        pq.append({"id": f"S{j}", "order": o, "type": "SUBJECTIVE", "prompt": f"explain {j}"})
        vq.append({"id": f"S{j}", "order": o, "type": "SUBJECTIVE",
                   "resolved": {"contract": deepcopy(CONTRACT), "case": {"oracle": {}}}})
    return {"questions": pq}, {"questions": vq}


def err(pub, prv, version, code):
    with pytest.raises(SnapshotValidationError) as info:
        normalize_snapshot(pub, prv, version)
    assert info.value.code == code, info.value.code
    return info.value


# 1. v051.fixed.1 (synthetic and real frozen output for every section)
def test_fixed1_synthetic():
    snap = normalize_snapshot(*legacy_fixed1(), FIXED_1)
    assert snap.legacy and not snap.legacy_unversioned and snap.format == FIXED_1
    assert [q.id for q in snap.questions] == ["MCQ1", "MCQ2", "MCQ3", "SUB1"]
    assert [q.order for q in snap.questions] == [1, 2, 3, 4]
    assert snap.questions[0].answer_key == "B" and snap.subjectives[0].rubric["score_anchor"]["2"] == "full"


@pytest.mark.parametrize("section", ["C1", "C2", "C3", "C4"])
@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_real_frozen_output_normalizes_in_both_modes(section, set_id):
    pub, prv = real(section, set_id)
    for version in (FIXED_1, None):
        snap = normalize_snapshot(pub, prv, version)
        assert len(snap.mcqs) == 3 and len(snap.subjectives) == 1
        assert snap.legacy_unversioned is (version is None)
        for q, key in zip(snap.mcqs, prv["mcqs"]):
            assert q.answer_key == key["correct_option_id"]


# 2/3. other legacy formats
def test_native1():
    snap = normalize_snapshot(*legacy_native1(), NATIVE_1)
    assert snap.format == NATIVE_1 and len(snap.mcqs) == 3 and snap.mcqs[0].answer_key == "C"


def test_v04_native2_keeps_audit_private():
    pub, prv = legacy_v04()
    snap = normalize_snapshot(pub, prv, V04_NATIVE_2)
    assert snap.public_extras["instructions"] == "Answer all four questions."
    assert snap.private_extras["assessment_call_audit"][0]["writer_call_id"] == "w"
    assert "assessment_call_audit" not in snap.public_projection()
    assert "writer_call_id" not in json.dumps(snap.public_projection())
    assert snap.subjectives[0].rubric["type"] == "SUBJECTIVE"


# 4/5/6. new format, multiple MCQs and subjectives, no fixed counts
@pytest.mark.parametrize("n_mcq,n_sub", [(6, 2), (4, 1), (3, 1), (1, 3), (12, 5)])
def test_fixed2_arbitrary_counts(n_mcq, n_sub):
    snap = normalize_snapshot(*new_format(n_mcq, n_sub), FIXED_2, {"bank_version": "b1"})
    assert not snap.legacy and snap.format == FIXED_2 and snap.bank_version == "b1"
    assert len(snap.mcqs) == n_mcq and len(snap.subjectives) == n_sub
    assert [q.order for q in snap.questions] == sorted(q.order for q in snap.questions)
    assert snap.mcqs[0].solo["level"] == "unistructural"
    assert snap.public_projection()["questions"][0]["id"] == "M1"


def test_fixed2_orders_by_order_not_list_position():
    pub, prv = new_format(2, 1)
    pub["questions"].reverse(); prv["questions"].reverse()
    assert [q.id for q in normalize_snapshot(pub, prv, FIXED_2).questions] == ["M1", "M2", "S1"]


# 7/8. NULL version
def test_null_version_accepts_each_strict_legacy_shape():
    for build, fmt in ((legacy_fixed1, FIXED_1), (legacy_native1, NATIVE_1), (legacy_v04, V04_NATIVE_2)):
        snap = normalize_snapshot(*build(), None)
        assert snap.legacy_unversioned and snap.format == fmt and snap.schema_version is None


def test_null_version_rejects_new_format_and_loose_shapes():
    err(*new_format(), None, "unversioned_snapshot_not_recognized")
    pub, prv = legacy_fixed1(); prv["mcqs"][0]["extra"] = 1
    err(pub, prv, None, "unversioned_snapshot_not_recognized")
    pub, prv = legacy_fixed1(); pub["surprise"] = 1
    err(pub, prv, None, "unversioned_snapshot_not_recognized")
    pub, prv = legacy_fixed1(); pub["subjective"]["id"] = "OTHER"
    err(pub, prv, None, "unversioned_snapshot_not_recognized")
    err({"mcqs": []}, {"mcqs": []}, None, "unversioned_snapshot_not_recognized")


# 9. unknown versions
@pytest.mark.parametrize("version", ["v051.fixed.3", "", "V051.FIXED.1", "v0.5", 5])
def test_unknown_version_rejected(version):
    with pytest.raises(UnknownSchemaVersionError):
        normalize_snapshot(*legacy_fixed1(), version)


# 10/11. missing / malformed snapshots
def test_missing_or_malformed_snapshots():
    pub, prv = legacy_fixed1()
    err(None, prv, FIXED_1, "missing_public_snapshot")
    err(pub, None, FIXED_1, "missing_private_snapshot")
    err({}, prv, FIXED_1, "missing_public_snapshot")
    err([], prv, FIXED_1, "malformed_public_snapshot")
    err(pub, "x", FIXED_1, "malformed_private_snapshot")
    bad = deepcopy(pub); del bad["subjective"]
    err(bad, prv, FIXED_1, "missing_public_field")
    bad = deepcopy(prv); del bad["subjective_resolved"]
    err(pub, bad, FIXED_1, "missing_private_field")
    bad = deepcopy(prv); bad["mcqs"] = []
    err(pub, bad, FIXED_1, "malformed_mcqs")
    bad = deepcopy(pub); bad["mcqs"][0]["stem"] = " "
    err(bad, prv, FIXED_1, "missing_stem")
    bad = deepcopy(pub); bad["subjective"]["prompt"] = ""
    err(bad, prv, FIXED_1, "missing_prompt")
    bad = deepcopy(prv); bad["assessment_call_audit"] = "x"
    normalize_snapshot(pub, bad, FIXED_1)  # extras tolerated for explicit versions
    pub4, prv4 = legacy_v04(); prv4["assessment_call_audit"] = "x"
    err(pub4, prv4, V04_NATIVE_2, "malformed_audit")


# 12/13/14. ids and types
def test_duplicate_ids():
    pub, prv = legacy_fixed1(); pub["mcqs"][1]["id"] = "MCQ1"
    err(pub, prv, FIXED_1, "duplicate_question_id")
    pub, prv = legacy_fixed1(); pub["subjective"]["id"] = "MCQ1"
    err(pub, prv, FIXED_1, "duplicate_question_id")
    pub, prv = new_format(); pub["questions"][1]["id"] = "M1"
    err(pub, prv, FIXED_2, "duplicate_question_id")
    pub, prv = new_format(); prv["questions"][1]["id"] = "M1"
    err(pub, prv, FIXED_2, "duplicate_question_id")
    pub, prv = new_format(); prv["questions"][1]["order"] = 1
    err(pub, prv, FIXED_2, "duplicate_order")


def test_public_private_id_mismatch():
    pub, prv = legacy_fixed1(); prv["mcqs"][0]["id"] = "ZZZ"
    err(pub, prv, FIXED_1, "question_id_mismatch")
    pub, prv = new_format(); prv["questions"][0]["id"] = "ZZZ"
    err(pub, prv, FIXED_2, "question_id_mismatch")


def test_question_type_and_order_mismatch():
    pub, prv = new_format(); prv["questions"][0]["type"] = "SUBJECTIVE"
    err(pub, prv, FIXED_2, "question_type_mismatch")
    pub, prv = new_format(); pub["questions"][0]["type"] = "ESSAY"
    err(pub, prv, FIXED_2, "invalid_question_type")
    pub, prv = new_format(); prv["questions"][0]["order"] = 99
    err(pub, prv, FIXED_2, "question_order_mismatch")


# 15/16. grading material
def test_missing_mcq_answer_key():
    pub, prv = legacy_fixed1(); del prv["mcqs"][0]["correct_option_id"]
    err(pub, prv, FIXED_1, "missing_answer_key")
    pub, prv = legacy_fixed1(); prv["mcqs"][0]["correct_option_id"] = "Z"
    err(pub, prv, FIXED_1, "missing_answer_key")
    pub, prv = new_format(); del prv["questions"][0]["correct_option_id"]
    err(pub, prv, FIXED_2, "missing_answer_key")


def test_missing_subjective_rubric_or_anchor():
    pub, prv = legacy_fixed1(); del prv["subjective_resolved"]["contract"]
    err(pub, prv, FIXED_1, "missing_subjective_rubric")
    pub, prv = legacy_fixed1(); del prv["subjective_resolved"]["contract"]["score_anchor"]
    err(pub, prv, FIXED_1, "missing_score_anchor")
    pub, prv = legacy_fixed1(); prv["subjective_resolved"]["contract"]["score_anchor"]["1"] = " "
    err(pub, prv, FIXED_1, "missing_score_anchor")
    pub, prv = legacy_fixed1(); del prv["subjective_resolved"]["case"]
    err(pub, prv, FIXED_1, "missing_subjective_case")
    pub, prv = new_format(); del prv["questions"][-1]["resolved"]["contract"]["score_anchor"]
    err(pub, prv, FIXED_2, "missing_score_anchor")
    pub, prv = new_format(); del prv["questions"][-1]["resolved"]
    err(pub, prv, FIXED_2, "missing_subjective_rubric")
    pub, prv = legacy_v04(); del prv["subjective_resolved"]["slot"]
    err(pub, prv, V04_NATIVE_2, "missing_subjective_rubric")


# 17. options / 18. order
@pytest.mark.parametrize("bad", [None, [], [{"id": "A", "text": "x"}], [{"id": "A"}, {"id": "B", "text": "y"}],
                                 [{"id": "A", "text": "x"}, {"id": "A", "text": "y"}], "AB"])
def test_malformed_options(bad):
    pub, prv = legacy_fixed1(); pub["mcqs"][0]["options"] = bad
    with pytest.raises(SnapshotValidationError):
        normalize_snapshot(pub, prv, FIXED_1)
    pub, prv = new_format(); pub["questions"][0]["options"] = bad
    with pytest.raises(SnapshotValidationError):
        normalize_snapshot(pub, prv, FIXED_2)


@pytest.mark.parametrize("bad", [None, 0, -1, "1", 1.5, True])
def test_missing_or_invalid_order(bad):
    pub, prv = new_format()
    pub["questions"][0]["order"] = bad
    err(pub, prv, FIXED_2, "invalid_order")
    pub, prv = new_format(); del prv["questions"][0]["order"]
    err(pub, prv, FIXED_2, "invalid_order")


# 19. determinism, 20. immutability
def test_deterministic_regardless_of_dict_key_order():
    pub, prv = new_format()
    reordered = ({"questions": [dict(reversed(list(q.items()))) for q in reversed(pub["questions"])]},
                 {"questions": [dict(reversed(list(q.items()))) for q in prv["questions"]]})
    assert normalize_snapshot(pub, prv, FIXED_2) == normalize_snapshot(*reordered, FIXED_2)
    a = real("C2")
    assert normalize_snapshot(*a, FIXED_1) == normalize_snapshot(*a, FIXED_1)
    assert normalize_snapshot(*a, FIXED_1).public_projection() == normalize_snapshot(*a, None).public_projection()


def test_inputs_not_mutated_and_result_immutable():
    for pub, prv, version in (*[(*b(), v) for b, v in ((legacy_fixed1, FIXED_1), (legacy_v04, V04_NATIVE_2))],
                              (*new_format(), FIXED_2), (*real("C4"), FIXED_1)):
        before = deepcopy((pub, prv))
        snap = normalize_snapshot(pub, prv, version)
        assert (pub, prv) == before
        q = snap.questions[0]
        with pytest.raises(TypeError):
            q.public["id"] = "x"
        with pytest.raises(TypeError):
            q.private["correct_option_id"] = "Z"
        with pytest.raises((TypeError, AttributeError)):
            q.public["options"][0]["id"] = "Z"
        with pytest.raises(AttributeError):
            snap.questions = ()
        snap.public_projection()["mcqs" if snap.legacy else "questions"].clear()
        assert len(snap.questions) > 1  # projection is a copy
        assert (pub, prv) == before


# 21. recursive leakage prevention
@pytest.mark.parametrize("key", sorted(PRIVATE_KEYS))
def test_private_key_anywhere_in_public_rejected_recursively(key):
    pub, prv = legacy_fixed1(); pub["mcqs"][0]["options"][1][key] = "x"
    err(pub, prv, FIXED_1, "private_field_in_public")
    pub, prv = legacy_fixed1(); pub["subjective"]["deep"] = [{"a": {key.upper(): 1}}]
    err(pub, prv, FIXED_1, "private_field_in_public")
    pub, prv = new_format(); pub["questions"][-1]["nested"] = {"x": [{key: 1}]}
    err(pub, prv, FIXED_2, "private_field_in_public")
    pub, prv = new_format(); pub["extra"] = {"n": [{key: 1}]}
    err(pub, prv, FIXED_2, "private_field_in_public")


def test_ordinary_text_containing_private_words_is_not_flagged():
    pub, prv = new_format()
    pub["questions"][0]["stem"] = "Which correct_option_id oracle contract score_anchor case is right?"
    normalize_snapshot(pub, prv, FIXED_2)


def test_public_projection_never_contains_private_data_and_errors_do_not_echo_values():
    for pub, prv, version in ((*legacy_v04(), V04_NATIVE_2), (*new_format(), FIXED_2), (*real("C1"), FIXED_1)):
        snap = normalize_snapshot(pub, prv, version)
        text = json.dumps(snap.public_projection())
        for key in PRIVATE_KEYS:
            assert f'"{key}"' not in text
        assert "oracle" not in repr(snap) and "score_anchor" not in repr(snap)
    pub, prv = legacy_fixed1(); prv["subjective_resolved"]["contract"]["score_anchor"]["0"] = ""
    e = err(pub, prv, FIXED_1, "missing_score_anchor")
    assert "partial" not in str(e) and "full" not in str(e)


# 22. compatibility with existing public_projection
@pytest.mark.parametrize("section", ["C1", "C2", "C3", "C4"])
def test_legacy_public_projection_equals_existing_behavior(section):
    pub, prv = real(section)
    item = SimpleNamespace(frozen_public_snapshot=pub, frozen_private_snapshot=prv)
    existing = public_projection(item)
    assert normalize_snapshot(pub, prv, FIXED_1).public_projection() == existing
    assert normalize_snapshot(pub, prv, None).public_projection() == existing
    for build, version in ((legacy_native1, NATIVE_1), (legacy_v04, V04_NATIVE_2)):
        pub, prv = build()
        assert normalize_snapshot(pub, prv, version).public_projection() == pub


# =========================================================================== Phase 3.1.1 hardening
import copy
import pickle

import solo_harness.runtime.assessment_snapshot as snapmod
from solo_harness.runtime.assessment_snapshot import ANCHOR_LEVELS, MAX_NESTING_DEPTH, V04_ANCHOR_LEVELS


def fixed2_from_real(section, set_id="A"):
    """Build a v051.fixed.2 pair from real frozen bank output (real grid/arrangement/notation)."""
    pub, prv = real(section, set_id)
    pq, vq = [], []
    for i, (m, k) in enumerate(zip(pub["mcqs"], prv["mcqs"]), start=1):
        pq.append({**deepcopy(m), "order": i, "type": "MCQ"})
        vq.append({**deepcopy(k), "order": i, "type": "MCQ"})
    n = len(pq) + 1
    pq.append({**deepcopy(pub["subjective"]), "order": n, "type": "SUBJECTIVE"})
    vq.append({"id": pub["subjective"]["id"], "order": n, "type": "SUBJECTIVE",
               "resolved": deepcopy(prv["subjective_resolved"])})
    out = {"questions": pq}
    if "notation" in pub:
        out["notation"] = pub["notation"]
    return out, {"questions": vq}


# ---- H1: strict public allowlist (v051.fixed.2 only)
@pytest.mark.parametrize("section", ["C1", "C2", "C3", "C4"])
def test_fixed2_allowlist_accepts_every_real_visual_contract(section):
    snap = normalize_snapshot(*fixed2_from_real(section), FIXED_2)
    assert len(snap.mcqs) == 3 and len(snap.subjectives) == 1
    assert snap.public_projection()["questions"][0]["id"] == "MCQ1"


@pytest.mark.parametrize("field", ["answer", "correct_answer", "is_correct", "explanation", "oracle", "contract",
                                   "case", "score_anchor", "rubric", "role", "audit", "hint", "anything_else"])
def test_unknown_public_mcq_field_rejected(field):
    pub, prv = new_format(); pub["questions"][0][field] = "x"
    with pytest.raises(SnapshotValidationError) as e:
        normalize_snapshot(pub, prv, FIXED_2)
    assert e.value.code in ("undeclared_public_field", "private_field_in_public")


@pytest.mark.parametrize("field", ["answer", "explanation", "role", "hint", "stem", "options"])
def test_unknown_public_subjective_field_rejected(field):
    pub, prv = new_format(); pub["questions"][-1][field] = "x"
    err(pub, prv, FIXED_2, "undeclared_public_field")


def test_unknown_option_field_rejected_with_nested_path():
    pub, prv = new_format(); pub["questions"][0]["options"][1]["is_correct"] = True
    assert err(pub, prv, FIXED_2, "undeclared_public_field").path.endswith(".options[1].is_correct")


def test_unknown_field_rejected_at_every_nested_level():
    for mutate in (lambda p: p.update(extra=1),                                       # top level
                   lambda p: p["questions"][0].update(extra=1),                       # question
                   lambda p: p["questions"][0]["options"][0].update(extra=1),         # option
                   lambda p: p["questions"][-1].update(extra=1),                      # subjective
                   lambda p: p["questions"][0].update(arrangement={**ARR, "extra": 1}),    # arrangement
                   lambda p: p["questions"][-1].update(arrangement={**ARR, "extra": 1})):
        pub, prv = new_format(); mutate(pub)
        with pytest.raises(SnapshotValidationError):
            normalize_snapshot(pub, prv, FIXED_2)


ARR = {"label": "L", "positions": ["P1", "P2"], "sent_sequence": "01", "groups": {"G1": ["P1"], "G2": ["P2"]}}


def test_valid_visual_fields_accepted_and_malformed_ones_rejected():
    pub, prv = new_format(); pub["questions"][0]["grid"] = ["0101", "1100"]; pub["questions"][0]["arrangement"] = ARR
    pub["questions"][-1]["arrangement"] = ARR; pub["notation"] = "bits"
    normalize_snapshot(pub, prv, FIXED_2)
    for mutate, code in ((lambda p: p["questions"][0].update(grid=[]), "malformed_grid"),
                         (lambda p: p["questions"][0].update(grid=["ok", 5]), "malformed_grid"),
                         (lambda p: p["questions"][0].update(arrangement={**ARR, "sent_sequence": "0"}), "malformed_arrangement"),
                         (lambda p: p["questions"][0].update(arrangement={**ARR, "groups": {}}), "malformed_arrangement"),
                         (lambda p: p["questions"][0].update(arrangement="x"), "malformed_arrangement"),
                         (lambda p: p.update(notation=""), "malformed_notation"),
                         (lambda p: p["questions"][-1].update(grid=["0"]), "undeclared_public_field")):
        pub, prv = new_format(); mutate(pub)
        err(pub, prv, FIXED_2, code)


def test_denylist_is_still_applied_first_and_legacy_is_not_subject_to_fixed2_allowlist():
    pub, prv = new_format(); pub["questions"][0]["correct_option_id"] = "A"
    err(pub, prv, FIXED_2, "private_field_in_public")
    pub, prv = legacy_fixed1(); pub["mcqs"][0]["hint"] = "tolerated in explicit legacy mode"   # unchanged behaviour
    normalize_snapshot(pub, prv, FIXED_1)


# ---- H2: score anchors
@pytest.mark.parametrize("version,build", [(FIXED_1, legacy_fixed1), (NATIVE_1, legacy_native1)])
def test_anchor_exact_levels_legacy_contract_formats(version, build):
    cases = [(lambda a: a.pop("1"), "invalid_score_anchor_levels"),
             (lambda a: a.update({"3": "x"}), "invalid_score_anchor_levels"),
             (lambda a: a.update({"1": ""}), "missing_score_anchor"),
             (lambda a: a.update({"2": 5}), "missing_score_anchor"),
             (lambda a: a.clear(), "missing_score_anchor")]
    if version == FIXED_1:   # word keys are rejected for fixed.1; v051.native.1 accepts them (Phase 3.1.2)
        cases.insert(2, (lambda a: (a.clear(), a.update(zero="a", one="b", two="c")), "invalid_score_anchor_levels"))
    for mutate, code in cases:
        pub, prv = build(); mutate(prv["subjective_resolved"]["contract"]["score_anchor"])
        err(pub, prv, version, code)
    pub, prv = build(); prv["subjective_resolved"]["contract"]["score_anchor"] = None
    err(pub, prv, version, "missing_score_anchor")


def test_anchor_exact_levels_fixed2():
    assert ANCHOR_LEVELS == {"0", "1", "2"}
    for mutate, code in ((lambda a: a.pop("0"), "invalid_score_anchor_levels"),
                         (lambda a: a.update({"extra": "x"}), "invalid_score_anchor_levels"),
                         (lambda a: a.update({"2": "  "}), "missing_score_anchor")):
        pub, prv = new_format(); mutate(prv["questions"][-1]["resolved"]["contract"]["score_anchor"])
        err(pub, prv, FIXED_2, code)


def test_v04_requires_verified_named_anchor_levels():
    """Source evidence: v0.4/v0.5 YAML SUBJECTIVE items all carry score_anchor {zero, one, two}."""
    import yaml
    for version in ("v0.4", "v0.5"):
        path = ROOT / f"studies/networks_error_detection_parity_f1/{version}/08_SCIENTIFIC_YAML/assessment_families.yaml"
        items = [i for b in yaml.safe_load(path.read_text())["blueprints"] for i in b["items"] if i["type"] == "SUBJECTIVE"]
        assert len(items) == 16 and all(set(i["score_anchor"]) == V04_ANCHOR_LEVELS for i in items)
    normalize_snapshot(*legacy_v04(), V04_NATIVE_2)
    for mutate, code in ((lambda s: s.pop("score_anchor"), "missing_score_anchor"),
                         (lambda s: s["score_anchor"].pop("one"), "invalid_score_anchor_levels"),
                         (lambda s: s["score_anchor"].update(three="x"), "invalid_score_anchor_levels"),
                         (lambda s: s.update(score_anchor={"0": "a", "1": "b", "2": "c"}), "invalid_score_anchor_levels"),
                         (lambda s: s["score_anchor"].update(two=""), "missing_score_anchor"),
                         (lambda s: s.update(type="MCQ"), "missing_subjective_rubric")):
        pub, prv = legacy_v04(); mutate(prv["subjective_resolved"]["slot"])
        err(pub, prv, V04_NATIVE_2, code)
    pub, prv = legacy_v04(); prv["subjective_resolved"]["slot"].pop("score_anchor")
    err(pub, prv, None, "unversioned_snapshot_not_recognized")


# ---- M1: thaw
def test_thaw_returns_independent_mutable_complete_copy():
    pub, prv = new_format(2, 1)
    snap = normalize_snapshot(pub, prv, FIXED_2, {"bank_version": "b9", "note": {"k": [1]}})
    data = snap.thaw()
    assert data["format"] == FIXED_2 and data["bank_version"] == "b9" and len(data["questions"]) == 3
    assert data["questions"][0]["private"]["correct_option_id"] == "A"              # includes private data
    assert data["questions"][2]["private"]["contract"]["score_anchor"]["2"] == "full"
    assert data["questions"][0]["solo"] == {"level": "unistructural"}
    assert type(data["questions"][0]["public"]) is dict and type(data["questions"][0]["public"]["options"]) is list
    data["questions"][0]["public"]["options"][0]["text"] = "CHANGED"
    data["questions"][2]["private"]["contract"]["score_anchor"]["2"] = "CHANGED"
    data["metadata"]["note"]["k"].append(2)
    data["questions"][0]["private"]["correct_option_id"] = "Z"
    assert snap.questions[0].public["options"][0]["text"] == "option 0"
    assert snap.subjectives[0].rubric["score_anchor"]["2"] == "full"
    assert snap.metadata["note"]["k"] == (1,) and snap.questions[0].answer_key == "A"
    assert snap.thaw() == normalize_snapshot(pub, prv, FIXED_2, {"bank_version": "b9", "note": {"k": [1]}}).thaw()
    assert snap.questions[0].thaw()["id"] == "M1"


def test_unsupported_operations_stay_unsupported_and_object_stays_immutable():
    snap = normalize_snapshot(*new_format(2, 1), FIXED_2)
    for op in (copy.deepcopy, pickle.dumps, hash):
        with pytest.raises(TypeError):
            op(snap)
    with pytest.raises(TypeError):
        import dataclasses; dataclasses.asdict(snap)
    with pytest.raises(TypeError):
        snap.questions[0].public["id"] = "x"
    with pytest.raises(AttributeError):
        snap.format = "x"


# ---- M2: structure
def test_empty_question_collections_rejected():
    for pub, prv in (({"questions": []}, {"questions": []}), (new_format()[0], {"questions": []}),
                     ({"questions": []}, new_format()[1])):
        err(pub, prv, FIXED_2, "malformed_questions")


def test_duplicate_option_text_rejected_even_with_whitespace_difference():
    pub, prv = new_format(); pub["questions"][0]["options"][1]["text"] = "option 0 "
    err(pub, prv, FIXED_2, "duplicate_option_text")
    pub, prv = legacy_fixed1(); pub["mcqs"][0]["options"][1]["text"] = pub["mcqs"][0]["options"][0]["text"]
    normalize_snapshot(pub, prv, FIXED_1)    # legacy behaviour unchanged (bank validators own that rule)


@pytest.mark.parametrize("orders", [[2, 3, 4], [1, 3, 4], [1, 2, 5], [0, 1, 2], [1, 50, 51]])
def test_non_contiguous_order_rejected(orders):
    pub, prv = new_format(2, 1)
    for q, o in zip(pub["questions"], orders):
        q["order"] = o
    for q, o in zip(prv["questions"], orders):
        q["order"] = o
    with pytest.raises(SnapshotValidationError) as e:
        normalize_snapshot(pub, prv, FIXED_2)
    assert e.value.code in ("non_contiguous_order", "invalid_order")


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_numbers_rejected_anywhere(bad):
    for where in ("public_top", "public_question", "private_question", "private_resolved", "metadata", "legacy"):
        pub, prv = new_format(); meta = None
        if where == "public_top": pub["notation"] = [bad]
        elif where == "public_question": pub["questions"][0]["options"][0]["text"] = bad
        elif where == "private_question": prv["questions"][0]["solo"] = {"x": [bad]}
        elif where == "private_resolved": prv["questions"][-1]["resolved"]["case"]["n"] = bad
        elif where == "metadata": meta = {"deep": {"n": bad}}
        if where == "legacy":
            pub, prv = legacy_fixed1(); prv["mcqs"][0]["oracle"] = {"v": bad}
            err(pub, prv, FIXED_1, "non_finite_number")
        else:
            with pytest.raises(SnapshotValidationError) as e:
                normalize_snapshot(pub, prv, FIXED_2, meta)
            assert e.value.code in ("non_finite_number", "malformed_notation", "malformed_options")


def test_finite_numbers_still_accepted():
    pub, prv = new_format(); prv["questions"][-1]["resolved"]["case"]["n"] = 1.5
    normalize_snapshot(pub, prv, FIXED_2)


# ---- M3: cycles and nesting
def test_cyclic_input_controlled_error():
    for build in ("dict", "list", "private", "metadata"):
        pub, prv = new_format(); meta = None
        if build == "dict": pub["questions"][0]["loop"] = pub["questions"][0]
        elif build == "list":
            a = []; a.append(a); prv["questions"][-1]["resolved"]["case"]["x"] = a
        elif build == "private": prv["questions"][-1]["resolved"]["case"]["self"] = prv
        else:
            meta = {}; meta["self"] = meta
        with pytest.raises(SnapshotValidationError) as e:
            normalize_snapshot(pub, prv, FIXED_2, meta)
        assert e.value.code == "cyclic_structure"


def test_shared_but_acyclic_references_are_allowed():
    shared = {"k": [1, 2]}
    pub, prv = new_format(); prv["questions"][-1]["resolved"]["case"].update(a=shared, b=shared)
    normalize_snapshot(pub, prv, FIXED_2)


@pytest.mark.parametrize("kind", ["dict", "list"])
def test_excessive_nesting_controlled_error_not_recursion_error(kind):
    deep = x = {} if kind == "dict" else []
    for _ in range(5000):
        nxt = {} if kind == "dict" else []
        (x.__setitem__("n", nxt) if kind == "dict" else x.append(nxt)); x = nxt
    pub, prv = new_format(); prv["questions"][-1]["resolved"]["case"]["deep"] = deep
    err(pub, prv, FIXED_2, "excessive_nesting")


def test_legitimate_depth_far_below_limit_is_accepted():
    deep = cur = {}
    for _ in range(MAX_NESTING_DEPTH // 2):
        cur["n"] = {}; cur = cur["n"]
    pub, prv = new_format(); prv["questions"][-1]["resolved"]["case"]["deep"] = deep
    normalize_snapshot(pub, prv, FIXED_2)


def test_recursion_error_never_escapes(monkeypatch):
    def boom(*a, **k): raise RecursionError
    monkeypatch.setattr(snapmod, "_normalize_snapshot", boom)
    with pytest.raises(SnapshotValidationError) as e:
        normalize_snapshot(*new_format(), FIXED_2)
    assert e.value.code == "excessive_nesting"


# ---- M4: no echo of supplied version
@pytest.mark.parametrize("version", ["SECRET-VERSION-123", "x" * 300, "", 7, b"bytes", ("a",)])
def test_unknown_version_error_does_not_expose_input(version):
    with pytest.raises(UnknownSchemaVersionError) as e:
        normalize_snapshot(*legacy_fixed1(), version)
    assert e.value.code == "unknown_schema_version"
    text = str(e.value) + repr(e.value)
    assert "SECRET" not in text and "xxx" not in text and "bytes" not in text
    assert e.value.path == "$.schema_version"


# ---- M5: SOLO metadata
def test_solo_metadata_outer_type_and_solo_target():
    pub, prv = new_format(); prv["questions"][0]["solo"] = ["not", "a", "mapping"]
    err(pub, prv, FIXED_2, "malformed_solo_metadata")
    pub, prv = new_format(); prv["questions"][-1]["resolved"]["contract"]["solo_target"] = ""
    err(pub, prv, FIXED_2, "malformed_solo_metadata")
    pub, prv = new_format(); prv["questions"][-1]["resolved"]["contract"]["solo_target"] = "Unistructural to Multistructural"
    prv["questions"][-1]["solo"] = {"anything": "opaque"}
    snap = normalize_snapshot(pub, prv, FIXED_2)
    assert snap.subjectives[-1].solo == {"anything": "opaque"} and snap.subjectives[0].solo is None and snap.questions[0].solo == {"level": "unistructural"}
    pub, prv = new_format(); del prv["questions"][0]["solo"]
    assert normalize_snapshot(pub, prv, FIXED_2).questions[0].solo is None
    for q in normalize_snapshot(*legacy_fixed1(), FIXED_1).questions:
        assert q.solo is None


# ---- legacy still normalizes and projects unchanged (real data, every section/set)
@pytest.mark.parametrize("section", ["C1", "C2", "C3", "C4"])
@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_valid_legacy_snapshots_still_normalize_with_unchanged_projection(section, set_id):
    pub, prv = real(section, set_id)
    for version in (FIXED_1, None):
        snap = normalize_snapshot(pub, prv, version)
        assert snap.public_projection() == pub
        assert [q.answer_key for q in snap.mcqs] == [k["correct_option_id"] for k in prv["mcqs"]]


# =========================================================================== Phase 3.1.2: v051.native.1 anchors
WORDS = {"zero": "none", "one": "partial", "two": "full"}
NUMS = {"0": "none", "1": "partial", "2": "full"}


def with_anchor(builder, anchor):
    pub, prv = builder()
    contract = prv["subjective_resolved"]["contract" if "contract" in prv["subjective_resolved"] else "slot"]
    contract["score_anchor"] = deepcopy(anchor)
    return pub, prv


@pytest.mark.parametrize("anchor", [NUMS, WORDS])
def test_native1_accepts_either_complete_key_set_and_preserves_stored_keys(anchor):
    pub, prv = with_anchor(legacy_native1, anchor)
    before = deepcopy((pub, prv))
    for version in (NATIVE_1, None):                      # explicit and strict NULL-version detection
        snap = normalize_snapshot(pub, prv, version)
        assert snap.format == NATIVE_1
        stored = snap.subjectives[0].rubric["score_anchor"]
        assert dict(stored) == anchor and list(stored) == list(anchor)     # same keys, same order, no rewrite
        assert snap.thaw()["questions"][-1]["private"]["contract"]["score_anchor"] == anchor
    assert (pub, prv) == before                           # input untouched


@pytest.mark.parametrize("bad", [
    {"zero": "a", "1": "b", "two": "c"},                  # mixed
    {"0": "a", "one": "b", "2": "c"},                     # mixed
    {"zero": "a", "one": "b"},                            # partial words
    {"0": "a", "1": "b"},                                 # partial numerics
    {"zero": "a"},
    {"0": "a", "1": "b", "2": "c", "zero": "d"},          # numeric plus extra word
    {"zero": "a", "one": "b", "two": "c", "2": "d"},      # words plus extra numeric
    {"0": "a", "1": "b", "2": "c", "3": "d"},             # extra level
    {"zero": "a", "one": "b", "two": "c", "three": "d"},
    {"Zero": "a", "One": "b", "Two": "c"},                # case-sensitive
    {},
])
def test_native1_rejects_mixed_partial_extra_or_missing_key_sets(bad):
    pub, prv = with_anchor(legacy_native1, bad)
    with pytest.raises(SnapshotValidationError) as e:
        normalize_snapshot(pub, prv, NATIVE_1)
    assert e.value.code in ("invalid_score_anchor_levels", "missing_score_anchor")
    with pytest.raises(SnapshotValidationError):
        normalize_snapshot(pub, prv, None)


@pytest.mark.parametrize("keys", [("0", "1", "2"), ("zero", "one", "two")])
@pytest.mark.parametrize("bad_value", ["", "   ", None, 5, 1.5, True, [], {}, ["text"]])
def test_native1_every_anchor_value_must_be_non_empty_text(keys, bad_value):
    for position in range(3):
        anchor = dict(zip(keys, ("a", "b", "c")))
        anchor[keys[position]] = bad_value
        pub, prv = with_anchor(legacy_native1, anchor)
        err(pub, prv, NATIVE_1, "missing_score_anchor")


def test_native1_missing_anchor_still_rejected():
    pub, prv = legacy_native1(); del prv["subjective_resolved"]["contract"]["score_anchor"]
    err(pub, prv, NATIVE_1, "missing_score_anchor")


def test_fixed1_and_fixed2_remain_numeric_only():
    for builder, version in ((legacy_fixed1, FIXED_1),):
        pub, prv = with_anchor(builder, NUMS); normalize_snapshot(pub, prv, version)
        for bad in (WORDS, {"zero": "a", "1": "b", "two": "c"}, {"0": "a", "1": "b"}, {**NUMS, "zero": "x"}):
            pub, prv = with_anchor(builder, bad)
            err(pub, prv, version, "invalid_score_anchor_levels")
    for bad in (WORDS, {"zero": "a", "1": "b", "two": "c"}, {"0": "a", "1": "b"}, {**NUMS, "zero": "x"}):
        pub, prv = new_format(); prv["questions"][-1]["resolved"]["contract"]["score_anchor"] = deepcopy(bad)
        err(pub, prv, FIXED_2, "invalid_score_anchor_levels")
    pub, prv = new_format(); prv["questions"][-1]["resolved"]["contract"]["score_anchor"] = deepcopy(NUMS)
    normalize_snapshot(pub, prv, FIXED_2)


def test_v04_remains_word_only():
    pub, prv = with_anchor(legacy_v04, WORDS); normalize_snapshot(pub, prv, V04_NATIVE_2)
    for bad in (NUMS, {"zero": "a", "1": "b", "two": "c"}, {"zero": "a", "one": "b"}, {**WORDS, "0": "x"}):
        pub, prv = with_anchor(legacy_v04, bad)
        err(pub, prv, V04_NATIVE_2, "invalid_score_anchor_levels")
    pub, prv = with_anchor(legacy_v04, {"zero": "a", "one": "", "two": "c"})
    err(pub, prv, V04_NATIVE_2, "missing_score_anchor")


def test_real_fixed_bank_output_is_still_numeric_and_rejects_word_rewrite():
    pub, prv = real("C2")
    assert set(prv["subjective_resolved"]["contract"]["score_anchor"]) == {"0", "1", "2"}
    normalize_snapshot(pub, prv, FIXED_1)
    prv = deepcopy(prv)
    anchor = prv["subjective_resolved"]["contract"]["score_anchor"]
    prv["subjective_resolved"]["contract"]["score_anchor"] = {"zero": anchor["0"], "one": anchor["1"], "two": anchor["2"]}
    err(pub, prv, FIXED_1, "invalid_score_anchor_levels")


def test_native1_guarantees_unchanged_immutability_and_public_private_separation():
    for anchor in (NUMS, WORDS):
        pub, prv = with_anchor(legacy_native1, anchor)
        snap = normalize_snapshot(pub, prv, NATIVE_1)
        with pytest.raises(TypeError):
            snap.subjectives[0].rubric["score_anchor"]["zero" if "zero" in anchor else "0"] = "tampered"
        with pytest.raises(TypeError):
            snap.subjectives[0].private["contract"] = {}
        text = json.dumps(snap.public_projection())
        for key in ("score_anchor", "contract", "verified_case", "partial", "full"):
            assert key not in text
        assert "score_anchor" not in repr(snap) and "partial" not in repr(snap)
        assert snap.public_projection() == pub
        leaked, prv2 = deepcopy(pub), deepcopy(prv)
        leaked["subjective"]["score_anchor"] = dict(anchor)
        err(leaked, prv2, NATIVE_1, "private_field_in_public")
