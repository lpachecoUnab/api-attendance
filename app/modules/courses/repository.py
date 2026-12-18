from collections.abc import Sequence

from sqlalchemy import select

from app.db.repository import BaseRepository
from app.modules.courses.models import CourseAssigned


class CourseAssignedRepository(BaseRepository[CourseAssigned]):
    model = CourseAssigned

    async def list_by_user(self, user_id: int) -> Sequence[CourseAssigned]:
        # Orden de horario: por día de la semana y hora de inicio. `day` es texto
        # de un dígito ("1".."7"), así que el orden alfabético coincide con el
        # numérico; los cursos sin día (NULL) quedan al final.
        stmt = (
            select(CourseAssigned)
            .where(CourseAssigned.user_id == user_id)
            .order_by(CourseAssigned.day.nulls_last(), CourseAssigned.time_ini, CourseAssigned.id)
        )
        return (await self.session.scalars(stmt)).all()
