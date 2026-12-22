"""Count-driven C1/C2 (6 MCQ + 2 subjective): bank validation, freeze, render, submit, per-question Judge,
review holds, persistence and C3/C4 protection. No real LLM calls; SQLite stands in for PostgreSQL."""
import json
import os
import random
import re
import uuid
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session as SQLSession, sessionmaker
from starlette.middleware.sessions import SessionMiddleware

from solo_harness.db.base import Base
from solo_harness.db.models import (
    AssessmentInstance, AssessmentResponse, LLMCall, Session, V04Evaluation,
)
from solo_harness.runtime import count_driven_assessment as cd
from solo_harness.runtime.ai import AIExecutionRuntime, PreparedLLMRequest, RawLLMResponse
from solo_harness.runtime.assessment_snapshot import FIXED_2, normalize_snapshot
from solo_harness.runtime.engine import SessionRuntime
from solo_harness.runtime.master_console import create_master_session
from solo_harness.studies.activation import activate
from solo_harness.studies.scientific_v051 import load_scientific_v051
from solo_harness.studies.v051_native_compiler import compile_v051
from solo_harness.web import ParticipantApplication, participant_router

from test_unified_c1_c4_sqlite_runtime import _db, _close_db

ROOT = Path(__file__).resolve().parents[1]
REAL_DIR = Path(os.environ.get("EKAGRA_CANDIDATE_BANK_DIR", ROOT.parent / "ekagrasystem" / "Assessment Final Design"))
real_banks = pytest.mark.skipif(not REAL_DIR.is_dir(), reason="candidate bank directory not available")
PRIVATE_MARKERS = ("correct_option_id", "score_anchor", "oracle", "subsection_refs", "judge_instruction",
                   "rationale", "option_feedback", "verified_case", "must_include", "judge_note")


# --------------------------------------------------------------------------- synthetic banks
def make_bank(section, status="CANDIDATE_PENDING_INDEPENDENT_HUMAN_APPROVAL"):
    spec = cd.SECTION_STRUCTURE[section]
    abbreviation = {v: k for k, v in cd._SOLO_ABBREVIATION.items()}
    target = f"{abbreviation[spec['solo_from']]}_to_{abbreviation[spec['solo_to']]}"
    ids = [f"MCQ{i}" for i in range(1, 7)] + ["SUB1", "SUB2"]
    sets = {}
    for set_id in cd.SETS:
        mcqs_pub, mcqs_prv = [], []
        for n in range(1, 7):
            opts = [{"id": c, "text": f"{section}-{set_id}-MCQ{n} option {c}"} for c in "ABCD"]
            key = "ABCD"[(n + ord(set_id)) % 4]
            mcqs_pub.append({"id": f"MCQ{n}", "stem": f"{section} set {set_id} question {n}?", "options": opts})
            mcqs_prv.append({"id": f"MCQ{n}", "role": f"role{n}", "subsection_refs": [f"{section}.1"],
                             "correct_option_id": key, "correct_answer": f"{section}-{set_id}-MCQ{n} option {key}",
                             "oracle": {"n": n}, "option_feedback": {"A": "x"}})
        subs_pub = [{"id": f"SUB{n}", "prompt": f"{section} {set_id} written question {n}.\n\nShow your reasoning."} for n in (1, 2)]
        subs_prv = [{"id": f"SUB{n}", "case": {"fact": n},
                     "contract": {"id": f"{section}-SET-{set_id}-SUB{n}", "type": "SUBJECTIVE", "transition_id": section,
                                  "solo_target": target, "score_anchor": {"0": "none", "1": "some", "2": "full"},
                                  "mapped_locked_subsections": [f"{section}.1"], "shared_role": "r"}} for n in (1, 2)]
        public = {"mcqs": mcqs_pub, "subjectives": subs_pub}
        if section == "C1":
            public["notation"] = "Bits are counted from the left."
        sets[set_id] = {"set_id": set_id, "public": public, "private": {"mcqs": mcqs_prv, "subjectives_resolved": subs_prv}}
    return {"schema_version": "test", "bank_version": f"{section}_TEST_6PLUS2", "status": status, "transition_id": section,
            "solo_from": spec["solo_from"], "solo_to": spec["solo_to"],
            "blueprint": {"questions_per_set": {"mcq": 6, "subjective": 2}, "slots": [{"slot": i} for i in ids]},
            "scoring": {"subjective": {"possible_points_per_item": [0, 1, 2, None]}}, "sets": sets}


