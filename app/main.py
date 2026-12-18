"""Punto de entrada: `uv run fastapi dev` (desarrollo) o `uv run fastapi run` (producción)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import health
from app.api.router import build_api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.core.middleware import REQUEST_ID_HEADER, RequestContextMiddleware
from app.core.security_headers import SecurityHeadersMiddleware
from app.db.session import engine


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_level, settings.use_json_logs)

    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/docs" if settings.show_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.show_docs else None,
    )

    register_exception_handlers(app)

    # Orden: el último añadido es el más externo. RequestContext envuelve todo
    # para que incluso los errores de CORS lleven X-Request-ID.
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Client", REQUEST_ID_HEADER],
            expose_headers=[REQUEST_ID_HEADER, "Retry-After"],
        )
    app.add_middleware(
        SecurityHeadersMiddleware,
        hsts=settings.is_production,
        no_store_prefixes=(f"{settings.api_prefix}/auth",),
    )
    app.add_middleware(RequestContextMiddleware)

    app.include_router(health.router)
    app.include_router(build_api_router())

    if settings.storage_backend == "local":
        settings.storage_local_path.mkdir(parents=True, exist_ok=True)
        app.mount("/files", StaticFiles(directory=settings.storage_local_path), name="files")

    return app


app = create_app()
