"""Excepciones de la aplicación y handlers globales.

Los casos de uso lanzan subclases de `AppError`; nunca construyen respuestas HTTP.
Los handlers registrados en `register_exception_handlers()` convierten cualquier
error al sobre estándar (`app.core.responses.ApiResponse`).
"""

import logging
from typing import Any, ClassVar

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.codes import ResponseCode, default_message
from app.core.responses import ErrorDetail, error_response
from app.db.exceptions import DatabaseIntegrityError

logger = logging.getLogger("app.errors")


class AppError(Exception):
    status: ClassVar[int] = 500
    code: str = ResponseCode.INTERNAL_ERROR
    message: str | None = None
    headers: dict[str, str] | None = None

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        errors: list[ErrorDetail] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        if code is not None:
            self.code = code
        self.message = message or self.message or default_message(self.code)
        self.errors = errors
        if headers is not None:
            self.headers = headers
        super().__init__(self.message)


class BadRequestError(AppError):
    status = 400
    code = ResponseCode.BAD_REQUEST


class UnauthorizedError(AppError):
    status = 401
    code = ResponseCode.UNAUTHORIZED
    headers = {"WWW-Authenticate": "Bearer"}


class ForbiddenError(AppError):
    status = 403
    code = ResponseCode.FORBIDDEN


class NotFoundError(AppError):
    status = 404
    code = ResponseCode.NOT_FOUND


class ConflictError(AppError):
    status = 409
    code = ResponseCode.CONFLICT


class PayloadTooLargeError(AppError):
    status = 413
    code = ResponseCode.PAYLOAD_TOO_LARGE


class BusinessRuleError(AppError):
    """Validación de negocio que Pydantic no puede expresar (422)."""

    status = 422
    code = ResponseCode.VALIDATION_ERROR


class RateLimitedError(AppError):
    status = 429
    code = ResponseCode.RATE_LIMITED

    def __init__(self, retry_after: int, message: str | None = None) -> None:
        super().__init__(message, headers={"Retry-After": str(retry_after)})


class ServiceUnavailableError(AppError):
    status = 503
    code = ResponseCode.SERVICE_UNAVAILABLE


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------

_HTTP_STATUS_CODES: dict[int, str] = {
    400: ResponseCode.BAD_REQUEST,
    401: ResponseCode.UNAUTHORIZED,
    403: ResponseCode.FORBIDDEN,
    404: ResponseCode.NOT_FOUND,
    405: ResponseCode.METHOD_NOT_ALLOWED,
    413: ResponseCode.PAYLOAD_TOO_LARGE,
    415: ResponseCode.UNSUPPORTED_MEDIA_TYPE,
    422: ResponseCode.VALIDATION_ERROR,
    429: ResponseCode.RATE_LIMITED,
    503: ResponseCode.SERVICE_UNAVAILABLE,
}


def _field_from_loc(loc: tuple[Any, ...]) -> str | None:
    parts = [str(p) for p in loc if p not in ("body", "query", "path", "header", "cookie")]
    return ".".join(parts) or None


async def app_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    if exc.status >= 500:
        logger.error("Error de aplicación %s: %s", exc.code, exc.message, exc_info=exc)
    else:
        logger.info("Error de negocio %s (%s)", exc.code, exc.status)
    return error_response(exc.status, exc.code, exc.message, exc.errors, exc.headers)


async def validation_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    errors = [ErrorDetail(field=_field_from_loc(tuple(e.get("loc", ()))), message=e.get("msg", "")) for e in exc.errors()]
    logger.info("Error de validación en %s", request.url.path)
    return error_response(422, ResponseCode.VALIDATION_ERROR, errors=errors)


async def http_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    code = _HTTP_STATUS_CODES.get(exc.status_code, ResponseCode.INTERNAL_ERROR if exc.status_code >= 500 else ResponseCode.BAD_REQUEST)
    # El detalle de Starlette ("Not Found", etc.) se reemplaza por el mensaje en español del código.
    return error_response(exc.status_code, code, headers=getattr(exc, "headers", None))


async def integrity_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Red de seguridad: violación de constraint que ningún caso de uso tradujo."""
    logger.warning("Violación de integridad no traducida: %s", getattr(exc, "constraint", None))
    return error_response(409, ResponseCode.CONFLICT)


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Error no controlado en %s %s", request.method, request.url.path, exc_info=exc)
    return error_response(500, ResponseCode.INTERNAL_ERROR)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(DatabaseIntegrityError, integrity_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
