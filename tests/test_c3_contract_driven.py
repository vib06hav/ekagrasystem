"""Contract-driven C3 (4 MCQ + 1 subjective, mode ``fixed_c3_contract_driven``): opt-in, bank discovery and hash
verification, structure, complete contract transmission, fixture isolation, structured Judge output, backend score
recomputation, coordinate/parity validation, review holds, and isolation of C1/C2 and the legacy C3 mode.

C3 V1.6 is a REVIEW CANDIDATE (not human-approved; live Judge not calibrated). These tests use a scripted fake
Judge: no provider or model is ever called. They need the private C3 V1.6 bank (skipped when it is not installed).
"""
import copy
import hashlib
import itertools
import json
import logging
import re
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).parent))
from test_count_driven_c1_c2 import JudgeLLM, env, evaluation, frozen, full_post, launch, make_bank, post   # noqa: F401  (env is a fixture)

from solo_harness.db.models import LLMCall, V04Evaluation
from solo_harness.runtime import c3_contract_judge as c3
from solo_harness.runtime import count_driven_assessment as cd
from solo_harness.runtime.assessment_snapshot import thaw
from solo_harness.runtime.v051_assessment import COUNT_DRIVEN_ITEM_MODES, v051_judge_messages
from solo_harness.runtime.v051_judge import V05SubjectiveJudgment

ROOT = Path(__file__).resolve().parents[1]
C3_NAME = "EKAGRAAI_C3_ASSESSMENT_BANK_A_B_C_V1.6_4MCQ_1SUB_REVIEW_CANDIDATE.json"
C3_SHA = "693a23bc3b473099794ec2648322170a4e1251e630fdf5635d8e7d23f7353285"
MANIFEST = ROOT / "assessment" / "count_driven_banks.sha256"
MARK = "[V051_BLIND_SUBJECTIVE_JUDGE_CONTEXT]\n"


def _find_c3():
    for folder in (ROOT / "local-artifacts" / "assessment_banks", ROOT / "local-artifacts" / "c3_content_development" / "v1_6"):
        if (folder / C3_NAME).is_file():
            return folder / C3_NAME
    return None


C3_FILE = _find_c3()


def _manifest_c3():
    """(name, sha, file) of the C3 bank the repository manifest currently pins (V1.7 after the dev swap; V1.6 is kept in v1_6)."""
    for line in MANIFEST.read_text().splitlines():
        if line.strip() and not line.startswith("#") and "_C3_" in line:
            sha, name = line.split(None, 1); name = name.strip()
            for folder in (ROOT / "local-artifacts" / "assessment_banks", ROOT / "local-artifacts" / "c3_content_development" / "v1_7", ROOT / "local-artifacts" / "c3_content_development" / "v1_6"):
                if (folder / name).is_file():
                    return name, sha, folder / name
            return name, sha, None
    return None, None, None


MAN_NAME, MAN_SHA, MAN_FILE = _manifest_c3()
needs_c3 = pytest.mark.skipif(C3_FILE is None, reason="private C3 V1.6 bank is not installed")


@pytest.fixture(scope="module")
def bank():
    return json.loads(C3_FILE.read_bytes())


@pytest.fixture
def bank_dir(tmp_path):
    """Overrides the C1/C2 fixture of the shared harness: synthetic C1/C2 banks plus the real C3 V1.6 file."""
    d = tmp_path / "banks"; d.mkdir()
    for section in ("C1", "C2"):
        (d / f"EKAGRAAI_{section}_ASSESSMENT_BANK_A_B_C_TEST_CONTENT_CANDIDATE.json").write_text(json.dumps(make_bank(section)))
    if C3_FILE is not None:
        shutil.copyfile(C3_FILE, d / C3_NAME)
    return d


@pytest.fixture(scope="module")
def compiled():
    from solo_harness.studies.scientific_v051 import load_scientific_v051
    from solo_harness.studies.v051_native_compiler import compile_v051
    return compile_v051(load_scientific_v051(ROOT / "studies/networks_error_detection_parity_f1/v0.5"))


def _settings(directory=None, optin="", required=False, manifest=None):
    return SimpleNamespace(count_driven_bank_dir=directory, require_count_driven_assessment=required,
                           count_driven_optin_sections=optin, count_driven_manifest=manifest)


def _resolved(bank, set_id="A"):
    package = cd.freeze_candidate_set(bank, C3_SHA, "C3", set_id)
    question = next(q for q in package["private"]["questions"] if q["type"] == "SUBJECTIVE")
    public = next(q for q in package["public"]["questions"] if q["type"] == "SUBJECTIVE")
    return package, thaw(question["resolved"]), public["prompt"]


def _content(compiled, bank, set_id="A", response="RESP-SUB1 learner text"):
    package, resolved, prompt = _resolved(bank, set_id)
    content = v051_judge_messages(compiled, resolved, prompt, response)[0].content
    payload = json.loads(content.split(MARK, 1)[1].split("\n\n[OUTPUT_SCHEMA]", 1)[0])
    return content, payload, resolved, package


