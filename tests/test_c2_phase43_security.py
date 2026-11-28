"""Phase 4.3: the authorization boundary and failure behaviour of the research-version selector, tested at the HTTP/server level."""
import ast
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session as SQLSession, sessionmaker
from starlette.middleware.sessions import SessionMiddleware

from test_unified_c1_c4_sqlite_runtime import _db, _close_db
from solo_harness.db.base import Base
from solo_harness.db.models import Session
from solo_harness.runtime import research_versions as rv
from solo_harness.runtime.engine import SessionRuntime
from solo_harness.studies.activation import activate
from solo_harness.studies.scientific_v051 import load_scientific_v051
from solo_harness.studies.v051_native_compiler import compile_v051
from solo_harness.web import ParticipantApplication, participant_router


ROOT = Path(__file__).resolve().parents[1]
TOKEN = "internal-test-token-not-a-secret"


class Rig:
    def __init__(self, tmp_path, *, selector=True, env="development", research_dir=None, internal=True):
        self._mem = _db()                                                      # adapts the PostgreSQL-only metadata for SQLite (restored by _close_db)
        engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'sec.sqlite'}", json_serializer=lambda obj: json.dumps(obj, default=str))
        Base.metadata.create_all(engine)
        self.db = SQLSession(engine)
        self.compiled = compile_v051(load_scientific_v051(ROOT / "studies/networks_error_detection_parity_f1/v0.5"))
        self.version = activate(self.db, self.compiled, make_active=True, allow_unified_candidate=True)
        self.runtime = SessionRuntime(SimpleNamespace(load=lambda *_: self.compiled))
        self.tmp = research_dir if research_dir is not None else tmp_path
        self.settings = SimpleNamespace(
            app_environment=env, enable_v051_internal_testing=internal, v051_internal_testing_token=SecretStr(TOKEN), enable_v051_unified_study=True,
            enable_research_version_selection=selector, web_session_secret=SecretStr("long-test-cookie-signing-secret-1234567890"),
            v051_internal_candidate_version="v0.5.5", app_build_id="sec-test", research_data_dir=self.tmp, required_capture_streams="screen",
            active_capture_max_age_seconds=30, database_url="sqlite:///:memory:")
        backend = ParticipantApplication.__new__(ParticipantApplication)
        backend.settings, backend.factory = self.settings, sessionmaker(bind=engine, expire_on_commit=False)
        backend.execution = SimpleNamespace(runtime=self.runtime)
        app = FastAPI()
        app.add_middleware(SessionMiddleware, secret_key=self.settings.web_session_secret.get_secret_value())
        app.include_router(participant_router(backend))
        self.client = TestClient(app)

    def csrf(self):
        page = self.client.get("/internal/master")
        return re.search(r'name="csrf" value="([^"]+)"', page.text).group(1), page

    def launch(self, **fields):
        token, _ = self.csrf()
        return self.client.post("/internal/master/launch", data={"section": "C2", "pedagogy": "P2", "mode": "teaching", "csrf": token, **fields},
                                follow_redirects=False)

    def sessions(self):
        self.db.expire_all()
        return self.db.scalars(select(Session)).all()

    def audit(self):
        path = self.tmp / rv.AUDIT_FILE if Path(self.tmp).is_dir() else None
        return [json.loads(x) for x in path.read_text().splitlines()] if path and path.exists() else []

    def close(self):
        self.db.close()
        _close_db(self._mem)


@pytest.fixture
def rig(tmp_path):
    r = Rig(tmp_path)
    yield r
    r.close()


# ------------------------------------------------------------------------------------------------------------ operator-channel gates
def test_without_the_selector_setting_every_experimental_request_is_refused_and_creates_no_session(tmp_path):
    r = Rig(tmp_path, selector=False)
    try:
        for fields in ({"teaching_version": "V4"}, {"assessment_bank": "C2_BANK_V2"}, {"teaching_version": "V4", "assessment_bank": "C2_BANK_V2"}):
            response = r.launch(**fields)
            assert response.status_code == 403 and "UNAUTHORIZED" in response.text
        assert r.sessions() == []
        assert [a["outcome"] for a in r.audit()] == ["REJECTED"] * 3
        ok = r.launch()                                                                         # the DEFAULT launch still works with the selector off
        assert ok.status_code == 303 and len(r.sessions()) == 1
        assert rv.session_pin(r.sessions()[0])["configuration_id"] == "A"
    finally:
        r.close()