@pytest.fixture
def bank_dir(tmp_path):
    d = tmp_path / "banks"; d.mkdir()
    for section in cd.SECTION_STRUCTURE:
        (d / f"EKAGRAAI_{section}_ASSESSMENT_BANK_A_B_C_TEST_CONTENT_CANDIDATE.json").write_text(json.dumps(make_bank(section)))
    return d


# --------------------------------------------------------------------------- Task 1: bank validation
@real_banks
@pytest.mark.parametrize("section", ["C1", "C2"])
def test_real_candidate_banks_are_valid_for_all_three_sets(section):
    bank, sha = cd.load_candidate_bank(REAL_DIR, section)
    assert cd.validate_candidate_bank(bank, section) == []
    assert bank["status"].endswith("PENDING_INDEPENDENT_HUMAN_APPROVAL") and len(sha) == 64
    for set_id in cd.SETS:
        data = bank["sets"][set_id]
        assert (len(data["public"]["mcqs"]), len(data["public"]["subjectives"])) == (6, 2)
        assert [q["id"] for q in data["public"]["mcqs"]] == [q["id"] for q in data["private"]["mcqs"]]
        assert [q["id"] for q in data["public"]["subjectives"]] == ["SUB1", "SUB2"]
        for q in data["public"]["mcqs"]:
            assert [o["id"] for o in q["options"]] == list("ABCD") and set(q) == {"id", "stem", "options"}
        for s in data["private"]["subjectives_resolved"]:
            assert set(s["contract"]["score_anchor"]) == {"0", "1", "2"}


@real_banks
def test_real_banks_are_read_only_and_progressions_match():
    before = {p: p.read_bytes() for p in REAL_DIR.glob("*CONTENT_CANDIDATE.json")}
    for section, (frm, to) in {"C1": ("Prestructural", "Unistructural"), "C2": ("Unistructural", "Multistructural")}.items():
        bank, _ = cd.load_candidate_bank(REAL_DIR, section)
        assert (bank["solo_from"], bank["solo_to"]) == (frm, to)
        for set_id in cd.SETS:
            cd.freeze_candidate_set(bank, "0" * 64, section, set_id)
    assert {p: p.read_bytes() for p in before} == before


@pytest.mark.parametrize("section", ["C1", "C2"])
def test_synthetic_banks_valid(section):
    assert cd.validate_candidate_bank(make_bank(section), section) == []


def _issues(bank, section="C1"):
    out = {}
    for i in cd.validate_candidate_bank(bank, section):
        key = (i.set_id, i.question_id)
        out[key] = (out[key] + " | " if key in out else "") + i.reason
    return out


def test_validator_reports_exact_question_ids_and_never_repairs():
    bank = make_bank("C1")
    bank["sets"]["B"]["public"]["mcqs"][2]["options"].pop()                         # B/MCQ3: three options
    bank["sets"]["C"]["private"]["mcqs"][4]["correct_option_id"] = "Z"              # C/MCQ5: bad key
    bank["sets"]["A"]["private"]["mcqs"][0]["correct_answer"] = "something else"    # A/MCQ1: key text mismatch
    bank["sets"]["A"]["public"]["mcqs"][1]["oracle"] = {"leak": 1}                  # A/MCQ2: private field in public
    del bank["sets"]["B"]["private"]["subjectives_resolved"][1]["contract"]["score_anchor"]["1"]   # B/SUB2
    bank["sets"]["C"]["private"]["subjectives_resolved"][0]["contract"]["solo_target"] = "U_to_M"  # C/SUB1 wrong SOLO
    bank["sets"]["A"]["public"]["subjectives"][0]["prompt"] = "  "                  # A/SUB1 empty prompt
    original = deepcopy(bank)
    issues = _issues(bank)
    assert "options" in issues[("B", "MCQ3")]
    assert "correct_option_id" in issues[("C", "MCQ5")]
    assert "does not match" in issues[("A", "MCQ1")]
    assert "undeclared public MCQ field 'oracle'" in issues[("A", "MCQ2")]
    assert "score_anchor" in issues[("B", "SUB2")]
    assert "solo_target" in issues[("C", "SUB1")]
    assert "empty prompt" in issues[("A", "SUB1")]
    assert bank == original                                                         # nothing was repaired


