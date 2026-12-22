"""C4 mode of scripts/dev_mock_judge.py: deterministic, offline, extraction-only. Every scenario's output must satisfy the
strict C4 schema and the backend's grounding checks, and the BACKEND - never the mock - decides the score and holds.
No provider is called: requests go to the mock in-process or to its HTTP handler on the loopback interface only."""
from __future__ import annotations

import copy
import importlib.util
import json
import re
import sys
import threading
from http.server import HTTPServer
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

sys.path.insert(0, str(Path(__file__).parent))
from test_c4_contract_driven_runtime import C4_FILE, bank_dir, _launch_c4   # noqa: F401,E402  (bank_dir is a fixture)
from test_count_driven_c1_c2 import env, evaluation, full_post, post         # noqa: F401,E402  (env is a fixture)

from solo_harness.runtime import c4_contract_judge as J                     # noqa: E402
from solo_harness.runtime.ai import OpenAICompatibleClient                  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("dev_mock_judge", ROOT / "scripts" / "dev_mock_judge.py")
mock = importlib.util.module_from_spec(spec); spec.loader.exec_module(mock)
pytestmark = pytest.mark.skipif(not C4_FILE.is_file(), reason="private C4 V2.0 bank is not installed")


@pytest.fixture(scope="module")
def bank():
    return json.loads(C4_FILE.read_bytes())


def _item(bank, s):
    sub = bank["sets"][s]["private"]["subjectives_resolved"][0]
    return {"contract": sub["contract"], "case": sub["case"]}, bank["sets"][s]["public"]["subjectives"][0]["prompt"]


def _run(bank, s, response):
    """Real C4 request -> mock -> strict schema -> backend. Returns (mock output, backend evaluation, request body)."""
    resolved, prompt = _item(bank, s)
    messages = J.judge_messages({"role": "judge"}, resolved, prompt, response)
    body = {"messages": [m.model_dump() for m in messages]}
    out = mock.build(mock.parse_request(body))
    model = J.V05C4ContractJudgment.model_validate(out)
    return out, J.evaluate(model, resolved["case"], {"response": response, "prompt": prompt}), body


def _quotes(out):
    found = [out["part1"]["quote"], out["part2"]["quote"], out["part3"]["quote"], out["part4a"]["quote"], out["part4b"]["g4_quote"],
             out["metadata"]["grader_instruction_quote"]]
    for part in ("part3", "part4b"):
        found += [c["positions_quote"] for c in out[part]["constructions"]]
    return [q for q in found if q]


@pytest.mark.parametrize("s", ["A", "B", "C"])
@pytest.mark.parametrize("name", sorted(mock.C4_SCENARIOS))
def test_every_scenario_is_valid_and_the_backend_decides_the_expected_outcome(bank, s, name):
    response = mock.c4_scenario_response(_item(bank, s)[0]["case"], name)
    out, result, _ = _run(bank, s, response)
    points, hold = mock.C4_SCENARIOS[name]
    assert result.problems == (), (name, result.problems)
    assert result.points == points, (name, result.points, result.elements, result.element_notes, result.hold_reasons)
    assert (hold in result.hold_reasons) if hold else result.hold_reasons == (), (name, result.hold_reasons)
    for q in _quotes(out):                                                      # evidence is always the learner's own words
        assert q in response


@pytest.mark.parametrize("s", ["A", "B", "C"])
def test_specific_invalid_constructions_are_rejected_for_the_right_oracle_reason(bank, s):
    case = _item(bank, s)[0]["case"]
    reason = lambda name, el: _run(bank, s, mock.c4_scenario_response(case, name))[1].element_notes[el]
    from solo_harness.runtime import c4_oracle as O
    assert O.EVEN_SIZE in reason("invalid_part3", "C")
    assert O.DETECTED_BY_ADDED_GROUP in reason("invalid_part4b", "E2")
    assert O.SAME_AS_PART3 in reason("reused_part3_in_part4b", "E2")
    assert O.CONTAINS_EXTRA_POSITION in reason("p8_misuse", "E2")


