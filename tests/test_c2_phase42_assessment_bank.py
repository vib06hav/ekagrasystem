"""C2 Phase 4.2: explicit assessment-bank versioning (C2_BANK_V1 default / C2_BANK_V2 candidate), the V2 validator, metadata and rendering.

Deterministic, local, no provider.  The candidate stays INACTIVE: every test that proves loading also proves the default is unchanged."""
import copy
import hashlib
import inspect
import json
import re
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader, select_autoescape

from solo_harness.runtime import fixed_assessment as fa
from solo_harness.runtime.controlled_executor import ACTIVE_CONTRACT_ID
from solo_harness.runtime.fixed_assessment import (C2_BANK_V1, C2_BANK_V2, CANDIDATE_BANKS, DEFAULT_BANK_VERSION, FixedAssessmentError,
                                                   construct_fixed_assessment, load_candidate_bank, resolve_bank_version, validate_c2_bank_v2,
                                                   validate_fixed_bank)
from solo_harness.studies.scientific_v051 import load_scientific_v051
from solo_harness.studies.v051_native_compiler import compile_v051

ROOT = Path(__file__).resolve().parents[1]
ACTIVE_FILE = ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json"
CAND_FILE = ROOT / "src/solo_harness/studies/c2_assessment_bank_v2_candidate.json"
ACTIVE_SHA = "43c737592c17ba97a3d3263e0449345d8e66fbe2677b938e3adc4aeed792f7c4"
CAND_SHA = "cd6a5ec5be3f13156eb9b50110df0bd99a16635926e94b73b0d7f1c6822b4aad"
CAND = json.loads(CAND_FILE.read_text())
SETS = "ABC"


@pytest.fixture(scope="module")
def compiled():
    return compile_v051(load_scientific_v051(ROOT / "studies/networks_error_detection_parity_f1/v0.5"))


def form(compiled, set_id, **extra):
    base = next(f for f in compiled.assessment_families["C2"]["forms"] if f["fixed_bank_set_id"] == set_id)
    return {**base, **extra}


def v2(compiled, set_id):
    return construct_fixed_assessment(compiled, form(compiled, set_id, assessment_bank_version=C2_BANK_V2))


# ------------------------------------------------------------------------------------------------------------ identity and defaults
def test_files_are_the_pinned_ones_and_the_active_bank_is_the_default():
    assert hashlib.sha256(ACTIVE_FILE.read_bytes()).hexdigest() == ACTIVE_SHA
    assert hashlib.sha256(CAND_FILE.read_bytes()).hexdigest() == CAND_SHA == CANDIDATE_BANKS[C2_BANK_V2]["sha256"]
    assert DEFAULT_BANK_VERSION == {"C2": C2_BANK_V1} and C2_BANK_V1 != C2_BANK_V2
    assert resolve_bank_version("C2") == C2_BANK_V1 and resolve_bank_version("C2", None) == C2_BANK_V1
    assert ACTIVE_CONTRACT_ID["C2"] == "EKAGRAAI_CONTROLLED_C2_V3"


def test_the_compiled_study_carries_only_the_original_bank(compiled):
    banks = compiled.authored["v051"]["fixed_assessment_banks"]
    assert banks["C2"]["schema_version"] == "ekagra.c2.fixed_assessment_bank.v1" and "bank_version" not in banks["C2"]
    assert all(f.get("assessment_bank_version") is None for f in compiled.assessment_families["C2"]["forms"])      # nothing selects V2 by default
    assert compiled.authored["v051"]["source_hashes"]["11_FIXED_ASSESSMENTS/C2.json"] == ACTIVE_SHA


def test_unknown_and_foreign_versions_fail_and_nothing_falls_back():
    for bad in ("C2_BANK_V3", "C2_BANK_V0", "c2_bank_v2", "", "V2", 2):
        with pytest.raises(FixedAssessmentError):
            resolve_bank_version("C2", bad)
    for section in ("C1", "C3", "C4"):
        for version in (C2_BANK_V1, C2_BANK_V2):
            with pytest.raises(FixedAssessmentError):
                resolve_bank_version(section, version)
        assert resolve_bank_version(section) is None
    assert resolve_bank_version("C2", C2_BANK_V1) == C2_BANK_V1 and resolve_bank_version("C2", C2_BANK_V2) == C2_BANK_V2


