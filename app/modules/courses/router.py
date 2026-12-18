"""Rutas del módulo de cursos asignados."""

from fastapi import APIRouter

from app.core.codes import ResponseCode
from app.core.responses import ApiResponse, ok
from app.modules.auth.deps import CurrentUserDep
from app.modules.courses.deps import ListMyTeachingClassesDep
from app.modules.courses.schemas import CourseAssignedRead

router = APIRouter(tags=["courses"])


@router.get("/my-teaching-classes", response_model=ApiResponse[list[CourseAssignedRead]])
async def list_my_teaching_classes(use_case: ListMyTeachingClassesDep, current_user: CurrentUserDep):
    courses = await use_case.execute(current_user)
    return ok([CourseAssignedRead.model_validate(c) for c in courses], code=ResponseCode.SUCCESS_LIST)
