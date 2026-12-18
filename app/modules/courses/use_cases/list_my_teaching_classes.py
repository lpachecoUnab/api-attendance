from collections.abc import Sequence

from app.modules.courses.models import CourseAssigned
from app.modules.courses.repository import CourseAssignedRepository
from app.modules.users.models import User


class ListMyTeachingClasses:
    """Devuelve todos los cursos asignados al usuario autenticado."""

    def __init__(self, repo: CourseAssignedRepository) -> None:
        self.repo = repo

    async def execute(self, actor: User) -> Sequence[CourseAssigned]:
        return await self.repo.list_by_user(actor.id)
