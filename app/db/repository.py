"""Repositorio genérico. Cada módulo hereda de `BaseRepository` y añade solo sus
consultas propias.

Reglas: el repository hace `flush`, nunca `commit` (la transacción la controla
`get_session`); devuelve `None` si no encuentra algo; no conoce HTTP ni reglas
de negocio.
"""

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base
from app.db.exceptions import translate_integrity_error


class BaseRepository[ModelT: Base]:
    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, id: int | uuid.UUID) -> ModelT | None:
        return await self.session.get(self.model, id)

    async def list(self, *, limit: int = 20, offset: int = 0, stmt: Select[tuple[ModelT]] | None = None) -> Sequence[ModelT]:
        query = stmt if stmt is not None else select(self.model)
        query = query.order_by(self.model.id).limit(limit).offset(offset)  # type: ignore[attr-defined]
        return (await self.session.scalars(query)).all()

    async def count(self, stmt: Select[tuple[ModelT]] | None = None) -> int:
        query = stmt if stmt is not None else select(self.model)
        total = await self.session.scalar(select(func.count()).select_from(query.subquery()))
        return total or 0

    async def add(self, obj: ModelT) -> ModelT:
        self.session.add(obj)
        await self.flush()
        await self.session.refresh(obj)
        return obj

    async def update(self, obj: ModelT, values: dict[str, Any]) -> ModelT:
        for key, value in values.items():
            setattr(obj, key, value)
        await self.flush()
        await self.session.refresh(obj)
        return obj

    async def delete(self, obj: ModelT) -> None:
        await self.session.delete(obj)
        await self.flush()

    async def flush(self) -> None:
        """Envía los cambios a la BD dentro de la transacción actual.

        Traduce `IntegrityError` a `UniqueViolationError`/`ForeignKeyViolationError`.
        Usa un savepoint para que la sesión siga utilizable si el caso de uso
        decide manejar el error.
        """
        try:
            async with self.session.begin_nested():
                await self.session.flush()
        except IntegrityError as exc:
            raise translate_integrity_error(exc) from exc
