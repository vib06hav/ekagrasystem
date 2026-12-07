"""Safety checks for the C1 browser smoke test, kept separate so they are unit-tested in the default suite
(tests/test_c1_e2e_safety.py) without needing PostgreSQL or a browser."""
from __future__ import annotations

import os

LOOPBACK = {"127.0.0.1", "localhost", "::1"}
# libpq reads these from the environment when the URL does not pin them, and they would silently redirect the connection.
REDIRECTING_ENV = ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE")
APP_ENV_KEYS = {
    "PATH", "PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "PYTHONUNBUFFERED", "HOME", "DATABASE_URL", "STUDY_DIR",
    "ENABLE_V051_UNIFIED_STUDY", "ENABLE_V051_INTERNAL_TESTING", "ENABLE_CONTROLLED_C1_FULL_PILOT", "ENABLE_CONTROLLED_C11_PILOT",
    "V051_INTERNAL_TESTING_TOKEN", "RESEARCH_DATA_DIR", "AICREDITS_BASE_URL", "AICREDITS_API_KEY", "TUTOR_MODEL", "JUDGE_MODEL",
    "LLM_REQUEST_TIMEOUT_SECONDS", "APP_HOST", "APP_PORT",
}


def _local(host: str) -> bool:
    return host in LOOPBACK or host.startswith("/")          # loopback name/address, or a local unix-socket directory


def assert_loopback_only(sqlalchemy_url, environ=os.environ) -> None:
    """Raise ValueError unless every host/address libpq would actually use for this URL is local.

    Checks the EFFECTIVE connection parameters, not just the URL authority: `...@127.0.0.1/db?host=remote` and `?hostaddr=...`
    pass a naive host check but connect elsewhere."""
    from psycopg.conninfo import conninfo_to_dict
    effective = conninfo_to_dict(sqlalchemy_url.set(drivername="postgresql").render_as_string(hide_password=False))
    hosts = [h for h in (effective.get("host") or "").split(",") if h]
    addrs = [a for a in (effective.get("hostaddr") or "").split(",") if a]
    if not hosts:
        raise ValueError("an explicit loopback host is required in the admin URL")
    if not all(_local(h) for h in hosts) or not all(a in LOOPBACK for a in addrs):
        raise ValueError(f"admin URL must connect only to loopback (effective host={hosts}, hostaddr={addrs})")
    for var in REDIRECTING_ENV:
        if environ.get(var):
            raise ValueError(f"{var} is set in the environment and could redirect the connection; unset it")


def build_app_env(*, path: str, src: str, workdir: str, database_url: str, study_dir: str, internal_token: str, research_dir: str,
                  provider_url: str, provider_key: str, port: int, tutor_model: str = "stub", judge_model: str = "stub",
                  timeout_seconds: int = 20) -> dict:
    """The complete, explicit environment of the app under test. Nothing is inherited from the developer's shell."""
    env = {
        "PATH": path, "PYTHONPATH": src, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1", "HOME": workdir,
        "DATABASE_URL": database_url, "STUDY_DIR": study_dir,
        "ENABLE_V051_UNIFIED_STUDY": "true", "ENABLE_V051_INTERNAL_TESTING": "true",
        "ENABLE_CONTROLLED_C1_FULL_PILOT": "true", "ENABLE_CONTROLLED_C11_PILOT": "true",
        "V051_INTERNAL_TESTING_TOKEN": internal_token, "RESEARCH_DATA_DIR": research_dir,
        "AICREDITS_BASE_URL": provider_url, "AICREDITS_API_KEY": provider_key, "TUTOR_MODEL": tutor_model, "JUDGE_MODEL": judge_model,
        "LLM_REQUEST_TIMEOUT_SECONDS": str(timeout_seconds), "APP_HOST": "127.0.0.1", "APP_PORT": str(port),
        # word caps are deliberately NOT enabled (they default to off and ship no limits)
    }
    assert set(env) == APP_ENV_KEYS
    return env
