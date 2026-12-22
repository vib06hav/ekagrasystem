"""Real browser against the application routes with a local scripted provider."""
import json
import os
import socket
import threading
import time
from datetime import timezone
from types import SimpleNamespace

import pytest
import uvicorn
from fastapi import FastAPI
from playwright.sync_api import sync_playwright
from pydantic import SecretStr
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from starlette.middleware.sessions import SessionMiddleware
from starlette.staticfiles import StaticFiles

from solo_harness.db.base import Base
from solo_harness.db.models import LLMCall
from solo_harness.runtime.ai import AIExecutionRuntime, PreparedLLMRequest, RawLLMResponse
from solo_harness.runtime.engine import SessionRuntime
from solo_harness.studies.activation import activate
from solo_harness.studies.scientific_v051 import load_scientific_v051
from solo_harness.studies.v051_native_compiler import compile_v051
from solo_harness.web import ParticipantApplication, participant_router
from test_unified_c1_c4_sqlite_runtime import SCIENTIFIC, _close_db, _db, _settings


class BrowserClient:
    def prepare(self, request):
        return PreparedLLMRequest(request, {}, "{}", {})

    async def send(self, prepared):
        request = prepared.request
        if request.logical_role == "CONVERSATION_JUDGE":
            value = {"decision": "ADVANCE", "guidance": "Complete."}
        else:
            context = json.loads(request.messages[0].content.split("[ISOLATED_C4_TUTOR_CONTEXT]\n", 1)[1].split("\n[OUTPUT_SCHEMA]", 1)[0])
            active = context["active_move"]
            ready = active["response_policy"] != "guided" or active.get("learner_reply_pending_evaluation", False)
            value = {"learner_message": "Consider the checking relationship.", "ready_for_judge": ready}
        return RawLLMResponse(None, 200, json.dumps(value), {}, value, "stop", False, {}, 1)


def test_c4_teaching_and_fixed_assessment_in_browser(tmp_path):
    def sqlite_timestamp(call, _):
        if call.started_at and call.started_at.tzinfo is None:
            call.started_at = call.started_at.replace(tzinfo=timezone.utc)
    event.listen(LLMCall, "load", sqlite_timestamp)
    metadata_db = _db()
    engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'browser.sqlite'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    compiled = compile_v051(load_scientific_v051(SCIENTIFIC))
    with Session(engine) as db:
        activate(db, compiled, make_active=True, allow_unified_candidate=True)
    settings = SimpleNamespace(**vars(_settings()), app_environment="development", enable_v051_internal_testing=False,

        web_session_secret=SecretStr("browser-test-session-secret"), v051_internal_candidate_version="v0.5.5",
        app_build_id="browser-test", research_data_dir=tmp_path, required_capture_streams="screen",
        active_capture_max_age_seconds=30, database_url="sqlite:///:memory:", require_active_capture=False,
        enable_f1_v04_development=False, idempotency_retention_seconds=43200, llm_stale_grace_seconds=30)
    runtime = SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
    backend = ParticipantApplication.__new__(ParticipantApplication)
    backend.settings = settings
    backend.factory = sessionmaker(bind=engine, expire_on_commit=False)
    backend.execution = AIExecutionRuntime(runtime, BrowserClient(), settings)
    app = FastAPI()
    app.add_middleware(SessionMiddleware, secret_key=settings.web_session_secret.get_secret_value())
    app.include_router(participant_router(backend))
    app.mount("/static", StaticFiles(directory="src/solo_harness/static"), name="static")
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        with sync_playwright() as playwright:
            executable = os.getenv("EKAGRA_TEST_CHROMIUM")
            browser = playwright.chromium.launch(executable_path=executable,
                                                 channel=None if executable else "chrome", headless=True)
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(url + "/internal/master")
            page.locator('input[name="section"][value="C4"]').check()
            page.locator('input[name="pedagogy"][value="P2"]').check()
            page.get_by_role("button", name="Launch in learner interface").click()
            page.wait_for_url("**/session")
            key = page.locator('form[hx-post="/session/actions/begin"] input[name="idempotency_key"]').input_value()
            assert page.request.post(url + "/session/actions/begin", form={"idempotency_key": key}).ok
            page.reload()
            assert page.locator('[data-controlled-c4-visual]').count() == 1
            assert page.locator('[data-controlled-c4-visual]').get_attribute("data-visual-stage") == "prompt"
            assert page.locator('[data-unified-visual]').count() == 0
            key = page.locator('form[hx-post="/session/actions/tutor-message"] input[name="idempotency_key"]').input_value()
            assert page.request.post(url + "/session/actions/tutor-message", form={"idempotency_key": key, "learner_text": "I do not know"}).ok
            page.reload()
            assert page.locator('[data-controlled-c4-visual]').count() == 2
            assert page.locator('[data-unified-visual]').count() == 0
            assert page.locator('form[hx-post="/session/actions/c11-next"] button').is_enabled()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.set_viewport_size({"width": 1280, "height": 800})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.goto(url + "/internal/master")
            page.locator('input[name="section"][value="C4"]').check()
            page.locator('input[name="mode"][value="assessment"]').check()
            page.get_by_role("button", name="Launch in learner interface").click()
            page.wait_for_url("**/session")
            assert page.locator('fieldset.mcq').count() == 3
            assert page.locator('.assessment-subjective textarea').count() == 1
            assert "correct_option_id" not in page.content()
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        sock.close()
        engine.dispose()
        _close_db(metadata_db)
        event.remove(LLMCall, "load", sqlite_timestamp)
