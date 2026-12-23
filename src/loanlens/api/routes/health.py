import logging
import os

from fastapi import APIRouter, Request, Response

from loanlens.api.deps import DbCheckDep, SettingsDep
from loanlens.db.session import get_pool_status

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)


@router.api_route("/health", methods=["GET", "HEAD"])
def health(settings: SettingsDep) -> dict[str, str]:
    """Liveness: is the process alive?"""
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
        "commit": os.getenv("RENDER_GIT_COMMIT", "unknown"),
    }


@router.get("/ready")
async def ready(
    database_ok: DbCheckDep,
    response: Response,
) -> dict:
    """Readiness: can this instance connect to the database?"""
    checks = {"database": database_ok}

    if not database_ok:
        response.status_code = 503

    return {
        "status": "ready" if database_ok else "not_ready",
        "checks": checks,
    }


@router.get("/pool")
def pool_status(request: Request) -> dict:
    """Return current database connection pool statistics."""
    engine = request.app.state.engine

    return {
        "status": "ok",
        "pool": get_pool_status(engine),
    }
