"""The C1 browser smoke test's safety guarantees, verified without PostgreSQL or a browser (default suite)."""
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "e2e"))

from c1_e2e_support.safety import APP_ENV_KEYS, assert_loopback_only, build_app_env  # noqa: E402
from c1_e2e_support.stub_provider import API_KEY, StubProvider  # noqa: E402

BASE = "postgresql+psycopg://u@{host}/postgres"


@pytest.mark.parametrize("url", [
    "postgresql+psycopg://u@127.0.0.1:54329/postgres", "postgresql+psycopg://u@localhost/postgres",
    "postgresql+psycopg://u@[::1]:5432/postgres", "postgresql+psycopg://u@/postgres?host=/tmp",
    "postgresql+psycopg://u@127.0.0.1/postgres?hostaddr=127.0.0.1",
])
def test_loopback_urls_are_accepted(url):
    assert_loopback_only(make_url(url), environ={})


@pytest.mark.parametrize("url", [
    "postgresql+psycopg://u@10.255.255.1/postgres",                       # remote host
    "postgresql+psycopg://u@db.example.com/postgres",
    "postgresql+psycopg://u@127.0.0.1.evil.example/postgres",             # look-alike hostname
    "postgresql+psycopg://u@127.0.0.1/postgres?host=evil.example",        # query override: URL authority says loopback, libpq does not
    "postgresql+psycopg://u@127.0.0.1/postgres?hostaddr=10.1.2.3",        # address override
    "postgresql+psycopg://u@127.0.0.1/postgres?host=127.0.0.1,evil.example",
    "postgresql+psycopg://u@/postgres",                                   # no explicit host: would fall back to PGHOST
])
def test_non_loopback_or_ambiguous_urls_are_refused(url):
    with pytest.raises(ValueError):
        assert_loopback_only(make_url(url), environ={})


@pytest.mark.parametrize("var", ["PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE"])
def test_environment_that_could_redirect_the_connection_is_refused(var):
    with pytest.raises(ValueError, match=var):
        assert_loopback_only(make_url("postgresql+psycopg://u@127.0.0.1/postgres"), environ={var: "10.0.0.1"})


def test_the_smoke_test_refuses_a_non_loopback_admin_url_before_connecting():
    """End to end: run the real smoke test against a non-routable remote address. A missing guard would hang on connect."""
    env = {"PATH": __import__("os").environ.get("PATH", ""), "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1",
           "EKAGRA_E2E_PG_ADMIN_URL": "postgresql+psycopg://u@127.0.0.1/postgres?host=10.255.255.1"}
    started = time.time()
    result = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider",
                             "tests/e2e/test_c1_browser_smoke.py::test_session_creation_overview_and_first_tutor_message"],
                            cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    assert result.returncode != 0 and "refusing" in result.stdout + result.stderr
    assert "effective host=['10.255.255.1']" in result.stdout + result.stderr
    assert time.time() - started < 60, "it must refuse immediately, not after a connection timeout"


def test_app_environment_is_explicit_complete_and_points_only_at_the_stub():
    env = build_app_env(path="/usr/bin", src="/src", workdir="/w", database_url="postgresql+psycopg://u@127.0.0.1/ekagra_e2e_x",
                        study_dir="/s", internal_token="t", research_dir="/r", provider_url="http://127.0.0.1:9", provider_key=API_KEY,
                        port=1234)
    assert set(env) == APP_ENV_KEYS                                         # nothing inherited, nothing missing
    assert env["AICREDITS_BASE_URL"].startswith("http://127.0.0.1:") and env["AICREDITS_API_KEY"] == API_KEY
    assert env["HOME"] == "/w"                                              # not the developer's home
    assert not any(k.startswith(("ENABLE_C1_TUTOR_WORD_CAPS", "C1_TUTOR_WORD_CAPS")) for k in env)   # word caps stay off


def test_stub_provider_binds_loopback_only_and_rejects_foreign_credentials():
    stub = StubProvider().start()
    try:
        assert stub.base_url.startswith("http://127.0.0.1:") and stub._server.server_address[0] == "127.0.0.1"

        def post(key, schema="V051TutorOutput"):
            body = json.dumps({"response_format": {"json_schema": {"name": schema}}, "messages": [{"content": "x"}]}).encode()
            req = urllib.request.Request(stub.base_url + "/chat/completions", data=body, method="POST",
                                         headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
            try:
                return urllib.request.urlopen(req, timeout=5).status
            except urllib.error.HTTPError as exc:
                return exc.code
        assert post("sk-some-real-looking-key") == 401 and stub.rejected_auth == 1      # a real key would be rejected, not served
        assert post(API_KEY) == 200 and stub.rejected_auth == 1
        assert post(API_KEY, schema="SomeAssessmentRole") == 400                        # no script -> explicit error, never a guess
    finally:
        stub.stop()


def test_a_developer_dotenv_cannot_reach_the_app_under_test(tmp_path):
    """The app runs from a directory holding only symlinks to alembic.ini/migrations (see conftest), never the repo root, so a
    developer .env (which could carry real provider keys or enable features) is never read. A control run from the directory that
    does hold the .env proves the .env mechanism is live, so the isolation is what protects the run."""
    decoy = tmp_path / "repo_root_with_dotenv"
    decoy.mkdir()
    (decoy / ".env").write_text('ENABLE_C1_TUTOR_WORD_CAPS=true\nC1_TUTOR_WORD_CAPS={"*": 5}\nAICREDITS_API_KEY=real-looking-developer-key\n')
    isolated = tmp_path / "c1-app"
    isolated.mkdir()
    (isolated / "alembic.ini").symlink_to(ROOT / "alembic.ini")
    (isolated / "migrations").symlink_to(ROOT / "migrations")
    env = build_app_env(path=__import__("os").environ.get("PATH", ""), src=str(ROOT / "src"), workdir=str(isolated),
                        database_url="postgresql+psycopg://u@127.0.0.1:1/ekagra_e2e_x", study_dir=str(tmp_path), internal_token="t",
                        research_dir=str(tmp_path), provider_url="http://127.0.0.1:9", provider_key=API_KEY, port=1)
    probe = ("from solo_harness.config import Settings; s = Settings(); "
             "print(s.enable_c1_tutor_word_caps, dict(s.c1_tutor_word_caps), s.aicredits_api_key.get_secret_value())")

    def run(cwd):
        out = subprocess.run([sys.executable, "-c", probe], cwd=cwd, env=env, capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr
        return out.stdout.strip()

    assert run(isolated) == f"False {{}} {API_KEY}"                       # isolated run: caps off, the dummy key, nothing from .env
    assert run(decoy) == "True {'*': 5} " + API_KEY                       # control: a .env in the cwd DOES switch features on ...
    # ... (and never overrides what the test sets explicitly, such as the provider key).
