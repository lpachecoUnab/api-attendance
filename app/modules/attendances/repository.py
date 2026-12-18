from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import ColumnElement, func, select

from app.db.repository import BaseRepository
from app.modules.attendances.models import Attendance, Unit


class AttendanceRepository(BaseRepository[Attendance]):
    """Además de `add` (heredado), consulta las marcas de un usuario. No hay
    búsqueda de duplicados: se permiten varias marcas al día."""

    model = Attendance

    @staticmethod
    def _user_conditions(
        user_id: int, start: datetime | None, end: datetime | None, in_range: bool | None
    ) -> list[ColumnElement[bool]]:
        """Condiciones WHERE comunes a `list_by_user` y `count_by_user`.

        El filtro por `user_id` va siempre: es lo que impide ver marcas ajenas.
        Los demás son opcionales. `end` es exclusivo (`clock_in < end`) para
        incluir completo el último día del rango.
        """
        conditions: list[ColumnElement[bool]] = [Attendance.user_id == user_id]
        if start is not None:
            conditions.append(Attendance.clock_in >= start)
        if end is not None:
            conditions.append(Attendance.clock_in < end)
        if in_range is not None:
            conditions.append(Attendance.in_range == in_range)
        return conditions

    async def list_by_user(
        self,
        user_id: int,
        *,
        limit: int,
        offset: int,
        start: datetime | None = None,
        end: datetime | None = None,
        in_range: bool | None = None,
    ) -> Sequence[tuple[Attendance, Unit]]:
        """Marcas del usuario junto con su sede, de la más reciente a la más antigua.

        Se une `units` en la misma consulta para no hacer una consulta extra por
        cada marca al mostrar el código y el nombre de la sede. `id DESC` desempata
        marcas con el mismo `clock_in`, para que la paginación sea estable.
        """
        stmt = (
            select(Attendance, Unit)
            .join(Unit, Unit.id == Attendance.unit_id)
            .where(*self._user_conditions(user_id, start, end, in_range))
            .order_by(Attendance.clock_in.desc(), Attendance.id.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return [(attendance, unit) for attendance, unit in result.all()]

    async def count_by_user(
        self,
        user_id: int,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        in_range: bool | None = None,
    ) -> int:
        """Total de marcas con los mismos filtros que `list_by_user` (para `meta.total`)."""
        stmt = select(func.count()).select_from(Attendance).where(*self._user_conditions(user_id, start, end, in_range))
        return await self.session.scalar(stmt) or 0


class UnitRepository(BaseRepository[Unit]):
    model = Unit

    async def get_by_code(self, code: str) -> Unit | None:
        # `code` es UNIQUE (uq_units_code): a lo sumo hay una sede por código.
        return await self.session.scalar(select(Unit).where(Unit.code == code))
