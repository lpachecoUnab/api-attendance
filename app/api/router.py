"""Router raíz del API versionado. Registrar aquí el router de cada módulo nuevo."""

from fastapi import APIRouter

from app.core.config import get_settings
from app.modules.attendances import router as attendances
from app.modules.auth import router as auth
from app.modules.courses import router as courses
from app.modules.users import router as users


def build_api_router() -> APIRouter:
    settings = get_settings()
    api_router = APIRouter(prefix=settings.api_prefix)
    api_router.include_router(auth.router)
    api_router.include_router(users.router)
    api_router.include_router(courses.router)
    api_router.include_router(attendances.router)
    if settings.show_docs:
        api_router.include_router(auth.docs_router)
    return api_router