def test_an_unknown_version_in_a_blueprint_fails_at_freeze_and_is_not_replaced_by_the_default(compiled):
    with pytest.raises(FixedAssessmentError):
        construct_fixed_assessment(compiled, form(compiled, "A", assessment_bank_version="C2_BANK_V9"))


def test_bank_choice_does_not_depend_on_the_teaching_contract():
    assert "contract" not in " ".join(inspect.signature(construct_fixed_assessment).parameters)
    assert "contract" not in inspect.getsource(resolve_bank_version).lower()
    # Same blueprint, any contract version active: the bank stays the default one.
    for contract_id in ("EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3", "EKAGRAAI_CONTROLLED_C2_V4"):
        assert resolve_bank_version("C2") == C2_BANK_V1, contract_id


def test_the_candidate_file_is_refused_if_its_bytes_change(monkeypatch):
    spec = {**CANDIDATE_BANKS[C2_BANK_V2], "sha256": "0" * 64}
    monkeypatch.setitem(CANDIDATE_BANKS, C2_BANK_V2, spec)
    with pytest.raises(FixedAssessmentError, match="pinned"):
        load_candidate_bank(C2_BANK_V2)
    with pytest.raises(FixedAssessmentError):
        load_candidate_bank("C2_BANK_V1")


# --------------------------------------------------------------------------------------------------------------------- the validator
def test_the_v2_validator_accepts_the_candidate_and_the_v1_validator_still_rejects_it():
    bank, digest = load_candidate_bank(C2_BANK_V2)
    validate_c2_bank_v2(bank)
    assert digest == CAND_SHA
    with pytest.raises(FixedAssessmentError):
        validate_fixed_bank(bank, "C2")
    validate_fixed_bank(json.loads(ACTIVE_FILE.read_text()), "C2")
    with pytest.raises(FixedAssessmentError):                                                    # a v1 bank is not a v2 bank
        validate_c2_bank_v2(json.loads(ACTIVE_FILE.read_text()))


def mutate(path, value):
    bank = copy.deepcopy(CAND)
    node = bank
    for step in path[:-1]:
        node = node[step]
    node[path[-1]] = value
    return bank


def sets_(i, side, rest):
    return ["sets", "A", side, "mcqs", i, *rest]


MUTATIONS = {
    "schema": mutate(["schema_version"], "ekagra.c2.fixed_assessment_bank.v3"),
    "bank_version": mutate(["bank_version"], "C2_BANK_V1"),
    "active_status": mutate(["status"], "ACTIVE"),
    "scoring_changed": mutate(["scoring", "mcqs", "points_per_correct"], 2),
    "missing_set": {**copy.deepcopy(CAND), "sets": {k: v for k, v in CAND["sets"].items() if k != "C"}},
    "set_id": mutate(["sets", "A", "set_id"], "C2-SET-A"),
    "role_swapped": mutate(sets_(1, "private", ["role"]), "parity_grid_construction"),
    "mcq1_key": mutate(sets_(0, "private", ["correct_option_id"]), "A"),
    "mcq2_key": mutate(sets_(1, "private", ["correct_option_id"]), "A"),
    "mcq3_key": mutate(sets_(2, "private", ["correct_option_id"]), "A"),
    "mcq2_wrong_flip": mutate(sets_(1, "private", ["oracle", "flipped_position"]), "R2C2"),
    "mcq2_grid_hidden": mutate(sets_(1, "public", ["grid"]), ["0000", "0000", "0000"]),
    "mcq2_wrong_correction": mutate(sets_(1, "private", ["oracle", "correction"]), "reverse 0 to 1"),
    "mcq3_oracle_grid": mutate(sets_(2, "private", ["oracle", "complete_grid"]), ["1100", "0110", "1011"]),
    "mcq3_answer_in_public": mutate(sets_(2, "public", ["correct_option_id"]), "B"),
    "mcq3_oracle_in_public": mutate(sets_(2, "public", ["oracle"]), {"x": 1}),
    "mcq3_duplicate_option": mutate(sets_(2, "public", ["options", 0, "text"]), "1100 / 0110 / 1010"),
    "mcq3_two_valid_options": mutate(sets_(2, "public", ["options", 0, "text"]), "1100 / 0110 / 1010 "),
    "mcq3_data_not_preserved": mutate(sets_(2, "public", ["options", 3, "text"]), "1000 / 0110 / 0100"),
    "mcq3_not_3x4": mutate(sets_(2, "public", ["options", 3, "text"]), "1100 / 0110"),
    "mcq1_stem": mutate(sets_(0, "public", ["stem"]), "positions are not mentioned"),
    "sub1_rubric": mutate(["sets", "A", "private", "subjective_resolved", "contract", "score_anchor", "1"], ""),
}


