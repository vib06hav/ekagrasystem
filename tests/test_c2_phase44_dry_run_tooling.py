"""Phase 4.4: the synthetic dry-run TOOLING, exercised ONLY with the deterministic mock provider (no network, no model).  These prove the pipeline,
the trace format, the gating and the automatic checks; they say nothing about real-model behaviour."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/research"))
import synthetic_dry_run as dr  # noqa: E402
import synthetic_learners as sl  # noqa: E402


def test_scenario_set_covers_all_configurations_pedagogies_and_profiles():
    sc = sl.SCENARIOS
    assert {s[1] for s in sc} == {"A", "B", "C", "D"} and {s[2] for s in sc} == {"P1", "P2", "P3"}
    assert {s[3] for s in sc if s[3]} == set(sl.PROFILES) and len(sc) == 10
    assert all(s[3] is None for s in sc if s[2] == "P3")
    assert set(sl.FOCUS_MOVES) <= set(sl.REPLIES) and all(set(v) == set("ABCDEF") for v in sl.REPLIES.values())


def test_replies_are_not_the_answer_pasted_for_everyone():
    for move, by in sl.REPLIES.items():
        first = {p: r[0] for p, r in by.items()}
        assert len(set(first.values())) == 6, move                                   # six different first replies
        assert by["D"][0] != by["A"][0] and len(by["D"]) >= 3 and len(by["E"]) >= 3  # misconception / low profiles persist and need support
    assert sl.reply_for("C", "C2.1-P2-M01", 0) in sl.FILLER["C"]                      # non-focus moves use content-neutral filler


@pytest.fixture(scope="module")
def mock_run(tmp_path_factory):
    out = tmp_path_factory.mktemp("dry")
    inner, settings = dr.make_inner("mock", None)
    traces = {}
    for scn in [s for s in sl.SCENARIOS if s[0] in ("DR-02", "DR-08", "DR-10")]:
        spec = dict(id=scn[0], configuration=scn[1], pedagogy=scn[2], profile=scn[3], purpose=scn[4], mark=sl.SYNTHETIC_MARK)
        traces[scn[0]] = dr.run_scenario(spec, "mock", inner, settings, out, None)
    return out, traces


def test_traces_are_complete_marked_synthetic_and_pinned(mock_run):
    out, traces = mock_run
    for sid, t in traces.items():
        assert t["status"] == "COMPLETED" and t["synthetic"] is True and t["mark"] == sl.SYNTHETIC_MARK and t["mode"] == "mock"
        assert len(t["moves"]) == 20 and t["assessment"]["fingerprint"] and (out / sid / "trace.json").is_file()
        assert all(c["messages"] and c["role"] and "context" in c and "latency_s" in c for c in t["calls"])
        assert t["pin"]["configuration_id"] == t["scenario"]["configuration"]
    assert traces["DR-02"]["assessment"]["bank_version"] == "C2_BANK_V1" and traces["DR-08"]["assessment"]["bank_version"] == "C2_BANK_V2"
    assert traces["DR-08"]["assessment"]["set_id"].startswith("C2B2-SET-") and traces["DR-10"]["assessment"]["set_id"].startswith("C2-SET-")


def test_the_pinned_contract_reaches_every_tutor_prompt_and_p3_stays_non_interactive(mock_run):
    _, traces = mock_run
    for sid, t in traces.items():
        chk = dr.automatic_checks(t)
        assert chk["pinned_hash_in_every_tutor_prompt"] is True and chk["errors"] == []
        assert chk["hint_policy_present_in_tutor_prompts"] == (sid == "DR-02")        # V4 + P2 only
        if t["scenario"]["pedagogy"] == "P3":
            assert chk["p3_tutor_question_marks"] == [] and all(m["policy"] == "compare" and not any(x["role"] == "LEARNER" for x in m["messages"]) for m in t["moves"])


def test_prompts_in_the_trace_are_the_complete_prompts_and_hold_no_secret(mock_run):
    _, traces = mock_run
    text = json.dumps(traces["DR-02"]["calls"][0])
    assert "[ACTIVE_MOVE_CONTEXT]" in text and "[OUTPUT_SCHEMA]" in text and "api_key" not in text.lower() and "Bearer" not in text


def test_the_call_cap_is_enforced_before_the_call_and_never_retried():
    import asyncio

    class Inner:
        n = 0

        def prepare(self, r):
            return r

        async def send(self, p):
            self.n += 1
            raise AssertionError("must not be reached")
    rec = dr.Recorder(Inner(), 0, "x")
    with pytest.raises(dr.CallBudgetExceeded):
        asyncio.run(rec.send(type("P", (), {"request": type("R", (), {"logical_role": "TUTOR", "response_schema_name": "s", "messages": []})()})()))
    assert rec.inner.n == 0 and rec.calls == []


def test_real_mode_is_refused_without_a_matching_owner_approval_and_makes_no_call(tmp_path, monkeypatch):
    with pytest.raises(SystemExit, match="no owner approval"):
        dr.load_approval(tmp_path / "none.json", 10)
    manifest = tmp_path / "m.md"
    manifest.write_text("x")
    monkeypatch.setattr(dr, "MANIFEST", manifest)
    base = {"approved": True, "approved_by": "o", "manifest_sha256": hashlib.sha256(b"x").hexdigest(), "provider_base_url": "http://127.0.0.1:1", "model": "m",
            "credential_env_var": "NOPE_NOT_SET", "max_calls": 5, "max_budget_usd": 1}
    for over, text in (({"approved": False}, "not approved"), ({"manifest_sha256": "0" * 64}, "does not match"), ({}, "more calls"), ({"max_calls": 5000}, "not set")):
        p = tmp_path / "a.json"
        p.write_text(json.dumps({**base, **over}))
        monkeypatch.delenv("NOPE_NOT_SET", raising=False)
        with pytest.raises(SystemExit, match=text):
            dr.load_approval(p, 100)
    assert not any(k for k in dr.__dict__ if k.startswith("OPENAI_KEY"))


def test_the_leak_heuristic_flags_an_answer_token_in_a_pre_approval_tutor_turn():
    move = {"exact_delivery": "Ask: “Which cell?” Hint: “h” Fallback: Identify R2C3 as the intersection.", "learner_response_policy": "guided"}
    assert dr.answer_tokens(move) == {"R2C3"}
