"""Fixtures for the C1 browser smoke test (tests/e2e/test_c1_browser_smoke.py).

Safety model (every point is enforced here, not just documented):
* Opt-in. Nothing runs unless EKAGRA_E2E_PG_ADMIN_URL is set; the default `pytest` run skips these tests.
* Disposable database. The stack CREATEs its own uniquely named database (ekagra_e2e_<random>) on the server named by
  EKAGRA_E2E_PG_ADMIN_URL and DROPs it afterwards. It never connects to, reads or alters any other database. The admin URL must
  be loopback (127.0.0.1 / localhost / ::1); anything else is refused. Point it at a throwaway server (see README).
* No external provider. The app is configured with explicit provider settings that point at the in-process stub, with a dummy
  key the stub verifies. The app runs from a temporary working directory that contains only symlinks to alembic.ini and
  migrations/, and with a minimal explicit environment, so a developer .env file or shell variables cannot reach it.
* Migrations run only against that disposable database (the app's normal startup, exactly as in production).
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
import urllib.request
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from c1_e2e_support.safety import assert_loopback_only, build_app_env

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))

ADMIN_ENV = "EKAGRA_E2E_PG_ADMIN_URL"
STUDY_DIR = ROOT / "studies" / "networks_error_detection_parity_f1" / "v0.5"
INTERNAL_TOKEN = "e2e-internal-token-not-a-secret"


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    setattr(item, "rep_" + call.when, outcome.get_result())


def _psycopg_dsn(sqlalchemy_url) -> str:
    return sqlalchemy_url.set(drivername="postgresql").render_as_string(hide_password=False)


def _free_port() -> int:
    import socket
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _run_stack(tmp_path_factory, *, provider, models=("stub", "stub"), timeout_seconds=20, on_teardown=None):
    """Start the disposable database + the app against `provider` (anything with .base_url and the API key it expects), yield the
    stack namespace, and release everything in a finally block. Shared by the stub stack and the opt-in real-provider stack."""
    raw = os.environ.get(ADMIN_ENV)
    if not raw:
        pytest.skip(f"set {ADMIN_ENV} (loopback PostgreSQL admin URL of a throwaway server) to run the C1 browser tests")
    psycopg = pytest.importorskip("psycopg")
    from sqlalchemy.engine import make_url

    admin = make_url(raw)
    try:
        assert_loopback_only(admin)          # checks the EFFECTIVE libpq host/hostaddr, before any connection is attempted
    except ValueError as exc:
        pytest.fail(f"{ADMIN_ENV}: {exc}; refusing")
    db_name = f"ekagra_e2e_{uuid.uuid4().hex[:12]}"
    db_url = admin.set(database=db_name)
    assert db_url.database == db_name and db_name.startswith("ekagra_e2e_")
    with psycopg.connect(_psycopg_dsn(admin), autocommit=True) as conn:
        conn.execute(f'CREATE DATABASE "{db_name}"')

    # Everything created from here on is released in the finally block, whatever fails (startup, a test, teardown).
    proc = log = None
    try:
        workdir = tmp_path_factory.mktemp("c1-app")
        (workdir / "alembic.ini").symlink_to(ROOT / "alembic.ini")      # bootstrap() reads these relative to the cwd; nothing else,
        (workdir / "migrations").symlink_to(ROOT / "migrations")        # in particular no .env
        research = workdir / "research-data"
        research.mkdir()
        port = _free_port()
        env = build_app_env(path=os.environ.get("PATH", ""), src=str(ROOT / "src"), workdir=str(workdir),
                            database_url=db_url.render_as_string(hide_password=False), study_dir=str(STUDY_DIR),
                            internal_token=INTERNAL_TOKEN, research_dir=str(research), provider_url=provider.base_url,
                            provider_key=provider.api_key, port=port, tutor_model=models[0], judge_model=models[1],
                            timeout_seconds=timeout_seconds)
        log_path = workdir / "app.log"
        log = open(log_path, "w")
        proc = subprocess.Popen([sys.executable, "-m", "solo_harness"], cwd=workdir, env=env, stdout=log, stderr=subprocess.STDOUT)
        base_url = f"http://127.0.0.1:{port}"

        def tail(n=40):
            return "\n".join(log_path.read_text(errors="replace").splitlines()[-n:])

        deadline = time.time() + 120
        while True:
            if proc.poll() is not None:
                pytest.fail(f"app exited during startup (code {proc.returncode}):\n{tail()}")
            try:
                if urllib.request.urlopen(base_url + "/health/ready", timeout=2).status == 200:
                    break
            except Exception:
                pass
            if time.time() > deadline:
                pytest.fail(f"app not ready within 120s:\n{tail()}")
            time.sleep(0.5)

        def query(sql, params=()):
            with psycopg.connect(_psycopg_dsn(db_url), autocommit=True) as conn:
                return conn.execute(sql, params).fetchall()

        yield SimpleNamespace(base_url=base_url, stub=provider, provider=provider, query=query, log_tail=tail, db_name=db_name,
                              log_path=log_path, db_url=db_url.render_as_string(hide_password=False))
        assert provider.rejected_auth == 0, "the app sent credentials other than the test configuration"
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
        if log is not None:
            log.close()
        if on_teardown is not None:
            on_teardown()
        with psycopg.connect(_psycopg_dsn(admin), autocommit=True) as conn:
            conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')


@pytest.fixture(scope="session")
def e2e_stack(tmp_path_factory):
    """Routine stack: deterministic in-process stub provider (no external call is possible)."""
    from c1_e2e_support.stub_provider import API_KEY, StubProvider

    stub = StubProvider().start()
    stub.api_key = API_KEY
    yield from _run_stack(tmp_path_factory, provider=stub, on_teardown=stub.stop)


REAL_FLAG = "EKAGRA_E2E_REAL_PROVIDER"
REAL_ENV_FILE = "EKAGRA_E2E_REAL_ENV_FILE"


@pytest.fixture(scope="session")
def real_stack(tmp_path_factory):
    """OPT-IN stack: the app talks to the real provider ONLY through the budget-enforcing loopback proxy (dummy key in the app).
    Requires EKAGRA_E2E_REAL_PROVIDER=1 and provider settings (EKAGRA_E2E_REAL_ENV_FILE, or EKAGRA_E2E_REAL_* variables)."""
    if os.environ.get(REAL_FLAG) != "1":
        pytest.skip(f"real-provider rehearsal is opt-in: set {REAL_FLAG}=1 (and provider settings) to run it")
    from c1_e2e_support.real_provider import PROXY_KEY, RealProviderProxy, load_provider_config
    try:
        cfg = load_provider_config(os.environ.get(REAL_ENV_FILE))
    except (RuntimeError, OSError) as exc:
        pytest.skip(f"real-provider configuration unavailable: {exc}")
    proxy = RealProviderProxy(cfg["base_url"], cfg["api_key"], max_calls=int(os.environ.get("EKAGRA_E2E_REAL_MAX_CALLS", "300")),
                              max_cost=float(os.environ.get("EKAGRA_E2E_REAL_MAX_COST", "40"))).start()
    proxy.api_key = PROXY_KEY
    proxy.models = (cfg["tutor_model"], cfg["judge_model"])
    yield from _run_stack(tmp_path_factory, provider=proxy, models=proxy.models, timeout_seconds=60, on_teardown=proxy.stop)


@pytest.fixture(scope="session")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    pw = sync_api.sync_playwright().start()
    launched, errors = None, []
    for kwargs in ({"channel": os.environ.get("EKAGRA_E2E_BROWSER_CHANNEL", "chrome")}, {}):     # installed Chrome, else bundled Chromium
        try:
            launched = pw.chromium.launch(headless=os.environ.get("EKAGRA_E2E_HEADED") != "1", **kwargs)
            break
        except Exception as exc:                                                                   # noqa: BLE001
            errors.append(str(exc).splitlines()[0])
    if launched is None:
        pw.stop()
        pytest.skip("no usable browser (install Chrome or run `python -m playwright install chromium`): " + "; ".join(errors))
    yield launched
    launched.close()
    pw.stop()


def _session_factory(stack, browser, request, tmp_path_factory, *, reset):
    opened = []
    e2e_stack = stack
    if reset:
        e2e_stack.stub.reset()

    def make(pedagogy="P2"):
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        resp = ctx.request.post(e2e_stack.base_url + "/internal/v051/session", max_redirects=0, headers={
            "x-ekagra-internal-test-token": INTERNAL_TOKEN, "x-ekagra-internal-unified": "true",
            "x-ekagra-internal-pedagogy": pedagogy})
        assert resp.status == 303, f"session creation failed: HTTP {resp.status}"
        session_id = re.search(r"/session/([0-9a-f-]{36})/open", resp.headers["x-ekagra-internal-open-path"]).group(1)
        page.goto(e2e_stack.base_url + "/session")
        page.wait_for_load_state("networkidle")
        opened.append((ctx, page))
        return SimpleNamespace(ctx=ctx, page=page, session_id=session_id)

    yield make
    failed = getattr(request.node, "rep_call", None) is not None and request.node.rep_call.failed
    if failed:
        out = tmp_path_factory.getbasetemp() / "e2e-artifacts" / re.sub(r"\W+", "_", request.node.name)
        out.mkdir(parents=True, exist_ok=True)
        for index, (_, page) in enumerate(opened):
            try:
                page.screenshot(path=str(out / f"page{index}.png"), full_page=True)
                (out / f"page{index}.txt").write_text(page.inner_text("body"))
            except Exception:                                                                       # noqa: BLE001
                pass
        (out / "app.log.tail").write_text(e2e_stack.log_tail(120))
        print(f"\n[e2e diagnostics] screenshots, page text and app log tail saved in {out}")
    for ctx, _ in opened:
        ctx.close()


@pytest.fixture
def new_session(e2e_stack, browser, request, tmp_path_factory):
    """Factory: a fresh browser context with a fresh internal C1 session (stub provider). Dumps diagnostics if the test fails."""
    yield from _session_factory(e2e_stack, browser, request, tmp_path_factory, reset=True)


@pytest.fixture
def real_session(real_stack, browser, request, tmp_path_factory):
    """Same, against the opt-in real-provider stack (provider faults are queued on the proxy; nothing is reset between tests)."""
    yield from _session_factory(real_stack, browser, request, tmp_path_factory, reset=False)