@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_the_v2_validator_rejects_every_malformed_bank(name):
    with pytest.raises(FixedAssessmentError):
        validate_c2_bank_v2(MUTATIONS[name])


# ------------------------------------------------------------------------------------------------ freeze, shuffle, metadata, snapshots
def test_default_freeze_is_the_original_bank_with_identity_metadata(compiled):
    for set_id in SETS:
        package = construct_fixed_assessment(compiled, form(compiled, set_id))
        meta = package["metadata"]
        assert (meta["assessment_bank_version"], meta["assessment_schema_version"]) == (C2_BANK_V1, "ekagra.c2.fixed_assessment_bank.v1")
        assert meta["assessment_set_id"] == f"C2-SET-{set_id}" and meta["assessment_bank_sha256"] == meta["fixed_bank_source_hash"] == ACTIVE_SHA
        assert meta["assessment_bank_status"] == "ACTIVE_DEFAULT"
        assert {q["id"] for q in package["public"]["mcqs"]} == {"MCQ1", "MCQ2", "MCQ3"}


def test_explicit_v2_freeze_records_the_candidate_identity(compiled):
    for set_id in SETS:
        package = v2(compiled, set_id)
        meta = package["metadata"]
        assert (meta["assessment_bank_version"], meta["assessment_schema_version"]) == (C2_BANK_V2, "ekagra.c2.fixed_assessment_bank.v2")
        assert meta["assessment_set_id"] == f"C2B2-SET-{set_id}" and meta["assessment_bank_sha256"] == meta["fixed_bank_source_hash"] == CAND_SHA
        assert meta["assessment_bank_status"] == "CANDIDATE_EXPLICIT_OPT_IN" and meta["fixed_set_id"] == set_id
        assert re.fullmatch(r"[0-9a-f]{64}", package["fingerprint"]) and package["status"] == "FROZEN"


def test_v1_and_v2_attempts_are_distinguishable_by_metadata_alone(compiled):
    a, b = construct_fixed_assessment(compiled, form(compiled, "A")), v2(compiled, "A")
    keys = ("assessment_bank_version", "assessment_schema_version", "assessment_set_id", "assessment_bank_sha256")
    assert all(a["metadata"][k] != b["metadata"][k] for k in keys)


def test_a_frozen_original_snapshot_is_independent_of_later_v2_freezes(compiled):
    before = construct_fixed_assessment(compiled, form(compiled, "B"))
    snapshot = json.dumps(before, sort_keys=True)
    v2(compiled, "B")
    construct_fixed_assessment(compiled, form(compiled, "C"))
    assert json.dumps(before, sort_keys=True) == snapshot                                        # frozen packages are plain data
    assert before["metadata"]["assessment_bank_version"] == C2_BANK_V1


def keyed_text(package, qid):
    key = next(q for q in package["private"]["mcqs"] if q["id"] == qid)["correct_option_id"]
    return next(o["text"] for q in package["public"]["mcqs"] if q["id"] == qid for o in q["options"] if o["id"] == key)


@pytest.mark.parametrize("set_id", list(SETS))
def test_shuffling_never_changes_correctness_in_either_bank(compiled, set_id):
    for build, source in ((lambda: construct_fixed_assessment(compiled, form(compiled, set_id)), json.loads(ACTIVE_FILE.read_text())),
                          (lambda: v2(compiled, set_id), CAND)):
        orders = set()
        for _ in range(25):
            package = build()
            for private in package["private"]["mcqs"]:
                original = next(q for q in source["sets"][set_id]["private"]["mcqs"] if q["id"] == private["id"])
                assert keyed_text(package, private["id"]) == original["correct_answer"]
            orders.add(tuple(o["text"] for o in package["public"]["mcqs"][2]["options"]))
        assert len(orders) > 1                                                                  # options really are shuffled