def test_outside_the_development_environment_the_console_and_selector_do_not_exist(tmp_path):
    r = Rig(tmp_path, env="production")
    try:
        assert r.client.get("/internal/master").status_code == 404
        assert r.client.post("/internal/master/launch", data={"section": "C2", "pedagogy": "P2", "mode": "teaching", "csrf": "x",
                                                              "teaching_version": "V4"}, follow_redirects=False).status_code == 404
        assert r.sessions() == []
    finally:
        r.close()


def test_the_csrf_check_still_guards_the_selector(rig):
    rig.csrf()
    response = rig.client.post("/internal/master/launch", data={"section": "C2", "pedagogy": "P2", "mode": "teaching", "csrf": "forged",
                                                                "teaching_version": "V4"}, follow_redirects=False)
    assert response.status_code == 403 and rig.sessions() == []


@pytest.mark.parametrize("fields,config", [({}, "A"), ({"teaching_version": "V3", "assessment_bank": "C2_BANK_V2"}, "B"),
                                           ({"teaching_version": "V4", "assessment_bank": "C2_BANK_V1"}, "C"),
                                           ({"teaching_version": "V4", "assessment_bank": "C2_BANK_V2"}, "D")])
def test_an_authorized_operator_creates_a_pinned_session_for_each_configuration(rig, fields, config):
    response = rig.launch(**fields)
    assert response.status_code == 303
    (session,) = rig.sessions()
    pin = rv.session_pin(session)
    assert pin["configuration_id"] == config and pin["environment"] == "development" and pin["operator"]["channel"] == "master_console"
    assert pin["operator"]["authentication"].startswith("development_environment_gate") and len(pin["teaching"]["contract_sha256"]) == 64
    experimental = config != "A"
    assert [a["outcome"] for a in rig.audit()] == (["ACCEPTED", "SESSION_PINNED"] if experimental else [])
    if experimental:
        assert rig.audit()[-1]["session_id"] == str(session.id) and rig.audit()[-1]["configuration_id"] == config
    page = rig.client.get("/internal/master")
    assert f"Pinned configuration:</strong> {pin['configuration_label']}" in page.text


@pytest.mark.parametrize("fields", [{"teaching_version": "V9"}, {"assessment_bank": "C2_BANK_V3"}, {"teaching_version": "EKAGRAAI_CONTROLLED_C2_V4"},
                                    {"teaching_version": "../../etc/passwd"}, {"assessment_bank": "x" * 60}])
def test_unknown_or_malicious_values_are_rejected_and_never_replaced_by_a_default(rig, fields):
    response = rig.launch(**fields)
    assert response.status_code == 422 and rig.sessions() == []


def test_an_invalid_experimental_artifact_fails_the_launch_but_a_default_launch_still_works(rig, monkeypatch):
    monkeypatch.setitem(rv.TEACHING_VERSIONS, "V4", dict(rv.TEACHING_VERSIONS["V4"], contract_sha256="0" * 64))
    response = rig.launch(teaching_version="V4")
    assert response.status_code == 422 and "TEACHING_HASH_MISMATCH" in response.text and rig.sessions() == []
    page = rig.client.get("/internal/master").text
    assert "UNAVAILABLE: TEACHING_HASH_MISMATCH" in page
    assert rig.launch().status_code == 303 and len(rig.sessions()) == 1


def test_an_audit_write_failure_creates_no_experimental_session(tmp_path):
    blocked = tmp_path / "a-file"
    blocked.write_text("x")
    r = Rig(tmp_path, research_dir=blocked)
    try:
        response = r.launch(teaching_version="V4", assessment_bank="C2_BANK_V2")
        assert response.status_code == 503 and "AUDIT_WRITE_FAILED" in response.text and r.sessions() == []
        assert r.launch().status_code == 303 and len(r.sessions()) == 1                          # defaults need no audit and keep working
    finally:
        r.close()


def test_a_failure_after_the_selection_is_audited_rolls_the_session_back(rig, monkeypatch):
    real = rv.finalize_audit
    monkeypatch.setattr(rv, "finalize_audit", lambda *a, **k: (_ for _ in ()).throw(rv.SelectionError("AUDIT_WRITE_FAILED", "x")))
    response = rig.launch(teaching_version="V4")
    monkeypatch.setattr(rv, "finalize_audit", real)
    assert response.status_code == 503 and rig.sessions() == []


def test_changing_the_selector_never_modifies_an_existing_session(rig):
    rig.launch(teaching_version="V4", assessment_bank="C2_BANK_V2")
    first = rv.session_pin(rig.sessions()[0])
    rig.launch()                                                                                 # operator now launches the default configuration
    rig.launch(teaching_version="V3", assessment_bank="C2_BANK_V2")
    sessions = sorted(rig.sessions(), key=lambda s: s.created_at)
    assert [rv.session_pin(s)["configuration_id"] for s in sessions] == ["D", "A", "B"]
    assert rv.session_pin(sessions[0]) == first