# --------------------------------------------------------------------------- scripted Judge outputs (set A: failed R1 and C2)
ALT = ["R1C1", "R3C1", "R3C2"]                      # odd in R1 and C2, even elsewhere, not the intersection
UND = ["R1C1", "R1C2", "R2C1", "R2C2"]              # even in every row and column
EV = "EVIDENCE-MARKER-7f3a"                          # learner-derived evidence marker that must never leave the protected call record


def _cell(decision, cells=(), reading=None):
    names = list(cells)
    reading = reading or ("none" if not names else "valid_names")
    return {"decision": decision, "evidence": EV if decision == "satisfied" or names else "", "cells_read": names, "cell_reading": reading}


def _text(decision): return {"decision": decision, "evidence": EV if decision == "satisfied" else ""}


def judged(e1=ALT, e2=UND, e3=(True, True, True), points="auto", classification="none", parts=(), p1=None, e1_reading=None, e2_reading=None,
           e1_decision=None, e2_decision=None):
    r, c = 1, 2
    s1 = e1_decision or ("satisfied" if c3.e1_valid(e1, r, c) else "not_satisfied")
    s2 = e2_decision or ("satisfied" if c3.e2_valid(e2) else "not_satisfied")
    flags = ["satisfied" if x else "not_satisfied" for x in e3]
    if points == "auto":
        points = None if classification != "none" else c3.score_from_elements(s1 == "satisfied", s2 == "satisfied", *e3)
    return {"subjective_points": points, "reason": "scripted C3 judgment",
            "elements": {"E1": _cell(s1, e1, e1_reading), "E2": _cell(s2, e2, e2_reading), "E3a": _text(flags[0]), "E3b": _text(flags[1]), "E3c": _text(flags[2])},
            "part_findings": {"part1": p1 or ("applied" if e3[0] else "general_only"), "part2": "valid" if s1 == "satisfied" else "invalid", "part3": "valid" if s2 == "satisfied" else "invalid"},
            "contradiction": {"classification": classification, "parts": list(parts), "retraction_applied": False, "explanation": "scripted"},
            "mechanism": None, "number_conclusion": None}                    # R2-only fields: null under rule R1


def _run(env, outputs, wrong=()):
    env.settings.count_driven_optin_sections = "C3"
    session = launch(env, "C3", "A")
    item = frozen(env, session)
    env.state.llm = JudgeLLM({"SUB1": list(outputs), "SUB2": []})
    response = post(env, full_post(env, item, wrong=wrong))
    assert response.status_code == 200
    return session, item


# =========================================================================== registration, dispatch, opt-in
def test_mode_is_registered_separately_from_legacy_and_generic_modes():
    assert c3.MODE == "fixed_c3_contract_driven"
    assert c3.MODE not in COUNT_DRIVEN_ITEM_MODES                                   # C1/C2 tuple unchanged (pinned by the routing tests)
    assert "C3" not in cd.SECTION_STRUCTURE and "C3" in cd.OPT_IN_STRUCTURE
    assert (cd.OPT_IN_STRUCTURE["C3"]["mcq"], cd.OPT_IN_STRUCTURE["C3"]["subjective"]) == (4, 1)


@needs_c3
def test_dispatch_uses_the_dedicated_builder_and_no_legacy_or_generic_scoring_text(compiled, bank):
    content, payload, resolved, _ = _content(compiled, bank)
    assert "C3 contract-driven item" in content and "V05C3ContractJudgment" not in content.split(MARK)[0]
    for text in ("one correctly explained case-linked causal direction earns 1 point", "[FIXED_ITEM_SCORING_PRIORITY]",
                 "Return **exactly two fields**", "A substantial contradiction of the central mechanism prevents positive credit",
                 "Credit a case-specific causal connection between flips", "fixed_c3_relational_causal"):
        assert text not in content
    schema = json.loads(content.split("[OUTPUT_SCHEMA]\n", 1)[1])
    assert set(schema["properties"]) == {"subjective_points", "reason", "elements", "part_findings", "contradiction", "mechanism", "number_conclusion"}   # the last two are R2-only and stay null under R1
    assert set(payload["judge_contract"]) <= {"role", "input_allowlist", "input_denylist", "backend_contract", "quality_boundary"}
    assert "transition_anchors" not in payload["judge_contract"]                    # no generic anchors beside the item contract


