"""scripts/dev_mock_judge.py: the deterministic local Judge for the dev walkthrough must stay consistent with the C3 contracts
(R1 = V1.6, R2 = V1.7) and with the backend validator, and must never fabricate evidence. No provider or model is called."""
import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_c3_contract_driven import MARK, _content, compiled   # noqa: F401  (compiled is a fixture)
from test_c3_v17 import V16_FILE, V17_FILE, _fx, bank as bank17   # noqa: F401  (bank17 is a fixture)

from solo_harness.runtime import c3_contract_judge as c3

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("dev_mock_judge", ROOT / "scripts" / "dev_mock_judge.py")
mock = importlib.util.module_from_spec(spec); spec.loader.exec_module(mock)
needs_both = pytest.mark.skipif(not (V16_FILE.is_file() and V17_FILE.is_file()), reason="private C3 V1.6/V1.7 banks are not installed")


def _payload(bank, sid, response):
    sub = bank["sets"][sid]["private"]["subjectives_resolved"][0]
    return {"subjective_item": {"prompt": bank["sets"][sid]["public"]["subjectives"][0]["prompt"], "contract": sub["contract"]}, "verified_scenario": sub["case"], "learner_response": response}, sub["case"]


def _check(bank, sid, response, rule):
    payload, case = _payload(bank, sid, response); out = mock.build(payload)
    model = c3.V05C3ContractJudgment.model_validate(out)
    problems, score = c3.validate_judgment(model, case, {"rule": rule, "response": response, "prompt": payload["subjective_item"]["prompt"]})
    return out, problems, score


@pytest.fixture(scope="module")
def bank16():
    return json.loads(V16_FILE.read_bytes())


# ============================================================================================= R1 (V1.6)
@needs_both
@pytest.mark.parametrize("sid", "ABC")
@pytest.mark.parametrize("text,points", [("FULL answer", 2), ("PARTIAL answer", 1), ("nothing useful", 0), ("HOLD this", None)])
def test_r1_markers_still_produce_valid_output_with_null_r2_fields(bank16, sid, text, points):
    out, problems, score = _check(bank16, sid, text, "R1")
    assert problems == [] and score == points and out["subjective_points"] == points
    assert out["mechanism"] is None and out["number_conclusion"] is None


@needs_both
def test_r1_output_missing_the_required_nullable_fields_is_rejected(bank16):
    payload, _ = _payload(bank16, "A", "FULL answer"); out = mock.build(payload)
    for key in ("mechanism", "number_conclusion"):
        broken = copy.deepcopy(out); broken.pop(key)
        with pytest.raises(Exception):
            c3.V05C3ContractJudgment.model_validate(broken)


@needs_both
def test_r1_with_r2_fields_present_is_rejected_by_the_backend(bank17):
    out, _, _ = _check(bank17, "A", "x", "R2"); payload, case = _payload(bank17, "A", "x")
    problems, _ = c3.validate_judgment(c3.V05C3ContractJudgment.model_validate(dict(out, mechanism=_fx(bank17, "A", 1)["intended_judgment"]["mechanism"])), case, {"rule": "R1"})
    assert any("only valid under rule R2" in p for p in problems)


# ============================================================================================= R2 (V1.7)
@needs_both
@pytest.mark.parametrize("sid", "ABC")
def test_r2_mock_reproduces_every_fixture_outcome_and_the_backend_accepts_each_output(bank17, sid):
    for n in range(1, 13):
        f = _fx(bank17, sid, n)
        out, problems, score = _check(bank17, sid, f["response_text"], "R2")
        assert problems == [] and score == f["intended_score"] == out["subjective_points"], (f["id"], problems, score)


@needs_both
@pytest.mark.parametrize("sid", "ABC")
def test_r2_scenarios_valid_partial_invalid_and_hold(bank17, sid):
    got = {name: _check(bank17, sid, _fx(bank17, sid, n)["response_text"], "R2")[2] for name, n in
           (("valid", 1), ("valid_without_cells", 3), ("partial_cells_only", 2), ("invalid", 4), ("keywords", 6), ("contradictory", 11), ("blank", 12))}
    assert got == {"valid": 2, "valid_without_cells": 2, "partial_cells_only": 1, "invalid": 0, "keywords": 1, "contradictory": None, "blank": 0}
    assert _check(bank17, sid, "HOLD", "R2")[2] is None and _check(bank17, sid, "", "R2")[2] == 0


