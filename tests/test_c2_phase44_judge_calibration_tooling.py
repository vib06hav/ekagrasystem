"""Phase 4.4: the Judge-calibration TOOLING (reference set, offline prompts, analysis, approval-gated runner).  Deterministic; no provider is contacted.
These tests validate the tooling and the reference labels' internal consistency; they are NOT calibration results (no real model has been run)."""
import hashlib
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/research"))
import judge_calibration as jc  # noqa: E402

REF = jc.build_reference()
ITEMS = {i["item_id"]: i for i in REF["items"]}


def test_reference_set_shape_and_provenance():
    assert len(REF["items"]) == 41 and REF["synthetic"] is True and all(i["synthetic"] for i in REF["items"])
    assert {i["set_id"] for i in REF["items"]} == {"A", "B", "C"} and len(ITEMS) == 41
    cats = {i["category"] for i in REF["items"]}
    assert cats == {"fully_correct", "correct_incomplete_explanation", "partially_correct", "partial_credit_boundary", "correct_conclusion_incorrect_reasoning",
                    "incorrect_conclusion", "common_misconception", "ambiguous", "irrelevant", "empty", "terminology_without_understanding", "unconventional_wording_correct"}
    assert {i["reference_score"] for i in REF["items"]} == {0, 1, 2} and "inter-rater" in REF["reviewers"]
    assert REF["bank_file_sha256"] == "43c737592c17ba97a3d3263e0449345d8e66fbe2677b938e3adc4aeed792f7c4"
    assert json.dumps(jc.build_reference(), sort_keys=True) == json.dumps(REF, sort_keys=True)                      # reproducible


@pytest.mark.parametrize("suffix,expected", [("F1", 2), ("F2", 2), ("U1", 2), ("I1", 1), ("I2", 1), ("P1", 1), ("P2", 0), ("PC1", 1), ("W1", 0), ("W2", 0),
                                              ("X1", 0), ("A1", 0), ("R1", 0), ("E1", 0), ("T1", 0), ("T2", 0), ("M2", 0)])
def test_reference_scores_follow_the_frozen_rubric(suffix, expected):
    assert ITEMS[f"SYN-C2-A-{suffix}"]["reference_score"] == expected


def test_ambiguous_by_rubric_items_carry_an_acceptable_set_and_say_why():
    amb = [i for i in REF["items"] if i["rubric_ambiguous"]]
    assert {i["item_id"].split("-")[-1] for i in amb} == {"P3", "X2", "M1", "M3", "PC1"}
    assert all(i["reference_score"] == 1 and i["reference_rationale"] and i["acceptable_scores"] in ([0, 1], [1, 2]) for i in amb)


@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_correct_sentences_state_the_oracle_facts_of_their_own_set(set_id):
    bank = json.loads(jc.BANK.read_text(encoding="utf-8"))
    oracle = jc.oracle_of(bank, set_id)
    text = ITEMS[f"SYN-C2-{set_id}-" + ("F2" if set_id == "C" else "F1")]["response_text"]
    for kind in jc.KINDS:
        g = jc.groups(oracle[kind])
        assert all(cell in text for cell in g["cells"]) and all(x in text for x in g["failed_rows"] + g["failed_cols"]), (set_id, kind)
    assert "still passes" in text


def test_empty_and_irrelevant_items_are_scored_zero_not_null():
    for suffix in ("E1", "E2", "R1", "R2"):
        item = ITEMS[f"SYN-C2-A-{suffix}"]
        assert item["reference_score"] == 0 and item["expected_abstention"] is False


def test_prompts_are_built_offline_blind_and_hash_stable():
    snaps = jc.prompt_snapshots(REF)
    assert len(snaps) == 41 and len({(i['set_id'], i['response_text']) for i in REF['items']}) == 41                       # no duplicate (set, response)
    again = jc.prompt_snapshots(REF)
    assert [s["prompt_sha256"] for s in snaps] == [s["prompt_sha256"] for s in again]
    text = "\n".join(m["content"] for m in snaps[0]["messages"])
    item = REF["items"][0]
    assert item["response_text"][:60] in text and "[V051_BLIND_SUBJECTIVE_JUDGE_CONTEXT]" in text
    for leak in ("calibration_examples", "reference_answer_for_calibration_only", "correct_option_id", "reference_score", "acceptable_scores"):
        assert leak not in text.rsplit("[V051_BLIND_SUBJECTIVE_JUDGE_CONTEXT]", 1)[1].split("[OUTPUT_SCHEMA]")[0], leak