def test_legacy_c3_mode_is_unchanged_and_isolated(compiled):
    legacy = {"contract": {"assessment_mode": "fixed_c3_relational_causal", "transition_id": "C3", "type": "SUBJECTIVE",
                           "score_anchor": {"0": "L0", "1": "L1", "2": "L2"}}, "case": {"fact": 1}}
    content = v051_judge_messages(compiled, legacy, "Q?", "answer")[0].content
    assert "For fixed C3, one correctly explained case-linked causal direction earns 1 point" in content
    assert "C3 contract-driven item" not in content
    assert json.loads(content.split("[OUTPUT_SCHEMA]\n", 1)[1])["properties"].keys() == {"subjective_points", "reason"}


def test_per_section_opt_in_and_unknown_names():
    d = Path("/tmp/none")
    assert cd.enabled_for(_settings(d), "C3") is False and cd.enabled_for(_settings(d), "C4") is False
    assert cd.enabled_for(_settings(d, "C3"), "C3") is True and cd.enabled_for(_settings(d, "c3"), "C3") is True
    assert cd.enabled_for(_settings(d, "C3"), "C1") is True and cd.enabled_for(_settings(d, "C3"), "C4") is False
    assert cd.enabled_for(_settings(None), "C1") is False                           # default: unchanged
    with pytest.raises(cd.CountDrivenConfigurationError, match="not configured"):
        cd.enabled_for(_settings(None, "C3"), "C3")                                  # an opt-in never falls back to legacy
    with pytest.raises(cd.CountDrivenConfigurationError, match="unsupported"):
        cd.optin_sections(_settings(d, "C5"))
    with pytest.raises(cd.CountDrivenConfigurationError, match="unsupported"):
        cd.optin_sections(_settings(d, "C3,C9"))


def test_c1_c2_only_deployment_is_unaffected(tmp_path):
    d = tmp_path / "b"; d.mkdir()
    for section in ("C1", "C2"):
        (d / f"EKAGRAAI_{section}_ASSESSMENT_BANK_A_B_C_T_CONTENT_CANDIDATE.json").write_text(json.dumps(make_bank(section)))
    assert sorted(cd.verify_deployment(_settings(d, required=True))) == ["C1", "C2"]   # no C3 bank needed
    assert cd.verify_deployment(_settings(d)) == {}                                      # nothing required, nothing opted in
    with pytest.raises(cd.CandidateBankError):                                           # opting in without a C3 bank fails closed
        cd.verify_deployment(_settings(d, "C3"))


# =========================================================================== bank discovery, hash verification
@needs_c3
def test_bank_discovery_is_explicit_per_section_and_hash_is_verified(tmp_path):
    d = tmp_path / "b"; d.mkdir()
    shutil.copyfile(C3_FILE, d / C3_NAME)
    assert cd.bank_path(d, "C3").name == C3_NAME
    loaded, sha = cd.load_candidate_bank(d, "C3")
    assert sha == C3_SHA and hashlib.sha256((d / C3_NAME).read_bytes()).hexdigest() == C3_SHA
    wrong = tmp_path / "w"; wrong.mkdir()
    shutil.copyfile(C3_FILE, wrong / C3_NAME.replace("REVIEW_CANDIDATE", "CONTENT_CANDIDATE"))
    with pytest.raises(cd.CandidateBankError):
        cd.bank_path(wrong, "C3")                                                         # a C3 file with the C1/C2 naming is not discovered
    shutil.copyfile(C3_FILE, d / C3_NAME.replace("V1.6", "V9.9"))
    with pytest.raises(cd.CandidateBankError):
        cd.bank_path(d, "C3")                                                             # two C3 candidates: ambiguous, refuse


@needs_c3
def test_manifest_hash_is_enforced_for_the_opted_in_section(tmp_path):
    d = tmp_path / "b"; d.mkdir()
    shutil.copyfile(MAN_FILE, d / MAN_NAME)
    s = _settings(d, "C3", manifest=MANIFEST)
    assert cd.verify_deployment(s) == {"C3": MAN_SHA}
    (d / MAN_NAME).write_bytes((d / MAN_NAME).read_bytes() + b" ")                          # one extra byte
    with pytest.raises(cd.CountDrivenConfigurationError, match="does not match the manifest"):
        cd.verify_deployment(s)
    bad = tmp_path / "m.sha256"; bad.write_text(f"{'0' * 64}  EKAGRAAI_C1_ASSESSMENT_BANK_A_B_C_x_CONTENT_CANDIDATE.json\n")
    with pytest.raises(cd.CountDrivenConfigurationError, match="lists no C3"):
        cd.parse_manifest(bad, ("C3",))


def test_manifest_lists_c3_hash_only_and_default_sections_still_work():
    entries = cd.parse_manifest(MANIFEST)
    assert entries[MAN_NAME] == MAN_SHA and len(cd.parse_manifest(MANIFEST, ("C3",))) == 4       # C1, C2, C3 and the optional C4 line
    assert "{" not in MANIFEST.read_text()                                                # hashes only, no bank content


