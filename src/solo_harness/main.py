import logging
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from solo_harness import __version__
from solo_harness.bootstrap import bootstrap
from solo_harness.config import get_settings
from solo_harness.runtime import count_driven_assessment


def create_app(execution=None) -> FastAPI:
    state = {"ready": False, "error": None, "catalog": None}
    settings = get_settings()
    from solo_harness.web import ParticipantApplication, participant_router
    from solo_harness.runtime.ai import OpenAICompatibleClient
    participant_application = ParticipantApplication(None, settings, execution=execution)
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with AsyncExitStack() as stack:
            try:
                client = participant_application.execution.client
                if isinstance(client, OpenAICompatibleClient):
                    await stack.enter_async_context(client.connection_pool())
                for section, sha in count_driven_assessment.verify_deployment(settings).items():  # no-op unless required
                    logging.getLogger("uvicorn.error").info("count-driven %s candidate bank verified sha256=%s", section, sha)
                state["catalog"] = bootstrap(get_settings())
                participant_application.execution.runtime.catalog = state["catalog"]
                await participant_application.recover_persisted_operations()
                state["ready"] = True
            except Exception as exc:
                state["error"] = str(exc)
                raise
            try:
                yield
            finally:
                state["ready"] = False
    app = FastAPI(title="SOLO Harness", version=__version__, lifespan=lifespan)
    app.add_middleware(SessionMiddleware, secret_key=settings.web_session_secret.get_secret_value(), https_only=False, same_site="lax")
    app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")
    @app.get("/health/live")
    async def live(): return {"status": "live"}
    @app.get("/health/ready")
    async def ready(response: Response):
        if not state["ready"]:
            response.status_code = 503
            return {"status": "not_ready"}
        return {"status": "ready"}
    @app.get("/version")
    async def version(): return {"version": __version__, "build_id": get_settings().app_build_id}
    app.include_router(participant_router(participant_application))
    return app

app = create_app()