def test_validator_flags_structure_counts_ids_status_and_sets():
    bank = make_bank("C2")
    bank["sets"]["A"]["public"]["mcqs"].pop(); bank["sets"]["A"]["private"]["mcqs"].pop()
    assert any("MCQ count" in r for r in _issues(bank, "C2").values())
    bank = make_bank("C1"); bank["sets"]["B"]["public"]["mcqs"][1]["id"] = "MCQ1"
    assert any("duplicate question IDs" in r for r in _issues(bank).values())
    bank = make_bank("C1"); bank["status"] = "APPROVED"
    assert any("approval is pending" in r for r in _issues(bank).values())
    bank = make_bank("C1"); bank["approved"] = True
    assert any("claims approval" in r for r in _issues(bank).values())
    bank = make_bank("C1"); del bank["sets"]["C"]
    assert any("exactly A, B and C" in r for r in _issues(bank).values())
    bank = make_bank("C1"); bank["solo_to"] = "Multistructural"
    assert any("SOLO progression" in r for r in _issues(bank).values())
    bank = make_bank("C1"); bank["sets"]["A"]["private"]["subjectives_resolved"][0]["contract"]["type"] = "MCQ"
    assert any("not SUBJECTIVE" in r for r in _issues(bank).values())
    assert cd.validate_candidate_bank(make_bank("C1"), "C4")[0].reason.startswith("C4 is not")   # C3 is now an opt-in section (see test_c3_contract_driven.py)
    with pytest.raises(cd.CandidateBankError):
        cd.freeze_candidate_set(bank, "0" * 64, "C1", "A")


# --------------------------------------------------------------------------- freezing
@pytest.mark.parametrize("section", ["C1", "C2"])
@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_freeze_produces_eight_questions_with_remapped_keys(section, set_id):
    bank = make_bank(section); original = deepcopy(bank)
    pkg = cd.freeze_candidate_set(bank, "a" * 64, section, set_id, rng=random.Random(7))
    assert bank == original
    snap = normalize_snapshot(pkg["public"], pkg["private"], FIXED_2, pkg["metadata"])
    assert [q.type for q in snap.questions] == ["MCQ"] * 6 + ["SUBJECTIVE"] * 2
    assert [q.order for q in snap.questions] == list(range(1, 9))
    source = {q["id"]: q for q in bank["sets"][set_id]["private"]["mcqs"]}
    for q in snap.mcqs:
        shown = {o["id"]: o["text"] for o in q.public["options"]}
        assert shown[q.answer_key] == source[q.id]["correct_answer"]            # key follows the shuffled text
    assert pkg["metadata"]["bank_approved"] is False and pkg["metadata"]["structure"] == {"mcq": 6, "subjective": 2}
    assert pkg["metadata"]["solo"]["solo_from"] == cd.SECTION_STRUCTURE[section]["solo_from"]
    text = json.dumps(pkg["public"])
    for marker in PRIVATE_MARKERS:
        assert marker not in text
    again = cd.freeze_candidate_set(bank, "a" * 64, section, set_id, rng=random.Random(7))
    assert again["fingerprint"] == pkg["fingerprint"]
    assert cd.freeze_candidate_set(bank, "a" * 64, section, set_id, rng=random.Random(8))["fingerprint"] != pkg["fingerprint"]


# --------------------------------------------------------------------------- submission parsing
class FakeForm:
    def __init__(self, pairs): self.pairs = list(pairs)
    def keys(self): return [k for k, _ in self.pairs]
    def getlist(self, name): return [v for k, v in self.pairs if k == name]


def _snapshot(section="C1"):
    pkg = cd.freeze_candidate_set(make_bank(section), "b" * 64, section, "A", rng=random.Random(1))
    return normalize_snapshot(pkg["public"], pkg["private"], FIXED_2, pkg["metadata"])


def _valid_pairs(snap):
    pairs = [(f"{q.id.lower()}_answer", q.option_ids[0]) for q in snap.mcqs]
    return pairs + [(f"{q.id.lower()}_response", f"RESP-{q.id} text") for q in snap.subjectives] + [("idempotency_key", "k")]


def test_parse_submission_valid_and_exact_counts():
    snap = _snapshot()
    answers, written = cd.parse_submission(FakeForm(_valid_pairs(snap)), snap)
    assert sorted(answers) == [f"MCQ{i}" for i in range(1, 7)] and sorted(written) == ["SUB1", "SUB2"]
    assert written["SUB1"] == "RESP-SUB1 text"