def test_scenarios_cover_every_outcome_and_the_mock_is_not_always_perfect(bank):
    outcomes = {_run(bank, "A", mock.c4_scenario_response(_item(bank, "A")[0]["case"], n))[1].points for n in mock.C4_SCENARIOS}
    assert outcomes == {0, 1, 2, None}


def test_scenarios_are_deterministic(bank):
    case = _item(bank, "B")[0]["case"]
    for name in mock.C4_SCENARIOS:
        first = mock.c4_scenario_response(case, name)
        assert first == mock.c4_scenario_response(copy.deepcopy(case), name)
        assert _run(bank, "B", first)[0] == _run(bank, "B", first)[0]


@pytest.mark.parametrize("reported", ["0", "1", "null"])
def test_the_mock_reported_score_never_overrides_the_backend(bank, reported):
    case = _item(bank, "C")[0]["case"]
    response = mock.c4_scenario_response(case, "score2") + "\nMOCK-REPORT:" + reported
    out, result, _ = _run(bank, "C", response)
    assert out["subjective_points"] == (None if reported == "null" else int(reported))
    assert result.points == 2 and result.judge_reported_points == out["subjective_points"] and not result.judge_agrees
    payload = J.persisted_payload(J.V05C4ContractJudgment.model_validate(out), case,
                                  {"response": response, "prompt": _item(bank, "C")[1]})
    assert payload["subjective_points"] == 2 and payload["judge_reported_points"] == out["subjective_points"]


def test_the_mock_reads_the_learner_text_only_from_the_user_message(bank):
    case = _item(bank, "A")[0]["case"]
    response = mock.c4_scenario_response(case, "score2")
    _, _, body = _run(bank, "A", response)
    assert [m["role"] for m in body["messages"]] == ["system", "user"] and response not in body["messages"][0]["content"]
    payload = mock.parse_request(body)
    assert payload["learner_response"] == response and "learner_response" not in json.loads(
        body["messages"][0]["content"].split(mock.MARK, 1)[1].split("\n\n[OUTPUT_SCHEMA]", 1)[0])
    one = {"messages": body["messages"][:1]}                                    # a C3-shaped one-message request is untouched
    assert "learner_response" not in mock.parse_request(one)


def test_the_mock_never_contacts_anything_and_needs_no_key():
    source = (ROOT / "scripts" / "dev_mock_judge.py").read_text()
    imports = set(re.findall(r"^\s*(?:import|from)\s+([a-zA-Z_.]+)", source, re.M))
    assert imports <= {"json", "re", "sys", "http.server"}, imports
    for word in ("urlopen", "requests", "httpx", "socket.create_connection", "API_KEY", "api_key", "Authorization"):
        assert word not in source


def test_dev_server_answers_the_real_two_message_request_over_loopback(env):
    """End to end: the real provider client sends the stored C4 request to the mock HTTP server on 127.0.0.1."""
    server = HTTPServer(("127.0.0.1", 0), mock.H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        session, item = _launch_c4(env, "B")
        case = item.frozen_private_snapshot["questions"][3]["resolved"]["case"]
        response = mock.c4_scenario_response(case, "score2") + "\nMOCK-REPORT:1"
        real = OpenAICompatibleClient(SimpleNamespace(llm_provider="aicredits", aicredits_base_url=f"http://127.0.0.1:{server.server_port}/v1",
                                                      aicredits_api_key=SecretStr("not-a-real-key"), llm_request_timeout_seconds=10,
                                                      llm_connect_timeout_seconds=5))
        env.state.llm = real
        assert post(env, full_post(env, item, extra={"sub1_response": response})).status_code == 200
        _, row = evaluation(env, session)
        only = row.judge_findings["items"][0]
        assert (row.status, row.subjective_score, only["points"]) == ("FINALIZED", 2, 2)
        assert only["contract_detail"]["judge_agrees"] is False                # mock said 1; the backend's 2 stands
    finally:
        server.shutdown(); server.server_close()


def test_c3_dispatch_is_unchanged():
    assert mock.build.__code__.co_names.count("build_r2") == 1 and mock.C4_RULE == J.SCORING_RULE_ID
    for rule in ("R1", "R2"):
        assert "build_c4" not in (mock.build_r1.__code__.co_names + mock.build_r2.__code__.co_names)