def mock_raw(fn):
    return [{"item_id": i["item_id"], "parsed_score": fn(i)} for i in REF["items"]]


def test_analysis_of_a_perfect_mock_judge_and_of_biased_mock_judges():
    perfect = jc.analyze(REF, mock_raw(lambda i: i["reference_score"]))
    assert perfect["exact_agreement_pct"] == 100.0 and perfect["over_scored"] == perfect["under_scored"] == 0 and perfect["significant_mismatches"] == []
    lenient = jc.analyze(REF, mock_raw(lambda i: min(2, i["reference_score"] + 1)))
    assert lenient["over_scored"] > 0 and lenient["under_scored"] == 0 and lenient["false_positive_rate_pass_threshold_pct"] == 100.0
    harsh = jc.analyze(REF, mock_raw(lambda i: max(0, i["reference_score"] - 1)))
    assert harsh["under_scored"] > 0 and harsh["false_negative_rate_pass_threshold_pct"] > 0
    messy = jc.analyze(REF, mock_raw(lambda i: None if i["category"] == "ambiguous" else ("INVALID" if i["category"] == "empty" else i["reference_score"])))
    assert messy["abstentions_null"] == 2 and messy["invalid_outputs"] == 4
    assert set(perfect["confusion_matrix_reference_by_judge"]) == {"0", "1", "2"} and "fully_correct" in perfect["per_category"]


# ------------------------------------------------------------------------------------------------------- the execution gate (no network)
@pytest.fixture
def no_network(monkeypatch):
    import urllib.request

    def boom(*a, **k):
        raise AssertionError("a network call was attempted")
    monkeypatch.setattr(urllib.request, "urlopen", boom)


def approval(tmp_path, **over):
    manifest = tmp_path / "docs/audits/c2/phase4_4/C2_PROVIDER_EXECUTION_MANIFEST.md"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text("manifest text", encoding="utf-8")
    data = {"approved": True, "approved_by": "owner", "manifest_sha256": hashlib.sha256(b"manifest text").hexdigest(), "provider_base_url": "http://127.0.0.1:1",
            "model": "m", "credential_env_var": "TEST_ONLY_CALIBRATION_KEY", "max_calls": 100, "max_budget_usd": 1, **over}
    path = tmp_path / "approval.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_the_runner_refuses_without_a_valid_owner_approval_before_any_network_use(tmp_path, monkeypatch, no_network):
    monkeypatch.setattr(jc, "ROOT", tmp_path)
    with pytest.raises(SystemExit, match="no owner approval"):
        jc.run(tmp_path / "missing.json", REF, tmp_path / "out")
    for over, text in (({"approved": False}, "not approved"), ({"manifest_sha256": "0" * 64}, "does not match"), ({"max_calls": 5}, "more calls"),
                       ({"credential_env_var": "TEST_ONLY_CALIBRATION_KEY"}, "not set")):
        monkeypatch.delenv("TEST_ONLY_CALIBRATION_KEY", raising=False)
        with pytest.raises(SystemExit, match=text):
            jc.run(approval(tmp_path, **over), REF, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_the_runner_never_prints_the_credential_and_makes_one_attempt_per_item_against_a_local_mock(tmp_path, monkeypatch, capsys):
    served = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            served.append(self.headers.get("Authorization"))
            payload = {"subjective_points": 1, "reason": "mock"} if len(served) % 7 else {"unexpected": True}              # every 7th reply is malformed
            data = json.dumps({"choices": [{"message": {"parsed": payload}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    server = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(jc, "ROOT", tmp_path)
    monkeypatch.setenv("TEST_ONLY_CALIBRATION_KEY", "dummy-not-a-secret")
    try:
        jc.run(approval(tmp_path, provider_base_url=f"http://127.0.0.1:{server.server_address[1]}"), REF, tmp_path / "out")
    finally:
        server.shutdown()
    raw = json.loads((tmp_path / "out/judge_calibration_raw.json").read_text())
    assert len(raw) == len(served) == 41 and all(r["attempts"] == 1 for r in raw)                              # exactly one attempt each, no retries
    assert sum(r["parsed_score"] == "INVALID" for r in raw) == 41 // 7 and all(r["prompt_sha256"] and r["model"] == "m" for r in raw)
    assert "dummy-not-a-secret" not in capsys.readouterr().out and "dummy-not-a-secret" not in json.dumps(raw)