def test_the_page_states_default_experimental_and_locked_in_words(tmp_path):
    for enabled in (False, True):
        r = Rig(tmp_path, selector=enabled)
        try:
            page = r.client.get("/internal/master").text
            assert "DEFAULT configuration" in page and "V3 — DEFAULT" in page and "V4 — EXPERIMENTAL" in page and "C2_BANK_V2 — EXPERIMENTAL" in page
            assert ("locked: requires enable_research_version_selection" in page) == (not enabled)
            assert "EXPERIMENTAL configuration (audited)" in page                                # the script's wording is present for the summary
        finally:
            r.close()


# --------------------------------------------------------------------------------------------------------------- internal API route
def internal(r, headers=None):
    return r.client.post("/internal/v051/session", headers={"x-ekagra-internal-unified": "true", **(headers or {})}, follow_redirects=False)


def test_internal_route_needs_the_token_before_the_selector_is_even_considered(rig):
    for headers in ({"x-ekagra-internal-teaching-version": "V4"}, {"x-ekagra-internal-test-token": "wrong", "x-ekagra-internal-teaching-version": "V4"}):
        assert internal(rig, headers).status_code == 404
    assert rig.sessions() == [] and rig.audit() == []


def test_internal_route_with_token_but_without_the_selector_setting_is_refused(tmp_path):
    r = Rig(tmp_path, selector=False)
    try:
        response = internal(r, {"x-ekagra-internal-test-token": TOKEN, "x-ekagra-internal-assessment-bank": "C2_BANK_V2"})
        assert response.status_code == 403 and r.sessions() == []
        assert internal(r, {"x-ekagra-internal-test-token": TOKEN}).status_code == 303                # unchanged behaviour without selector headers
        assert rv.session_pin(r.sessions()[0]) is None
    finally:
        r.close()


def test_internal_route_pins_when_authorized_and_audits_with_a_credential_fingerprint_only(rig):
    response = internal(rig, {"x-ekagra-internal-test-token": TOKEN, "x-ekagra-internal-teaching-version": "V4", "x-ekagra-internal-assessment-bank": "C2_BANK_V2"})
    assert response.status_code == 303
    (session,) = rig.sessions()
    pin = rv.session_pin(session)
    assert pin["configuration_id"] == "D" and pin["operator"]["channel"] == "internal_v051_api" and pin["operator"]["authentication"] == "shared_secret_header"
    assert TOKEN not in json.dumps(session.runtime_config_snapshot) and TOKEN not in (rig.tmp / rv.AUDIT_FILE).read_text()
    assert [a["outcome"] for a in rig.audit()] == ["ACCEPTED", "SESSION_PINNED"]
    assert internal(rig, {"x-ekagra-internal-test-token": TOKEN, "x-ekagra-internal-teaching-version": "V8"}).status_code == 422
    assert len(rig.sessions()) == 1


# ------------------------------------------------------------------------------------------------------- learners cannot reach it
def test_no_learner_facing_route_reads_a_selector_field():
    tree = ast.parse((ROOT / "src/solo_harness/web.py").read_text(encoding="utf-8"))
    names = ("teaching_version", "assessment_bank", "research_versions", "research_selection", "x_ekagra_internal_teaching_version")
    offenders = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            source = ast.get_source_segment((ROOT / "src/solo_harness/web.py").read_text(encoding="utf-8"), node) or ""
            if any(n in source for n in names):
                offenders[node.name] = True
    allowed = {"participant_router", "master_console_page", "master_console_launch", "internal_v051_session", "_research_selector_context", "_selection_http_error"}
    assert set(offenders) <= allowed, set(offenders) - allowed


def test_learner_posts_cannot_inject_a_pin_or_a_version(rig):
    """A session created by the ordinary route has no pin, and a forged pin placed in a learner-controlled place is not trusted."""
    assert rig.client.post("/session/actions/assessment-response", data={"teaching_version": "V4", "assessment_bank": "C2_BANK_V2"}).status_code in (400, 401, 403, 404, 409, 422)
    assert rig.sessions() == []
    forged = SimpleNamespace(runtime_config_snapshot={rv.PIN_KEY: {"schema": rv.PIN_SCHEMA, "teaching": {"version": "V4"}}})
    with pytest.raises(rv.SelectionError):
        rv.session_pin(forged)
