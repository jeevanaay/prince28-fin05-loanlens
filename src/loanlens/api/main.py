"""App factory: build a fully wired FastAPI app from settings."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import APIRouter, FastAPI

from loanlens.api.errors import register_error_handlers
from loanlens.api.middleware import request_context
from loanlens.api.routes import chat, documents, health, ingest, search
from loanlens.config import Settings, get_settings
from loanlens.db.llm_calls import make_recorder
from loanlens.db.session import make_engine, make_sessionmaker
from loanlens.ingest.embed import build_embedder
from loanlens.llm.gateway import build_gateway
from loanlens.logging_setup import setup_logging

logger = logging.getLogger("loanlens")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings.log_level)
    engine = make_engine(settings)  # no connection is opened yet

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("starting", extra={"status": settings.app_env})
        worker = None
        if settings.worker_in_api:  # no separate worker service here: run one in this process
            from loanlens.workers.main import run_embedded  # imported late: it reads .env

            worker = asyncio.create_task(run_embedded(settings))
        yield
        if worker:
            worker.cancel()
            with suppress(asyncio.CancelledError):
                await worker
        if getattr(app.state, "queue", None):
            await app.state.queue.close()
        if hasattr(app.state.embedder, "aclose"):
            await app.state.embedder.aclose()
        await engine.dispose()  # close every pooled connection on shutdown

    app = FastAPI(title=settings.app_name, version="0.3.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.system_prompt = chat.load_prompt(settings.prompts_dir)  # missing file: no start
    app.state.gateway = build_gateway(settings, make_recorder(app.state.sessionmaker))
    app.state.embedder = build_embedder(settings)  # None without a key: /v1/search answers 503
    app.state.query_vectors = {}  # question -> vector, so a repeated question costs nothing

    app.middleware("http")(request_context)
    register_error_handlers(app)

    v1 = APIRouter(prefix="/v1")
    v1.include_router(documents.router)
    v1.include_router(chat.router)
    v1.include_router(ingest.router)
    v1.include_router(search.router)
    app.include_router(health.router)
    app.include_router(v1)
    return app