def test_the_public_v2_snapshot_exposes_no_answer(compiled):
    package = v2(compiled, "A")
    text = json.dumps(package["public"])
    for forbidden in ("correct_option_id", "correct_answer", "oracle", "option_feedback", "role", "private", "complete_grid", "flipped_position"):
        assert forbidden not in text, forbidden
    for question in package["public"]["mcqs"]:
        assert set(question) <= {"id", "stem", "options", "grid"} and all(set(o) == {"id", "text"} for o in question["options"])


def test_sub1_prompt_rubric_and_calibration_are_byte_identical_to_the_original_in_a_v2_freeze(compiled):
    for set_id in SETS:
        original = construct_fixed_assessment(compiled, form(compiled, set_id))
        candidate = v2(compiled, set_id)
        assert json.dumps(original["public"]["subjective"], sort_keys=True) == json.dumps(candidate["public"]["subjective"], sort_keys=True)
        assert json.dumps(original["private"]["subjective_resolved"], sort_keys=True) == json.dumps(candidate["private"]["subjective_resolved"], sort_keys=True)


# --------------------------------------------------------------------------------------------------------------------------- rendering
TEMPLATES = ROOT / "src/solo_harness/templates"


def render(package):
    environment = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=select_autoescape(["html"]))
    from test_v051_frontend import _view
    view = _view(phase="ASSESSMENT_ACTIVE", f1_public_assessment=package["public"])
    return environment.get_template("partials/session_main.html").render(view=view, new_key="t", settings=None)


def markup(html):
    return re.sub(r"<style>.*?</style>", "", html, flags=re.S)


def test_mcq3_options_render_as_aligned_multi_row_grids_and_other_options_are_unchanged(compiled):
    package = v2(compiled, "A")
    html = markup(render(package))
    mcq3 = [o["text"] for o in package["public"]["mcqs"][2]["options"]]
    blocks = re.findall(r'<span class="assessment-option-grid">(.*?)</span></span></label>', html, flags=re.S)
    assert len(blocks) == 4
    shown = sorted(" / ".join(re.findall(r'assessment-option-grid-row">([01]{4})<', b)) for b in blocks)
    assert shown == sorted(mcq3)
    assert html.count("assessment-option-grid-row") == 12                                       # 4 options x 3 rows, nothing else
    for question in package["public"]["mcqs"][:2]:                                              # MCQ1 / MCQ2 options stay plain text
        for option in question["options"]:
            assert f"<span><strong>{option['id']}.</strong> {option['text']}</span>" in html
    assert html.count('type="radio"') == 12 and html.count("required") >= 3


def test_the_original_c2_bank_renders_with_no_option_grid(compiled):
    html = markup(render(construct_fixed_assessment(compiled, form(compiled, "A"))))
    assert "assessment-option-grid" not in html


def test_option_grid_css_is_delivered_theme_aware_and_never_forces_overflow():
    css = (TEMPLATES / "partials/session/assessment_styles.html").read_text()
    for name in ("assessment-option-grid", "assessment-option-grid-row"):
        assert f".{name}" in css
    rule = re.search(r"\.assessment-option-grid\{(.*?)\}", css).group(1)
    assert "var(--soft)" in rule and "var(--line)" in rule and "var(--ink)" in rule and "max-width:100%" in rule and "inline-block" in rule


def test_option_text_that_is_not_a_bit_grid_is_escaped_and_never_becomes_a_grid():
    environment = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=select_autoescape(["html"]))
    from test_v051_frontend import _view
    public = {"mcqs": [{"id": "MCQ1", "stem": "s", "options": [{"id": "A", "text": "<b>1100 / 0110</b>"}, {"id": "B", "text": "1 / 0"},
                                                                 {"id": "C", "text": "a / b"}, {"id": "D", "text": "plain"}]}],
              "subjective": {"id": "SUB1", "prompt": "p"}}
    html = markup(environment.get_template("partials/session_main.html").render(view=_view(phase="ASSESSMENT_ACTIVE", f1_public_assessment=public), new_key="t", settings=None))
    assert "&lt;b&gt;1100 / 0110&lt;/b&gt;" in html and "<b>1100" not in html
    assert html.count("assessment-option-grid-row") == 0                                        # short / ragged / non-bit options stay plain text
