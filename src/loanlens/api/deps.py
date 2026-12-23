"""Dependencies: endpoints ask for these instead of building them."""

import asyncio
import json
import secrets
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from loanlens.config import Settings
from loanlens.db.ingest_jobs import IngestRepository
from loanlens.db.llm_calls import UsageRepository
from loanlens.db.repository import DocumentRepository
from loanlens.ingest.embed import Embedder
from loanlens.llm.gateway import LLMGateway
from loanlens.retrieval.retriever import Retriever
from loanlens.workers.queue import Queue


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One database session per request, closed automatically afterwards."""
    state = request.app.state

    # Support both names used by the app and older tests.
    session_factory = getattr(state, "session_factory", None)
    if session_factory is None:
        session_factory = state.sessionmaker

    async with session_factory() as session:
        yield session


# Backward-compatible name.
get_session = get_db_session


def get_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DocumentRepository:
    """Create the document repository for the current database session."""
    return DocumentRepository(session)


# Both names refer to the exact same dependency function.
get_repo = get_repository


async def check_db(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> bool:
    """Can we run SELECT 1 within 2 seconds?"""
    try:
        await asyncio.wait_for(
            session.execute(text("SELECT 1")),
            timeout=2,
        )
        return True
    except Exception:
        return False


def get_gateway(request: Request) -> LLMGateway:
    return request.app.state.gateway


async def get_usage_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> UsageRepository:
    return UsageRepository(session)


async def get_ingest_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> IngestRepository:
    return IngestRepository(session)


async def get_queue(request: Request) -> Queue:
    """Connect to Redis on first use, so the API starts even when Redis is down."""
    state = request.app.state

    if getattr(state, "queue", None) is None:
        try:
            state.queue = await Queue.connect(state.settings.redis_url)
        except Exception as exc:
            detail = "The job queue (Redis) cannot be reached."
            raise HTTPException(status_code=503, detail=detail) from exc

    return state.queue


def get_manifest(request: Request) -> list[dict]:
    """The newest manifest line per URL."""
    path = request.app.state.settings.manifest_file

    if not path.is_file():
        return []

    latest: dict[str, dict] = {}

    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue

        latest[record["url"]] = record

    return list(latest.values())


def require_admin(
    request: Request,
    x_admin_token: Annotated[str, Header()] = "",
) -> None:
    """Starting an ingestion spends time and money: it needs the admin token."""
    settings: Settings = request.app.state.settings

    if not settings.admin_token:
        if settings.app_env == "local":
            return
        raise HTTPException(
            status_code=403,
            detail="Set ADMIN_TOKEN to allow ingestion here.",
        )

    if not secrets.compare_digest(x_admin_token, settings.admin_token):
        raise HTTPException(
            status_code=401,
            detail="Missing or wrong X-Admin-Token header.",
        )


def get_embedder(request: Request) -> Embedder:
    embedder = request.app.state.embedder

    if embedder is None:
        detail = "No embedding model is configured: set GEMINI_API_KEY."
        raise HTTPException(status_code=503, detail=detail)

    return embedder


async def get_retriever(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
) -> Retriever:
    state = request.app.state

    return Retriever(
        session,
        embedder,
        state.settings,
        state.query_vectors,
    )


# Dependency aliases

SettingsDep = Annotated[Settings, Depends(get_app_settings)]
SessionDep = Annotated[AsyncSession, Depends(get_db_session)]

RepositoryDep = Annotated[DocumentRepository, Depends(get_repository)]
RepoDep = RepositoryDep

RetrieverDep = Annotated[Retriever, Depends(get_retriever)]
IngestRepoDep = Annotated[IngestRepository, Depends(get_ingest_repo)]
QueueDep = Annotated[Queue, Depends(get_queue)]
ManifestDep = Annotated[list[dict], Depends(get_manifest)]
GatewayDep = Annotated[LLMGateway, Depends(get_gateway)]
UsageDep = Annotated[UsageRepository, Depends(get_usage_repo)]

DbCheckDep = Annotated[bool, Depends(check_db)]
