"""Health checks: /health (el proceso responde) y /ready (puede atender: BD accesible)."""

import logging

from fastapi import APIRouter
from sqlalchemy import text

from app.core.codes import ResponseCode
from app.core.exceptions import ServiceUnavailableError
from app.core.responses import ApiResponse, ok
from app.db.session import SessionDep

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health", response_model=ApiResponse[dict[str, str]])
async def health():
    return ok({"status": "ok"}, code=ResponseCode.SUCCESS)


@router.get("/ready", response_model=ApiResponse[dict[str, str]])
async def ready(session: SessionDep):
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Base de datos no disponible", exc_info=exc)
        raise ServiceUnavailableError("Base de datos no disponible") from exc
    return ok({"status": "ok", "database": "ok"}, code=ResponseCode.SUCCESS)