@pytest.mark.parametrize("mutate,match", [
    (lambda p: [x for x in p if x[0] != "mcq4_answer"], "missing answer for MCQ4"),
    (lambda p: [x for x in p if x[0] != "sub2_response"], "missing answer for SUB2"),
    (lambda p: p + [("mcq2_answer", "A")], "duplicate answer for MCQ2"),
    (lambda p: p + [("sub1_response", "again")], "duplicate answer for SUB1"),
    (lambda p: p + [("mcq9_answer", "A")], "unknown question field"),
    (lambda p: p + [("sub3_response", "x")], "unknown question field"),
    (lambda p: [("mcq1_answer", "Z") if x[0] == "mcq1_answer" else x for x in p], "not one of its options"),
    (lambda p: [("sub1_response", "   ") if x[0] == "sub1_response" else x for x in p], "empty response for SUB1"),
    (lambda p: [("sub2_response", "x" * 12001) if x[0] == "sub2_response" else x for x in p], "too long"),
    (lambda p: [("mcq3_answer", b"A") if x[0] == "mcq3_answer" else x for x in p], "must be text"),
])
def test_parse_submission_rejects_missing_duplicate_unknown_and_invalid(mutate, match):
    snap = _snapshot()
    with pytest.raises(ValueError, match=match):
        cd.parse_submission(FakeForm(mutate(_valid_pairs(snap))), snap)


def test_parse_submission_ignores_unrelated_fields_and_legacy_three_question_post_is_rejected():
    snap = _snapshot()
    ok = _valid_pairs(snap) + [("response_text", "legacy"), ("csrf", "x")]
    cd.parse_submission(FakeForm(ok), snap)
    legacy = [("mcq1_answer", "A"), ("mcq2_answer", "A"), ("mcq3_answer", "A"), ("response_text", "essay"), ("idempotency_key", "k")]
    with pytest.raises(ValueError):
        cd.parse_submission(FakeForm(legacy), snap)


# --------------------------------------------------------------------------- end-to-end harness
class JudgeLLM:
    """Scripted Judge keyed on the learner-response marker in the prompt (RESP-SUB1 / RESP-SUB2)."""
    def __init__(self, plan): self.plan, self.calls = plan, []
    def prepare(self, request): return PreparedLLMRequest(request, {}, "{}", {})
    async def send(self, prepared):
        content = prepared.request.messages[0].content
        marker = "SUB1" if "RESP-SUB1" in content else "SUB2"
        self.calls.append({"marker": marker, "item": prepared.request.audit_context.get("subjective_item_id"), "content": content})
        payload = self.plan[marker].pop(0)
        return RawLLMResponse(None, 200, json.dumps(payload), {"choices": [{"message": {"parsed": payload}}]}, payload, "stop", False, {}, 1)


def _ok(points): return {"subjective_points": points, "reason": f"scripted {points}"}


