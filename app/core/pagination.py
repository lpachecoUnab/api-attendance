"""Parámetros de paginación (limit/offset) reutilizables."""

from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel

MAX_LIMIT = 100


class PageParams(BaseModel):
    limit: int
    offset: int


class PageMeta(BaseModel):
    total: int
    limit: int
    offset: int


def get_page_params(
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT, description="Registros por página")] = 20,
    offset: Annotated[int, Query(ge=0, description="Registros a omitir")] = 0,
) -> PageParams:
    return PageParams(limit=limit, offset=offset)


PageDep = Annotated[PageParams, Depends(get_page_params)]
