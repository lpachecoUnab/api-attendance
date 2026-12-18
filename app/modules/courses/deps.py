"""Cableado de dependencias: sesión → repository → caso de uso."""

from typing import Annotated

from fastapi import Depends

from app.db.session import SessionDep
from app.modules.courses.repository import CourseAssignedRepository
from app.modules.courses.use_cases.list_my_teaching_classes import ListMyTeachingClasses


def get_list_my_teaching_classes(session: SessionDep) -> ListMyTeachingClasses:
    return ListMyTeachingClasses(CourseAssignedRepository(session))


ListMyTeachingClassesDep = Annotated[ListMyTeachingClasses, Depends(get_list_my_teaching_classes)]