@needs_both
@pytest.mark.parametrize("sid", "ABC")
def test_r2_quotes_are_always_verbatim_learner_text_never_the_question(bank17, sid):
    prompt = bank17["sets"][sid]["public"]["subjectives"][0]["prompt"]
    for n in range(1, 13):
        f = _fx(bank17, sid, n); out = mock.build(_payload(bank17, sid, f["response_text"])[0]); resp = mock._toks(f["response_text"])
        quotes = [out["mechanism"][k]["quote"] for k in ("toggle", "cancel")] + [x["quote"] for x in out["mechanism"]["applied"]]
        for q in filter(None, quotes):
            assert " %s " % mock._toks(q) in " %s " % resp, (f["id"], q)
            if q in (out["mechanism"]["toggle"]["quote"], out["mechanism"]["cancel"]["quote"]):
                assert " %s " % mock._toks(q) not in " %s " % mock._toks(prompt)
    only_question = mock.build(_payload(bank17, sid, "4. What does one flipped bit do to the check of its own row and the check of its own column?")[0])
    assert only_question["mechanism"]["explained"] == "not_satisfied" and only_question["subjective_points"] == 0


@needs_both
def test_a_paraphrased_genuine_explanation_is_credited_with_its_own_words(bank17):
    text = ("1. R1 and C2 failed, so each holds an odd number of flipped bits; whether R1C2 itself flipped stays open, and only the instructor, who has the sent grid, can say.\n"
            "2. I cannot conclude exactly one bit flipped, since three flips can leave the same checks.\n3. I cannot conclude that no bit flipped, since an even pattern passes.\n"
            "4. When a bit flips, its row check and its column check both change and nothing else does. Flipping two bits in the same row changes that row twice, so it passes again. "
            "R1 holds 1 flip so it fails; C2 holds 1 flip so it fails; R2 holds 2 flips so it passes.")
    out, problems, score = _check(bank17, "A", text, "R2")
    assert problems == [] and score == 2 and out["mechanism"]["toggle"]["quote"] in text and out["mechanism"]["cancel"]["quote"] in text


@needs_both
def test_a_contradictory_count_response_is_not_credited_as_application(bank17):
    f = _fx(bank17, "A", 9); out, problems, score = _check(bank17, "A", f["response_text"], "R2")
    assert problems == [] and score == 1 and out["mechanism"]["applied_decision"] == "not_satisfied"


# ============================================================================================= the backend still rejects fabricated mock output
@needs_both
@pytest.mark.parametrize("path,value,expect", [
    (("mechanism", "toggle", "quote"), "A single flipped bit always changes exactly one row check and exactly one column check.", "not found verbatim"),
    (("mechanism", "cancel", "quote"), "Two flips in one row cancel each other so the whole pattern passes unseen by anything.", "not found verbatim"),
])
def test_fabricated_quotes_in_mock_output_are_rejected(bank17, path, value, expect):
    f = _fx(bank17, "A", 1); payload, case = _payload(bank17, "A", f["response_text"]); out = mock.build(payload)
    node = out
    for key in path[:-1]: node = node[key]
    node[path[-1]] = value
    problems, _ = c3.validate_judgment(c3.V05C3ContractJudgment.model_validate(out), case, {"rule": "R2", "response": f["response_text"], "prompt": payload["subjective_item"]["prompt"]})
    assert any(expect in p for p in problems), problems


# ============================================================================================= real request shape, as the HTTP handler parses it
@needs_both
@pytest.mark.parametrize("which", ["v16", "v17"])
def test_mock_parses_the_real_judge_request_and_answers_it_validly(compiled, bank16, bank17, which):
    bank, rule = (bank16, "R1") if which == "v16" else (bank17, "R2")
    response = "FULL answer" if which == "v16" else _fx(bank17, "A", 1)["response_text"]
    content, _, resolved, _ = _content(compiled, bank, "A", response)
    payload = json.loads(content.split(MARK, 1)[1].split("\n\n[OUTPUT_SCHEMA]", 1)[0])       # exactly what the HTTP handler does
    out = mock.build(payload)
    problems, score = c3.validate_judgment(c3.V05C3ContractJudgment.model_validate(out), resolved["case"], {"rule": rule, "response": response, "prompt": payload["subjective_item"]["prompt"]})
    assert problems == [] and score == 2


@needs_both
def test_fabricated_line_claim_quotes_are_never_counted(bank17):
    f = _fx(bank17, "A", 1); payload, case = _payload(bank17, "A", f["response_text"]); prompt = payload["subjective_item"]["prompt"]
    ctx = {"rule": "R2", "response": f["response_text"], "prompt": prompt}
    one = mock.build(payload); one["mechanism"]["applied"][0]["quote"] = "R1 holds 1 flip so it fails and the learner never said this"
    r, c = c3.failed_checks(case); model = c3.V05C3ContractJudgment.model_validate(one)
    counted = c3.verified_applied(model.mechanism.applied, r, c, None, None, f["response_text"], prompt)
    assert len(counted) == len(model.mechanism.applied) - 1 and model.mechanism.applied[0] not in counted     # the invented claim is excluded, the rest still count
    every = mock.build(payload)
    for x in every["mechanism"]["applied"]: x["quote"] = x["quote"] + " and the learner never said this"
    problems, _ = c3.validate_judgment(c3.V05C3ContractJudgment.model_validate(every), case, ctx)
    assert any("applied_decision disagrees" in p for p in problems)
