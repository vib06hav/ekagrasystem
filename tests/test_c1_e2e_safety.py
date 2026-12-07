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


# ------------------------------------------------------------------------------------------------------------- real-provider proxy
def _post(url, key, schema="V051TutorOutput", system="You are a Tutor."):
    body = json.dumps({"model": "m", "response_format": {"json_schema": {"name": schema}}, "messages": [{"content": system}]}).encode()
    req = urllib.request.Request(url + "/chat/completions", data=body, method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


def test_real_provider_proxy_holds_the_key_enforces_a_budget_and_injects_faults():
    """Verified offline: the 'upstream' is the local stub, so no network and no real credential are involved."""
    from c1_e2e_support.real_provider import PROXY_KEY, RealProviderProxy
    upstream = StubProvider().start()
    secret = "sk-this-is-the-real-upstream-key-do-not-leak"
    proxy = RealProviderProxy(upstream.base_url, secret, max_calls=6, max_cost=5.0)
    # The proxy forwards with the real key, so give the upstream stub that key to accept it.
    import c1_e2e_support.stub_provider as stub_module
    original = stub_module.API_KEY
    stub_module.API_KEY = secret
    proxy.start()
    try:
        assert proxy.base_url.startswith("http://127.0.0.1:") and proxy._server.server_address[0] == "127.0.0.1"
        assert _post(proxy.base_url, secret)[0] == 401 and proxy.rejected_auth == 1, "the app-facing key is the dummy; the real key is refused"
        status, body = _post(proxy.base_url, PROXY_KEY)
        assert status == 200 and body["choices"][0]["message"]["parsed"]["learner_message"]            # forwarded to the upstream with the real key
        # fault injection, limited to one schema
        proxy.inject("http429", 1, "V051TutorOutput")
        assert _post(proxy.base_url, PROXY_KEY)[0] == 429
        assert _post(proxy.base_url, PROXY_KEY)[0] == 200                                               # the fault was consumed
        proxy.inject("malformed", 1, "V051TutorOutput")
        status, body = _post(proxy.base_url, PROXY_KEY, schema="ConversationJudgeOutput")               # other schema: untouched
        assert status == 200 and "decision" in body["choices"][0]["message"]["parsed"]
        status, body = _post(proxy.base_url, PROXY_KEY)
        assert status == 200 and body["choices"][0]["message"]["content"].startswith('{"learner_message"')   # truncated JSON, as injected
        proxy.inject("judge_continue", 1, "ConversationJudgeOutput")
        _, body = _post(proxy.base_url, PROXY_KEY, schema="ConversationJudgeOutput")
        assert json.loads(body["choices"][0]["message"]["content"])["decision"] == "CONTINUE"
        # budget: the next calls are refused with a non-retryable 402 and the harness is told
        assert proxy.calls == 6
        assert _post(proxy.base_url, PROXY_KEY)[0] == 402 and proxy.budget_exhausted
        # the key never appears in anything the proxy records
        assert secret not in json.dumps(proxy.log, default=str) and secret not in json.dumps(proxy.summary(), default=str)
    finally:
        stub_module.API_KEY = original
        proxy.stop()
        upstream.stop()


def test_provider_config_loading_never_echoes_values(tmp_path):
    from c1_e2e_support.real_provider import load_provider_config
    env = tmp_path / "provider.env"
    env.write_text("AICREDITS_API_KEY=sk-secret-value-123\nAICREDITS_BASE_URL=https://gateway.example/v1/\nTUTOR_MODEL=m1\n")
    with pytest.raises(RuntimeError) as err:                               # judge model missing: the error names the setting, not any value
        load_provider_config(str(env), environ={})
    assert "judge_model" in str(err.value) and "sk-secret-value-123" not in str(err.value)
    env.write_text(env.read_text() + "JUDGE_MODEL=m2\n")
    cfg = load_provider_config(str(env), environ={})
    assert cfg["base_url"] == "https://gateway.example/v1" and cfg["tutor_model"] == "m1" and cfg["judge_model"] == "m2"
    assert load_provider_config(None, environ={"EKAGRA_E2E_REAL_API_KEY": "k", "EKAGRA_E2E_REAL_BASE_URL": "http://x/v1",
                                               "EKAGRA_E2E_REAL_TUTOR_MODEL": "a", "EKAGRA_E2E_REAL_JUDGE_MODEL": "b"})["api_key"] == "k"
    with pytest.raises(RuntimeError):                                       # nothing configured: refuses rather than guessing
        load_provider_config(None, environ={})