def test_install_script_leaves_c1_c2_flow_alone_unless_c3_is_requested(tmp_path):
    spec = importlib_script()
    default = spec.read_manifest(MANIFEST)
    assert sorted(n.split("_")[1] for n in default) == ["C1", "C2"]
    assert sorted(n.split("_")[1] for n in spec.read_manifest(MANIFEST, True)) == ["C1", "C2", "C3"]
    assert [n.split("_")[1] for n in spec.read_manifest(MANIFEST, True, True)] == ["C3"]


def importlib_script():
    import importlib.util
    spec = importlib.util.spec_from_file_location("assessment_banks_script", ROOT / "scripts" / "assessment_banks.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


@needs_c3
def test_install_only_c3_verifies_hash_and_does_not_touch_other_files(tmp_path):
    script = importlib_script()
    src = tmp_path / "src"; src.mkdir(); shutil.copyfile(MAN_FILE, src / MAN_NAME)
    dest = tmp_path / "dest"; dest.mkdir()
    (dest / "EKAGRAAI_C1_ASSESSMENT_BANK_A_B_C_x_CONTENT_CANDIDATE.json").write_text("{}")
    assert script.main(["--manifest", str(MANIFEST), "--only-c3", "install", str(src), "--dest", str(dest)]) == 0
    assert (dest / MAN_NAME).read_bytes() == MAN_FILE.read_bytes() and (dest / "EKAGRAAI_C1_ASSESSMENT_BANK_A_B_C_x_CONTENT_CANDIDATE.json").read_text() == "{}"
    tampered = tmp_path / "t"; tampered.mkdir(); (tampered / MAN_NAME).write_bytes(MAN_FILE.read_bytes() + b" ")
    assert script.main(["--manifest", str(MANIFEST), "--only-c3", "install", str(tampered), "--dest", str(tmp_path / "d2")]) == 1


# =========================================================================== structure, contract transmission, isolation
@needs_c3
@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_bank_validates_and_freezes_as_four_mcq_plus_one_subjective(bank, set_id):
    assert cd.validate_candidate_bank(bank, "C3") == []
    package = cd.freeze_candidate_set(bank, C3_SHA, "C3", set_id)
    kinds = [(q["id"], q["type"]) for q in package["public"]["questions"]]
    assert kinds == [("MCQ1", "MCQ"), ("MCQ2", "MCQ"), ("MCQ3", "MCQ"), ("MCQ4", "MCQ"), ("SUB1", "SUBJECTIVE")]
    assert package["metadata"]["structure"] == {"mcq": 4, "subjective": 1} and package["metadata"]["bank_approved"] is False
    assert "PENDING_INDEPENDENT_HUMAN_APPROVAL" in package["metadata"]["bank_status"]
    assert all(len(q["options"]) == 4 for q in package["public"]["questions"] if q["type"] == "MCQ")


@needs_c3
def test_validator_rejects_a_c3_bank_with_wrong_mode_or_offline_keys_or_missing_contract(bank):
    for mutate, text in (
            (lambda c, k: c.update(assessment_mode="fixed_c3_relational_causal"), "assessment_mode"),
            (lambda c, k: c.pop("scoring_rule"), "scoring_rule"),
            (lambda c, k: c.update(output_schema="V05SubjectiveJudgment"), "output_schema"),
            (lambda c, k: c["scoring_rule"].update(formula="points = 1 if E3a else 0"), "rule R1"),
            (lambda c, k: c.update(offline_test_fixtures=[]), "offline material"),
            (lambda c, k: k.update(intended_outcome=2), "offline material"),
            (lambda c, k: k["observed_results"].update(failed_rows=[1, 2]), "exactly one failed row")):
        b = copy.deepcopy(bank)
        sub = b["sets"]["B"]["private"]["subjectives_resolved"][0]
        mutate(sub["contract"], sub["case"])
        issues = [i.reason for i in cd.validate_candidate_bank(b, "C3")]
        assert any(text in i for i in issues), (text, issues)


@needs_c3
@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_complete_item_contract_reaches_the_judge_unchanged(compiled, bank, set_id):
    content, payload, resolved, _ = _content(compiled, bank, set_id)
    source = bank["sets"][set_id]["private"]["subjectives_resolved"][0]
    assert payload["subjective_item"]["contract"] == source["contract"]                  # every key, every word
    assert payload["verified_scenario"] == source["case"]
    for key in c3.REQUIRED_CONTRACT_FIELDS:
        assert key in payload["subjective_item"]["contract"]
    assert payload["learner_response"] == "RESP-SUB1 learner text"
    assert payload["subjective_item"]["contract"]["scoring_rule"]["formula"] == c3.SCORING_FORMULA


@needs_c3
@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_no_fixture_calibration_or_intended_score_reaches_the_judge_or_the_frozen_snapshot(compiled, bank, set_id):
    content, payload, resolved, package = _content(compiled, bank, set_id)
    sub = bank["sets"][set_id]["private"]["subjectives_resolved"][0]
    secrets_ = [f["part1"]["answer_text"] for f in sub["offline_test_fixtures"] if f["part1"]["answer_text"]] + \
               [x["response_text"] for x in sub["offline_calibration_examples"]]
    fixture_ids = [f["id"] for f in sub["offline_test_fixtures"]]
    frozen_dump = json.dumps(package, ensure_ascii=False, sort_keys=True)
    for blob in (content, frozen_dump):
        assert not any(t in blob for t in secrets_ if len(t) > 20)
        assert not any(i in blob for i in fixture_ids)
        for word in ("offline_test_fixtures", "offline_calibration_examples", "developer_reference", "intended_outcome",
                     "intended_element_decisions", "expected_outcome", "scoring_test_cases"):
            assert word not in blob
    assert set(resolved) == {"contract", "case"}


@needs_c3
def test_payload_guard_refuses_offline_material(bank):
    package, resolved, prompt = _resolved(bank)
    for where, key in (("contract", "offline_test_fixtures"), ("case", "intended_outcome"), ("contract", "developer_reference")):
        polluted = copy.deepcopy(resolved); polluted[where][key] = ["x"]
        with pytest.raises(ValueError):
            c3.judge_messages({}, polluted, prompt, "answer")
    with pytest.raises(ValueError, match="offline"):
        c3.assert_payload_clean({"x": {"nested": {"offline_calibration_examples": 1}}})


# =========================================================================== structured output, backend recomputation
CASE_A = {"observed_results": {"failed_rows": [1], "failed_columns": [2]}}


def _out(**kw): return c3.V05C3ContractJudgment.model_validate(judged(**kw))


def test_a_consistent_output_passes_and_the_backend_score_is_recomputed():
    for kwargs, expected in ((dict(), 2), (dict(e3=(False, False, False)), 1), (dict(e2=[]), 1), (dict(e1=[], e2=[]), 0),
                             (dict(e1=[], e2=[], e3=(True, True, True)), 0), (dict(e1=[], e2=[], e3=(True, False, False)), 0)):
        out = _out(**kwargs)
        problems, score = c3.validate_judgment(out, CASE_A)
        assert problems == [] and score == expected == out.subjective_points
        stored = c3.persisted_payload(out, CASE_A)
        assert stored["subjective_points"] == expected and stored["judge_reported_points"] == expected and stored["backend"]["validated"] is True


@pytest.mark.parametrize("claimed", [0, 1])
def test_a_wrong_judge_score_is_never_trusted(claimed):
    out = _out(points=claimed)                                       # elements say 2; the Judge claims less
    problems, score = c3.validate_judgment(out, CASE_A)
    assert score == 2 and any("score does not follow" in p for p in problems)
    with pytest.raises(ValueError, match="rejected by the backend"):
        c3.validated(out, CASE_A)
    with pytest.raises(ValueError):
        c3.persisted_payload(out, CASE_A)


def test_e3a_alone_or_any_e3_combination_never_scores_one_and_elements_decide_the_score():
    assert all(c3.score_from_elements(False, False, a, b, c) == 0 for a, b, c in itertools.product((True, False), repeat=3))
    for e1, e2, a, b, c in itertools.product((True, False), repeat=5):
        assert c3.score_from_elements(e1, e2, a, b, c) == (2 if all((e1, e2, a, b, c)) else 1 if (e1 or e2) else 0)
    out = _out(e1=[], e2=[], e3=(True, True, True), points=1)         # E3a claimed to earn a point
    assert any("score does not follow" in p for p in c3.validate_judgment(out, CASE_A)[0])


def test_schema_is_strict_and_extends_the_base_judgment():
    assert issubclass(c3.V05C3ContractJudgment, V05SubjectiveJudgment) and set(V05SubjectiveJudgment.model_fields) == {"subjective_points", "reason"}
    base = judged()
    for mutate in (lambda d: d.update(extra=1), lambda d: d["elements"].pop("E3c"), lambda d: d["elements"]["E3a"].update(decision="maybe"),
                   lambda d: d["elements"]["E1"].update(cell_reading="fine"), lambda d: d.update(subjective_points=3)):
        d = copy.deepcopy(base); mutate(d)
        with pytest.raises(Exception):
            c3.V05C3ContractJudgment.model_validate(d)
    schema = c3.V05C3ContractJudgment.model_json_schema()
    def walk(n, p="$"):
        if isinstance(n, dict):
            if n.get("type") == "object" or "properties" in n:
                assert n.get("additionalProperties") is False and set(n.get("required", [])) == set(n.get("properties", {})), p
            for k, v in n.items(): walk(v, f"{p}.{k}")
        elif isinstance(n, list):
            for i, v in enumerate(n): walk(v, f"{p}[{i}]")
    walk(schema)


# =========================================================================== coordinates and parity
@pytest.mark.parametrize("names,status", [
    (["R1C1", "R3C4"], "ok"), (["r1c2", " R2C3 "], "ok"), (["R0C1"], "out_of_range"), (["R4C1"], "out_of_range"), (["R1C0"], "out_of_range"),
    (["R1C5"], "out_of_range"), (["R9C9"], "out_of_range"), (["R12"], "unreadable"), (["R1 C2"], "unreadable"), (["row1col2"], "unreadable"),
    (["R-1C2"], "unreadable"), ([""], "unreadable"), (["R1C1", "R1C1"], "duplicate"), ([], "empty"), (["R1C1", "R4C1", "R1C1"], "out_of_range")])
def test_cell_reading(names, status):
    assert c3.read_example(names)[0] == status


def test_parity_rules_match_an_independent_brute_force_over_all_4095_sets():
    cells = [(r, c) for r in (1, 2, 3) for c in (1, 2, 3, 4)]
    for mask in range(1, 1 << 12):
        s = [cells[k] for k in range(12) if mask >> k & 1]; names = [f"R{r}C{c}" for r, c in s]
        rows = [sum(1 for x in s if x[0] == r) for r in (1, 2, 3)]; cols = [sum(1 for x in s if x[1] == c) for c in (1, 2, 3, 4)]
        want1 = rows == [1 if r == 1 else 0 for r in (1, 2, 3)] or all((v % 2 == 1) == (i == 0) for i, v in enumerate(rows))
        want1 = all((v % 2 == 1) == (i == 0) for i, v in enumerate(rows)) and all((v % 2 == 1) == (i == 1) for i, v in enumerate(cols)) and set(s) != {(1, 2)}
        want2 = all(v % 2 == 0 for v in rows + cols)
        assert c3.e1_valid(names, 1, 2) == want1 and c3.e2_valid(names) == want2


@pytest.mark.parametrize("field,names,reading", [
    ("e2", ["R1C1", "R1C2", "R4C1", "R4C2"], "valid_names"), ("e2", ["R1C1", "R1C5", "R2C1", "R2C5"], "valid_names"),
    ("e2", ["R1C1", "R1C1", "R2C1", "R2C1"], "valid_names"), ("e1", ["R1C2", "R2C3"], "valid_names"), ("e1", ["R1C2"], "valid_names")])
def test_backend_rejects_satisfied_decisions_that_the_recount_disproves(field, names, reading):
    kw = {field: names, f"{field}_decision": "satisfied", f"{field}_reading": reading, "points": None, "classification": "none"}
    kw["points"] = 2
    problems, _ = c3.validate_judgment(_out(**kw), CASE_A)
    assert problems, kw


def test_backend_checks_the_reading_label_and_unreadable_cells_force_a_hold():
    out = _out(e2=["R1C1", "R1C2", "R4C1", "R4C2"], e2_reading="out_of_range", points=None, classification="none")
    assert any("disagrees" in p or "classification" in p for p in c3.validate_judgment(out, CASE_A)[0])       # null without a classification
    ok = _out(e2=["R1C1", "R1C2", "R4C1", "R4C2"], e2_reading="out_of_range")                                  # scored, not held
    assert c3.validate_judgment(ok, CASE_A) == ([], 1)
    mislabelled = _out(e2=["R1C1", "R1C2", "R4C1", "R4C2"], e2_reading="valid_names")
    assert any("cell_reading" in p for p in c3.validate_judgment(mislabelled, CASE_A)[0])
    unreadable = _out(e1=["R12", "R2C2"], e1_reading="unreadable", points=None, classification="none")
    assert any("held as ambiguous" in p for p in c3.validate_judgment(unreadable, CASE_A)[0])
    held = _out(e1=["R12", "R2C2"], e1_reading="unreadable", classification="ambiguous_or_unreadable_evidence", parts=("part2",))
    assert c3.validate_judgment(held, CASE_A) == ([], None)


def test_hold_consistency_rules():
    assert any("null" in p for p in c3.validate_judgment(_out(points=None), CASE_A)[0])
    assert any("parts" in p for p in c3.validate_judgment(_out(classification="contradictory_examples", parts=()), CASE_A)[0])
    assert any("score is null" in p for p in c3.validate_judgment(_out(points=2, classification="contradictory_conclusions", parts=("part1",)), CASE_A)[0])
    assert c3.validate_judgment(_out(classification="contradictory_conclusions", parts=("part1", "part2")), CASE_A) == ([], None)


def test_case_must_define_exactly_one_failed_row_and_column():
    for bad in ({}, {"observed_results": {"failed_rows": [1, 2], "failed_columns": [2]}}, {"observed_results": {"failed_rows": [4], "failed_columns": [2]}},
                {"observed_results": {"failed_rows": [True], "failed_columns": [2]}}):
        with pytest.raises(ValueError):
            c3.failed_checks(bad)


# =========================================================================== end to end (scripted Judge; no provider)
@needs_c3
def test_end_to_end_full_credit_persists_element_decisions_but_not_evidence_in_the_evaluation_row(env):
    session, item = _run(env, [judged()])
    assert item.frozen_schema_version == cd.COUNT_DRIVEN_SCHEMA and len(item.frozen_public_snapshot["questions"]) == 5
    response, row = evaluation(env, session)
    assert (row.status, row.mcq_score, row.subjective_score, row.passed) == ("FINALIZED", 4, 2, None)
    only = row.judge_findings["items"][0]
    assert (only["id"], only["status"], only["points"]) == ("SUB1", "SCORED", 2)
    detail = only["contract_detail"]
    assert detail["backend_validated"] is True and detail["scoring_rule"] == "R1" and detail["validator_version"] == c3.VALIDATOR_VERSION
    assert {k: v["decision"] for k, v in detail["elements"].items()} == {"E1": "satisfied", "E2": "satisfied", "E3a": "satisfied", "E3b": "satisfied", "E3c": "satisfied"}
    assert detail["contradiction"]["classification"] == "none" and detail["elements"]["E1"]["cell_reading"] == "valid_names"
    assert EV not in json.dumps(row.judge_findings) and "cells_read" not in json.dumps(row.judge_findings)       # no evidence text in the evaluation row
    call = env.db.scalar(select(LLMCall).where(LLMCall.purpose == "JUDGE"))
    assert call.status == "SUCCEEDED" and call.parsed_response["backend"]["validated"] is True
    assert call.parsed_response["elements"]["E1"]["evidence"] == EV and call.parsed_response["subjective_points"] == 2   # evidence only in the protected call record
    assert call.request_payload["schema_name"] == c3.SCHEMA_NAME
    text = env.client.get("/session").text
    assert EV not in text and "Assessment complete" in text


@needs_c3
def test_end_to_end_judge_request_is_complete_blind_and_clean(env):
    _run(env, [judged()])
    content = env.state.llm.calls[0]["content"]
    assert len(env.state.llm.calls) == 1 and "C3 contract-driven item" in content and "RESP-SUB1" in content
    item_bank = json.loads(C3_FILE.read_bytes())["sets"]["A"]["private"]["subjectives_resolved"][0]
    payload = json.loads(content.split(MARK, 1)[1].split("\n\n[OUTPUT_SCHEMA]", 1)[0])
    assert payload["subjective_item"]["contract"] == item_bank["contract"]
    assert not any(f["id"] in content for f in item_bank["offline_test_fixtures"])
    assert not any(q["stem"] in content for q in env.db.scalar(select(__import__("solo_harness.db.models", fromlist=["AssessmentInstance"]).AssessmentInstance)).frozen_public_snapshot["questions"] if q["type"] == "MCQ")


@needs_c3
@pytest.mark.parametrize("kwargs,expected", [
    (dict(e1=[], e2=[], e3=(True, True, True)), 0),                                          # applied Part 1, no valid example: recorded, not scored
    (dict(e1=[], e2=[], e3=(True, False, False)), 0),                                        # E3a alone never scores
    (dict(e1=ALT, e2=[], e3=(False, False, False)), 1),
    (dict(e1=[], e2=UND, e3=(False, False, False)), 1),
    (dict(e1=["R1C2", "R2C3"], e2=UND, e3=(True, True, True)), 1),                           # ordinary wrong Part 2: Part 3 credit preserved, not held
    (dict(e1=ALT, e2=["R1C1", "R1C2", "R4C1", "R4C2"], e2_reading="out_of_range"), 1),      # out-of-range cell: invalid example, scored, not held
    (dict(e1=[], e2=[], e3=(False, False, False)), 0)])                                      # missing evidence: scored 0, never held
def test_end_to_end_ordinary_wrong_and_missing_answers_are_scored_never_held(env, kwargs, expected):
    session, _ = _run(env, [judged(**kwargs)])
    response, row = evaluation(env, session)
    only = row.judge_findings["items"][0]
    assert (only["status"], only["points"], row.status, row.subjective_score) == ("SCORED", expected, "FINALIZED", expected)
    call = env.db.scalar(select(LLMCall).where(LLMCall.purpose == "JUDGE"))
    assert call.error_class is None


@needs_c3
@pytest.mark.parametrize("classification,parts", [("contradictory_conclusions", ("part1", "part2")), ("contradictory_examples", ("part2",)),
                                                  ("ambiguous_or_unreadable_evidence", ("part2",))])
def test_end_to_end_contradictory_evidence_is_a_review_hold_never_zero(env, classification, parts):
    session, _ = _run(env, [judged(classification=classification, parts=parts)])
    response, row = evaluation(env, session)
    only = row.judge_findings["items"][0]
    assert only["status"] == "REVIEW_HOLD" and only["points"] is None and row.subjective_score is None and row.status == "REVIEW_HOLD"
    assert only["contract_detail"]["contradiction"] == {"classification": classification, "parts": list(parts), "retraction_applied": False}
    call = env.db.scalar(select(LLMCall).where(LLMCall.purpose == "JUDGE"))
    assert call.error_class == "REVIEW_HOLD" and call.status == "SUCCEEDED"
    assert "review" in env.client.get("/session").text.lower() and EV not in env.client.get("/session").text


@needs_c3
@pytest.mark.parametrize("bad", [
    judged(points=1),                                                                              # score does not follow from the elements
    judged(points=None),                                                                           # hold without a classification
    judged(e2=["R1C1", "R1C2", "R4C1", "R4C2"], e2_reading="valid_names", e2_decision="satisfied", points=2),   # out-of-range cells declared valid
    judged(e1=["R1C2", "R2C3"], e1_decision="satisfied", points=2),                                # parity violation declared valid
    {"subjective_points": 2, "reason": "two-field legacy output"}])                                # the old two-field shape is not accepted for this mode
def test_end_to_end_inconsistent_judge_output_is_rejected_and_never_scored(env, bad, caplog):
    caplog.set_level(logging.DEBUG)
    session, _ = _run(env, [bad, bad, bad, bad])
    response, row = evaluation(env, session)
    call = env.db.scalars(select(LLMCall).where(LLMCall.purpose == "JUDGE").order_by(LLMCall.started_at.desc())).first()
    assert call.status == "INVALID_OUTPUT" and call.error_class == "VALIDATION_FAILURE"
    assert EV not in (call.error_message or "")
    if row is not None:
        assert row.subjective_score is None and all(i["status"] != "SCORED" for i in row.judge_findings["items"])
    assert EV not in caplog.text and "RESP-SUB1" not in caplog.text                                # no learner text or evidence in ordinary logs


@needs_c3
def test_end_to_end_held_item_keeps_the_hold_and_never_becomes_a_score(env):
    session, item = _run(env, [judged(classification="contradictory_examples", parts=("part2",))])
    _, row = evaluation(env, session)
    assert row.status == "REVIEW_HOLD" and row.subjective_score is None
    assert row.judge_findings["items"][0]["status"] == "REVIEW_HOLD" and row.judge_findings["complete"] is False


# =========================================================================== isolation of the other modes
@needs_c3
def test_c3_without_opt_in_uses_the_legacy_three_plus_one_bank(env):
    env.settings.count_driven_optin_sections = ""
    session = launch(env, "C3", "A")
    item = frozen(env, session)
    assert item.frozen_schema_version == "v051.fixed.1" and not cd.is_count_driven(item)
    assert len(item.frozen_public_snapshot["mcqs"]) == 3 and item.frozen_public_snapshot["subjective"]["id"] == "SUB1"


@needs_c3
@pytest.mark.parametrize("section", ["C1", "C2"])
def test_opting_in_c3_does_not_change_c1_c2(env, section):
    env.settings.count_driven_optin_sections = "C3"
    item = frozen(env, launch(env, section, "A"))
    assert item.frozen_schema_version == cd.COUNT_DRIVEN_SCHEMA and len(item.frozen_public_snapshot["questions"]) == 8
    assert item.frozen_metadata_snapshot["structure"] == {"mcq": 6, "subjective": 2}


@needs_c3
def test_opting_in_c3_does_not_change_c4(env):
    env.settings.count_driven_optin_sections = "C3"
    item = frozen(env, launch(env, "C4", "A"))
    assert item.frozen_schema_version == "v051.fixed.1" and not cd.is_count_driven(item)


@needs_c3
def test_c1_judge_still_uses_the_two_field_schema_when_c3_is_opted_in(env):
    env.settings.count_driven_optin_sections = "C3"
    session = launch(env, "C1", "A")
    item = frozen(env, session)
    env.state.llm = JudgeLLM({"SUB1": [{"subjective_points": 2, "reason": "ok"}], "SUB2": [{"subjective_points": 1, "reason": "ok"}]})
    assert post(env, full_post(env, item)).status_code == 200
    calls = env.db.scalars(select(LLMCall).where(LLMCall.purpose == "JUDGE")).all()
    assert len(calls) == 2 and {c.request_payload["schema_name"] for c in calls} == {"V05SubjectiveJudgment"}
    _, row = evaluation(env, session)
    assert row.subjective_score == 3 and all("contract_detail" not in i for i in row.judge_findings["items"])


@needs_c3
def test_master_console_c3_launch_requires_the_opt_in(env):
    env.settings.count_driven_optin_sections = "C3"
    item = frozen(env, launch(env, "C3", "B"))
    assert cd.is_count_driven(item) and item.frozen_metadata_snapshot["fixed_set_id"] == "B"
    assert item.frozen_metadata_snapshot["fixed_bank_source_hash"] == C3_SHA
