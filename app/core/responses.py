"""Sobre estándar de todas las respuestas JSON del API.

    {"code": "...", "message": "...", "status": 200, "data": ..., "meta"?: {...}, "errors"?: [...]}

`meta` y `errors` solo aparecen cuando tienen valor; `data` siempre está presente.
"""

from collections.abc import Sequence
from typing import Any

from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.core.codes import ResponseCode, default_message
from app.core.pagination import PageMeta, PageParams


class ErrorDetail(BaseModel):
    field: str | None = None
    message: str


class ApiResponse[T](BaseModel):
    code: str
    message: str
    status: int
    data: T | None = None
    meta: PageMeta | None = Field(default=None, exclude_if=lambda v: v is None)
    errors: list[ErrorDetail] | None = Field(default=None, exclude_if=lambda v: v is None)


def _build(data: Any, code: str, message: str | None, status: int, meta: PageMeta | None = None) -> ApiResponse[Any]:
    return ApiResponse[Any](code=code, message=message or default_message(code), status=status, data=data, meta=meta)


def ok(
    data: Any = None, code: str = ResponseCode.SUCCESS_GET, message: str | None = None, status: int = 200
) -> ApiResponse[Any]:
    """Respuesta exitosa (200 por defecto). El router debe declarar
    `response_model=ApiResponse[<Schema>]` y, si `status` no es 200, el mismo
    `status_code` en el decorador."""
    return _build(data, code, message, status)


def created(data: Any, code: str = ResponseCode.SUCCESS_CREATE, message: str | None = None) -> ApiResponse[Any]:
    """201 Created. La ruta debe declarar `status_code=201`."""
    return _build(data, code, message, 201)


def paginated(
    items: Sequence[Any], total: int, page: PageParams, code: str = ResponseCode.SUCCESS_LIST, message: str | None = None
) -> ApiResponse[Any]:
    meta = PageMeta(total=total, limit=page.limit, offset=page.offset)
    return _build(list(items), code, message, 200, meta)


def error_response(
    status: int,
    code: str,
    message: str | None = None,
    errors: list[ErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Respuesta de error con el sobre estándar (usada por los handlers globales)."""
    body = ApiResponse[None](code=code, message=message or default_message(code), status=status, errors=errors)
    return JSONResponse(status_code=status, content=body.model_dump(mode="json"), headers=headers)