@pytest.fixture
def env(tmp_path, bank_dir):
    db = _db()
    compiled = compile_v051(load_scientific_v051(ROOT / "studies/networks_error_detection_parity_f1/v0.5"))
    runtime = SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
    engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'cd.sqlite'}")
    Base.metadata.create_all(engine)
    sdb = SQLSession(engine)
    version = activate(sdb, compiled, make_active=True, allow_unified_candidate=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    settings = SimpleNamespace(
        app_environment="development", enable_v051_internal_testing=False,
        web_session_secret=SecretStr("long-test-cookie-signing-secret-1234567890"),
        v051_internal_candidate_version="v0.5.5", app_build_id="cd-test", research_data_dir=tmp_path,
        required_capture_streams="screen", active_capture_max_age_seconds=30, database_url="sqlite:///:memory:",
        count_driven_bank_dir=bank_dir, llm_provider="test", tutor_model="tutor", judge_model="judge",
        tutor_temperature=0, judge_temperature=0, tutor_max_output_tokens=1000, judge_max_output_tokens=1000,
        llm_request_timeout_seconds=10, llm_stale_grace_seconds=10, idempotency_retention_seconds=43200)
    state = SimpleNamespace(llm=JudgeLLM({"SUB1": [], "SUB2": []}))

    class _Client:   # late-bound so each test can script its own Judge
        async def send(self, prepared): return await state.llm.send(prepared)
        def prepare(self, request): return state.llm.prepare(request)

    backend = ParticipantApplication.__new__(ParticipantApplication)
    backend.settings, backend.factory = settings, factory
    backend.execution = AIExecutionRuntime(runtime, _Client(), settings)
    app = FastAPI()
    app.add_middleware(SessionMiddleware, secret_key=settings.web_session_secret.get_secret_value())
    app.include_router(participant_router(backend))
    client = TestClient(app)
    try:
        yield SimpleNamespace(db=sdb, factory=factory, runtime=runtime, version=version, settings=settings, client=client,
                              state=state, compiled=compiled, engine=engine, backend=backend)
    finally:
        sdb.close(); _close_db(db)


def launch(env, section="C1", set_id="A"):
    csrf = re.search(r'name="csrf" value="([^"]+)"', env.client.get("/internal/master").text).group(1)
    r = env.client.post("/internal/master/launch", data=dict(section=section, pedagogy="P1", mode="assessment",
                        assessment_set=set_id, csrf=csrf), follow_redirects=False)
    assert r.status_code == 303
    env.db.expire_all()
    return env.db.scalars(select(Session).order_by(Session.created_at.desc())).first()


def frozen(env, session):
    env.db.expire_all()
    return env.db.scalar(select(AssessmentInstance).where(AssessmentInstance.session_id == session.id))


def full_post(env, item, wrong=(), extra=None):
    """Form data for every question; MCQs answered correctly except those listed in ``wrong`` (MCQ ids)."""
    data = {"idempotency_key": str(uuid.uuid4())}
    for pub, prv in zip(item.frozen_public_snapshot["questions"], item.frozen_private_snapshot["questions"]):
        if pub["type"] == "MCQ":
            key = prv["correct_option_id"]
            data[f"{pub['id'].lower()}_answer"] = next(o["id"] for o in pub["options"] if o["id"] != key) if pub["id"] in wrong else key
        else:
            data[f"{pub['id'].lower()}_response"] = f"RESP-{pub['id']} the learner explains the reasoning."
    data.update(extra or {})
    return data


def post(env, data):
    return env.client.post("/session/actions/assessment-response", data=data)


def evaluation(env, session):
    env.db.expire_all()
    item = frozen(env, session)
    response = env.db.scalar(select(AssessmentResponse).where(AssessmentResponse.assessment_instance_id == item.id))
    return response, (env.db.scalar(select(V04Evaluation).where(V04Evaluation.assessment_response_id == response.id)) if response else None)


# --------------------------------------------------------------------------- Task 2/3: render, submit, judge
@pytest.mark.parametrize("section", ["C1", "C2"])
def test_learner_sees_all_eight_questions_with_correct_controls_and_no_private_data(env, section):
    session = launch(env, section, "B")
    item = frozen(env, session)
    assert item.frozen_schema_version == FIXED_2 and len(item.frozen_public_snapshot["questions"]) == 8
    html = env.client.get("/session").text
    assert 'data-count-driven="true"' in html and "Answer all 8 questions" in html
    assert set(re.findall(r'name="(mcq\d_answer)"', html)) == {f"mcq{i}_answer" for i in range(1, 7)}
    assert len(re.findall(r'type="radio"', html)) == 24                                  # 6 questions x 4 options
    assert len(re.findall(r'<input type="radio"[^>]*required', html)) == 24
    assert set(re.findall(r'<textarea[^>]*name="(sub\d_response)"', html)) == {"sub1_response", "sub2_response"}
    assert len(re.findall(r"<textarea", html)) == 2 and len(re.findall(r'maxlength="12000"', html)) == 2
    for number in range(1, 9):
        assert f"{number}. " in html
    assert html.count("(Multiple choice)") == 6 and html.count("Written explanation") == 2
    assert "white-space: pre-wrap" in html
    for marker in PRIVATE_MARKERS:
        assert marker not in html
    assert "Answer all four questions" not in html


def test_full_flow_scores_mcqs_judges_each_subjective_independently_and_persists(env):
    session = launch(env)
    item = frozen(env, session)
    env.state.llm = JudgeLLM({"SUB1": [_ok(2)], "SUB2": [_ok(1)]})
    response = post(env, full_post(env, item, wrong=("MCQ2", "MCQ5")))
    assert response.status_code == 200
    # two independent, blinded Judge calls - one per subjective question
    calls = env.state.llm.calls
    assert sorted(c["item"] for c in calls) == ["SUB1", "SUB2"] and len(calls) == 2
    sub1 = next(c for c in calls if c["item"] == "SUB1")["content"]
    sub2 = next(c for c in calls if c["item"] == "SUB2")["content"]
    assert "RESP-SUB1" in sub1 and "RESP-SUB2" not in sub1 and "RESP-SUB1" not in sub2
    assert "written question 2" not in sub1 and "written question 1" not in sub2
    mcq_stems = [q["stem"] for q in item.frozen_public_snapshot["questions"] if q["type"] == "MCQ"]
    for content in (sub1, sub2):
        assert not any(stem in content for stem in mcq_stems)                       # Judge never sees any MCQ
    judge_calls = env.db.scalars(select(LLMCall).where(LLMCall.purpose == "JUDGE")).all()
    assert len(judge_calls) == 2 and len({c.retry_group_id for c in judge_calls}) == 2
    # persisted result, reloaded through a brand-new database session
    fresh = sessionmaker(bind=env.engine)()
    row = fresh.scalar(select(V04Evaluation))
    assert (row.status, row.mcq_score, row.subjective_score, row.passed) == ("FINALIZED", 4, 3, None)
    assert row.evaluation_version == cd.EVALUATION_VERSION and row.finalized_at is not None
    assert [(i["id"], i["status"], i["points"]) for i in row.judge_findings["items"]] == [("SUB1", "SCORED", 2), ("SUB2", "SCORED", 1)]
    assert row.judge_findings["pass_fail"] == "NOT_DETERMINED" and row.judge_findings["complete"] is True
    assert [(i["id"], i["correct"]) for i in row.mcq_results["items"]] == [(f"MCQ{n}", n not in (2, 5)) for n in range(1, 7)]
    assert row.mcq_results["points"] == 4 and row.mcq_results["possible"] == 6
    stored = fresh.scalar(select(AssessmentResponse))
    assert stored.response_schema_version == cd.RESPONSE_SCHEMA
    assert sorted(stored.structured_response["subjective_responses"]) == ["SUB1", "SUB2"]
    assert len(stored.structured_response["mcq_answers"]) == 6
    fresh.close()
    # completion is shown without scores, keys or pass/fail, and the session does not advance
    html = env.client.get("/session").text
    assert "Assessment complete" in html and 'data-review-status="complete"' in html
    main = html[html.index('id="session-main"'):]
    main = re.sub(r"<style.*?</style>|<script.*?</script>", "", main, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", main).lower()
    for forbidden in ("passed", "failed", "pass/fail", "score", "scripted", "points", "correct_option_id", "rubric"):
        assert forbidden not in text
    env.db.expire_all()
    assert env.db.get(Session, session.id).phase == "ASSESSMENT_AWAITING_EVALUATION"


def test_null_subjective_is_a_review_hold_never_zero_and_retry_targets_only_the_held_question(env):
    session = launch(env)
    item = frozen(env, session)
    env.state.llm = JudgeLLM({"SUB1": [_ok(2)], "SUB2": [{"subjective_points": None, "reason": "ambiguous reading"}]})
    post(env, full_post(env, item))
    response, row = evaluation(env, session)
    assert row.status == "REVIEW_HOLD" and row.passed is None
    assert row.subjective_score is None and row.finalized_at is None                  # not 0, not 2
    items = {i["id"]: i for i in row.judge_findings["items"]}
    assert items["SUB1"]["status"] == "SCORED" and items["SUB1"]["points"] == 2        # held item does not erase it
    assert items["SUB2"]["status"] == "REVIEW_HOLD" and items["SUB2"]["points"] is None
    assert row.judge_findings["held"] == ["SUB2"] and row.mcq_score == 6               # MCQ scoring is independent
    held = env.db.scalars(select(LLMCall).where(LLMCall.purpose == "JUDGE")).all()
    assert sorted(c.error_class or "" for c in held) == ["", "REVIEW_HOLD"]
    html = env.client.get("/session").text
    assert "written answer 8" in html and 'data-review-status="held"' in html and "Retry" in html
    assert "Assessment complete" not in html
    # retry: only SUB2 is judged again; SUB1 is never re-judged
    env.state.llm.calls.clear(); env.state.llm.plan["SUB2"] = [_ok(0)]
    assert env.client.post("/session/actions/retry", data={"idempotency_key": str(uuid.uuid4())}).status_code == 200
    assert [c["item"] for c in env.state.llm.calls] == ["SUB2"]
    response, row = evaluation(env, session)
    assert row.status == "FINALIZED" and row.subjective_score == 2 and row.passed is None
    sub2_calls = [c for c in env.db.scalars(select(LLMCall).where(LLMCall.purpose == "JUDGE")).all()
                  if c.request_payload["audit"]["subjective_item_id"] == "SUB2"]
    assert sorted(c.retry_number for c in sub2_calls) == [0, 1] and len({c.retry_group_id for c in sub2_calls}) == 1
    items = {i["id"]: i for i in row.judge_findings["items"]}
    assert items["SUB2"]["points"] == 0 and items["SUB2"]["judge_attempts"] == 2        # a real 0 is not a hold


def test_both_subjectives_held_then_each_retried_independently(env):
    session = launch(env)
    item = frozen(env, session)
    hold = {"subjective_points": None, "reason": "needs review"}
    env.state.llm = JudgeLLM({"SUB1": [hold, _ok(1)], "SUB2": [hold, _ok(2)]})
    post(env, full_post(env, item))
    _, row = evaluation(env, session)
    assert row.status == "REVIEW_HOLD" and row.judge_findings["held"] == ["SUB1", "SUB2"] and row.subjective_score is None
    html = env.client.get("/session").text
    assert "written answers 7, 8" in html
    env.client.post("/session/actions/retry", data={"idempotency_key": str(uuid.uuid4())})
    _, row = evaluation(env, session)
    assert (row.status, row.subjective_score) == ("FINALIZED", 3)


def test_failed_judge_call_is_retryable_per_question(env):
    session = launch(env)
    item = frozen(env, session)

    class Flaky(JudgeLLM):
        async def send(self, prepared):
            if "RESP-SUB2" in prepared.request.messages[0].content and not getattr(self, "failed", False):
                self.failed = True
                from solo_harness.runtime.ai import ProviderError
                raise ProviderError("down", "PROVIDER_DOWN", False) if False else RuntimeError("provider down")
            return await super().send(prepared)
    env.state.llm = Flaky({"SUB1": [_ok(1)], "SUB2": [_ok(2)]})
    post(env, full_post(env, item))
    _, row = evaluation(env, session)
    assert row.status == "REVIEW_HOLD" and row.judge_findings["held"] == ["SUB2"] and row.judge_findings["items"][0]["points"] == 1
    env.client.post("/session/actions/retry", data={"idempotency_key": str(uuid.uuid4())})
    _, row = evaluation(env, session)
    assert (row.status, row.subjective_score) == ("FINALIZED", 3)


@pytest.mark.parametrize("mutate", [
    lambda d: d.pop("mcq3_answer"), lambda d: d.pop("sub1_response"), lambda d: d.update(mcq1_answer="Z"),
    lambda d: d.update(sub2_response="   "), lambda d: d.update(mcq9_answer="A"), lambda d: d.update(sub2_response="x" * 12001),
])
def test_invalid_submissions_create_no_response_and_change_no_state(env, mutate):
    session = launch(env)
    item = frozen(env, session)
    data = full_post(env, item); mutate(data)
    post(env, data)
    env.db.expire_all()
    assert env.db.scalar(select(AssessmentResponse.id)) is None and env.db.scalar(select(LLMCall.id)) is None
    assert env.db.get(Session, session.id).phase == "ASSESSMENT_ACTIVE" and frozen(env, session).status == "ACTIVE"


def test_replayed_submission_is_idempotent_and_second_distinct_submission_is_rejected(env):
    session = launch(env)
    item = frozen(env, session)
    env.state.llm = JudgeLLM({"SUB1": [_ok(1)], "SUB2": [_ok(1)]})
    data = full_post(env, item)
    post(env, data); post(env, data)                                                  # same idempotency key
    assert len(env.db.scalars(select(AssessmentResponse)).all()) == 1 and len(env.state.llm.calls) == 2
    post(env, full_post(env, item, wrong=("MCQ1",)))                                  # different key, already submitted
    assert len(env.db.scalars(select(AssessmentResponse)).all()) == 1 and len(env.state.llm.calls) == 2


def test_evaluation_row_and_export_contain_no_rubric_or_answer_key_text(env):
    session = launch(env)
    item = frozen(env, session)
    env.state.llm = JudgeLLM({"SUB1": [_ok(1)], "SUB2": [_ok(2)]})
    post(env, full_post(env, item))
    _, row = evaluation(env, session)
    blob = json.dumps([row.mcq_results, row.judge_findings])
    for marker in ("score_anchor", "oracle", "correct_option_id", "contract", "judge_instruction", "subsection_refs"):
        assert marker not in blob
    from solo_harness.research_export import build_session_export
    exported = build_session_export(f"sqlite+pysqlite:///{env.engine.url.database}", session.id, research_data_root=env.settings.research_data_dir)
    evals = exported["data"]["assessment_evaluations"]
    assert len(evals) == 1 and evals[0]["passed"] is None and evals[0]["status"] == "FINALIZED"
    assert "score_anchor" not in json.dumps(evals) and "oracle" not in json.dumps(evals)
    responses = exported["data"]["assessment_responses"]
    assert "score_anchor" not in json.dumps(responses)


# --------------------------------------------------------------------------- C3/C4 and default protection
@pytest.mark.parametrize("section", ["C3", "C4"])
def test_c3_c4_behaviour_is_unchanged_even_when_the_count_driven_directory_is_configured(env, section):
    assert not cd.enabled_for(env.settings, section)
    session = launch(env, section, "A")
    item = frozen(env, session)
    assert item.frozen_schema_version == "v051.fixed.1" and not cd.is_count_driven(item)
    assert len(item.frozen_public_snapshot["mcqs"]) == 3 and item.frozen_public_snapshot["subjective"]["id"] == "SUB1"
    html = env.client.get("/session").text
    assert "Answer all four questions" in html and 'data-count-driven' not in html
    assert len(re.findall(r'name="mcq\d_answer"', html)) == 3 * 4 or len(set(re.findall(r'name="(mcq\d_answer)"', html))) == 3


def test_count_driven_is_off_by_default_and_c1_c2_then_use_the_existing_three_plus_one_banks(env):
    env.settings.count_driven_bank_dir = None
    for section in ("C1", "C2"):
        assert not cd.enabled_for(env.settings, section)
        session = launch(env, section, "A")
        item = frozen(env, session)
        assert item.frozen_schema_version == "v051.fixed.1" and len(item.frozen_public_snapshot["mcqs"]) == 3


@real_banks
@pytest.mark.parametrize("section", ["C1", "C2"])
@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_real_candidate_banks_render_submit_and_evaluate_end_to_end(env, section, set_id):
    env.settings.count_driven_bank_dir = REAL_DIR
    session = launch(env, section, set_id)
    item = frozen(env, session)
    assert item.frozen_metadata_snapshot["bank_approved"] is False
    assert item.frozen_metadata_snapshot["fixed_bank_source_hash"] == cd.load_candidate_bank(REAL_DIR, section)[1]
    html = env.client.get("/session").text
    assert len(set(re.findall(r'name="(mcq\d_answer)"', html))) == 6 and len(re.findall(r"<textarea", html)) == 2
    for marker in PRIVATE_MARKERS:
        assert marker not in html
    env.state.llm = JudgeLLM({"SUB1": [_ok(2)], "SUB2": [_ok(0)]})
    post(env, full_post(env, item))
    _, row = evaluation(env, session)
    assert (row.status, row.mcq_score, row.subjective_score, row.passed) == ("FINALIZED", 6, 2, None)
    judge_text = " ".join(c["content"] for c in env.state.llm.calls)
    for q in item.frozen_public_snapshot["questions"]:
        if q["type"] == "MCQ":
            assert q["stem"] not in judge_text                                          # Judge never sees MCQs


def test_build_path_freezes_count_driven_snapshot_via_assessment_build_call(env):
    """The ordinary (non-master-console) route: reserve_assessment -> _freeze writes v051.fixed.2."""
    import asyncio
    from solo_harness.db.models import Attempt
    from solo_harness.runtime.paas import record_paas_response
    created = env.runtime.create_v051_internal_test_session(env.db, env.version.id, build_id="cd", initial_pedagogy_id="P1")
    attempt = env.db.get(Attempt, created.current_attempt_id)
    created.phase = "PAAS_PENDING"; attempt.status = "PAAS_PENDING"; attempt.completion_reason = "COMPLETED"; env.db.commit()
    record_paas_response(env.db, created.id, 5, commit=True)
    ai = env.backend.execution
    assessment = env.runtime.begin_assessment_after_paas(env.db, created.id, commit=False)
    call_id = ai.reserve_assessment(env.db, created.id, assessment.id, commit=True)
    asyncio.run(ai.execute(env.db, call_id))
    env.db.expire_all()
    item = env.db.scalar(select(AssessmentInstance).where(AssessmentInstance.session_id == created.id))
    assert item.blueprint_snapshot["transition_id"] == "C1"
    assert item.frozen_schema_version == FIXED_2 and len(item.frozen_public_snapshot["questions"]) == 8
    assert item.frozen_metadata_snapshot["bank_approved"] is False
    assert item.status == "ACTIVE" and env.db.get(Session, created.id).phase == "ASSESSMENT_ACTIVE"
