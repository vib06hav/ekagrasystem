import sys


def test_app_module_exports_factory(monkeypatch, tmp_path):
    """Hermetic: independent of the developer's shell environment and of any .env file.

    solo_harness.main builds an app at import time, so the environment is patched, the cached settings are cleared and the
    module is re-imported fresh. Nothing connects to a database (the engine is lazy); monkeypatch restores everything.
    """
    from solo_harness.config import get_settings

    monkeypatch.chdir(tmp_path)  # Settings reads ".env" from the working directory; keep any real one out of this test
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://hermetic:hermetic@127.0.0.1:1/hermetic")
    monkeypatch.setenv("STUDY_DIR", str(tmp_path))
    monkeypatch.delitem(sys.modules, "solo_harness.main", raising=False)
    get_settings.cache_clear()
    try:
        from solo_harness.main import create_app

        app = create_app()
        assert app.title == "SOLO Harness"
    finally:
        get_settings.cache_clear()  # never leak the fake settings into other tests
