"""Fixtures for the Phase 4.3 live-session tests (tests/e2e_c2): the REAL app process, a disposable PostgreSQL database, a real Chrome and a
deterministic local provider stub.  Same safety model as tests/e2e/conftest.py: opt-in via EKAGRA_E2E_PG_ADMIN_URL (loopback only), its own
uniquely named database that is dropped afterwards, an explicit minimal environment (no .env, no inherited secrets), no external provider."""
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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "e2e"))
sys.path.insert(0, str(Path(__file__).parent))
from c1_e2e_support.safety import assert_loopback_only, build_app_env  # noqa: E402
from c2_support.stub_c2 import API_KEY, StubC2  # noqa: E402

ADMIN_ENV = "EKAGRA_E2E_PG_ADMIN_URL"
STUDY_DIR = ROOT / "studies" / "networks_error_detection_parity_f1" / "v0.5"
INTERNAL_TOKEN = "e2e-c2-internal-token-not-a-secret"


def _dsn(url) -> str:
    return url.set(drivername="postgresql").render_as_string(hide_password=False)


def _free_port() -> int:
    import socket
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _live_app(tmp_path_factory, make_stub, extra_env=None):
    """The live-app environment, parametrised by the provider stand-in (``make_stub`` returns a started stub exposing ``base_url``, ``stop()``,
    ``rejected_auth``).  ``live`` uses the marker stub; ``live_scripted`` (Phase 4.7) uses the scripted authored-text Tutor."""
    raw = os.environ.get(ADMIN_ENV)
    if not raw:
        pytest.skip(f"set {ADMIN_ENV} (loopback PostgreSQL admin URL of a throwaway server) to run the live C2 tests")
    psycopg = pytest.importorskip("psycopg")
    from sqlalchemy.engine import make_url
    admin = make_url(raw)
    assert_loopback_only(admin)
    db_name = f"ekagra_e2e_{uuid.uuid4().hex[:12]}"
    db_url = admin.set(database=db_name)
    with psycopg.connect(_dsn(admin), autocommit=True) as conn:
        conn.execute(f'CREATE DATABASE "{db_name}"')
    stub = proc = log = None
    try:
        stub = make_stub()
        workdir = tmp_path_factory.mktemp("c2-app")
        (workdir / "alembic.ini").symlink_to(ROOT / "alembic.ini")
        (workdir / "migrations").symlink_to(ROOT / "migrations")
        research = workdir / "research-data"
        research.mkdir()
        port = _free_port()
        env = build_app_env(path=os.environ.get("PATH", ""), src=str(ROOT / "src"), workdir=str(workdir), database_url=db_url.render_as_string(hide_password=False),
                            study_dir=str(STUDY_DIR), internal_token=INTERNAL_TOKEN, research_dir=str(research), provider_url=stub.base_url,
                            provider_key=API_KEY, port=port)
        env.update({"APP_ENV": "development", "ENABLE_RESEARCH_VERSION_SELECTION": "true"})          # the explicit, isolated authorization
        env.update(extra_env or {})
        log_path = workdir / "app.log"
        log = open(log_path, "w")
        proc = subprocess.Popen([sys.executable, "-m", "solo_harness"], cwd=workdir, env=env, stdout=log, stderr=subprocess.STDOUT)
        base_url = f"http://127.0.0.1:{port}"
        deadline = time.time() + 120
        while True:
            if proc.poll() is not None:
                pytest.fail("app exited during startup:\n" + "\n".join(log_path.read_text(errors="replace").splitlines()[-40:]))
            try:
                if urllib.request.urlopen(base_url + "/health/ready", timeout=2).status == 200:
                    break
            except Exception:
                pass
            if time.time() > deadline:
                pytest.fail("app not ready within 120s")
            time.sleep(0.5)

        def query(sql, params=()):
            with psycopg.connect(_dsn(db_url), autocommit=True) as conn:
                return conn.execute(sql, params).fetchall()

        yield SimpleNamespace(base_url=base_url, stub=stub, query=query, research_dir=research, log_path=log_path, db_name=db_name)
        assert stub.rejected_auth == 0
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
        if log is not None:
            log.close()
        if stub is not None:
            stub.stop()
        with psycopg.connect(_dsn(admin), autocommit=True) as conn:
            conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')


@pytest.fixture(scope="session")
def live(tmp_path_factory):
    yield from _live_app(tmp_path_factory, lambda: StubC2().start())


@pytest.fixture(scope="session")
def live_scripted(tmp_path_factory):
    """Phase 4.7: same isolated app, but the provider stand-in speaks the AUTHORED text of each move (non-model scripted Tutor)."""
    sys.path.insert(0, str(ROOT / "tools" / "research"))
    import c2_scripted_tutor_stub as scripted
    yield from _live_app(tmp_path_factory, lambda: scripted.make_stub().start())


@pytest.fixture(scope="session")
def live_scripted_observe(tmp_path_factory):
    """Phase 4.7: as ``live_scripted`` but the SERVER PROCESS is started with EKAGRA_TUTOR_CLAIM_VALIDATION=observe (rehearsal canary)."""
    sys.path.insert(0, str(ROOT / "tools" / "research"))
    import c2_scripted_tutor_stub as scripted
    yield from _live_app(tmp_path_factory, lambda: scripted.make_stub().start(), extra_env={"EKAGRA_TUTOR_CLAIM_VALIDATION": "observe"})


@pytest.fixture(scope="session")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    pw = sync_api.sync_playwright().start()
    launched = None
    for kwargs in ({"channel": "chrome"}, {}):
        try:
            launched = pw.chromium.launch(headless=True, **kwargs)
            break
        except Exception:                                                                          # noqa: BLE001
            continue
    if launched is None:
        pw.stop()
        pytest.skip("no usable browser")
    yield launched
    launched.close()
    pw.stop()
