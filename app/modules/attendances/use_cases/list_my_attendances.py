"""Listar las asistencias del usuario autenticado."""

from collections.abc import Sequence
from datetime import datetime, time, timedelta

from app.core.pagination import PageParams
from app.core.responses import ErrorDetail
from app.modules.attendances.exceptions import InvalidDateRangeError
from app.modules.attendances.models import Attendance, Unit
from app.modules.attendances.repository import AttendanceRepository
from app.modules.attendances.schemas import MyAttendancesFilter
from app.modules.users.models import User


class ListMyAttendances:
    """Devuelve las marcas del docente autenticado, paginadas y de la más
    reciente a la más antigua, cada una con su sede."""

    def __init__(self, attendances: AttendanceRepository) -> None:
        self.attendances = attendances

    async def execute(
        self, actor: User, page: PageParams, filters: MyAttendancesFilter
    ) -> tuple[Sequence[tuple[Attendance, Unit]], int]:
        # 1. Un rango invertido no devolvería nada; se avisa en vez de responder
        #    una lista vacía que parecería "no hay marcas".
        if filters.date_from and filters.date_to and filters.date_from > filters.date_to:
            raise InvalidDateRangeError(
                errors=[ErrorDetail(field="date_from", message="Debe ser anterior o igual a date_to")]
            )

        # 2. Días → rango de fechas y horas. `clock_in` es hora local naive de
        #    Bogotá, igual que estas fechas, así que se comparan sin convertir
        #    zonas. El fin es el inicio del día siguiente (exclusivo), para
        #    incluir completo el día `date_to`.
        start = datetime.combine(filters.date_from, time.min) if filters.date_from else None
        end = datetime.combine(filters.date_to + timedelta(days=1), time.min) if filters.date_to else None

        # 3. El usuario sale siempre del token (actor), nunca de un parámetro:
        #    así nadie puede listar las marcas de otra persona.
        criteria = {"start": start, "end": end, "in_range": filters.in_range}
        items = await self.attendances.list_by_user(actor.id, limit=page.limit, offset=page.offset, **criteria)
        total = await self.attendances.count_by_user(actor.id, **criteria)
        return items, total
