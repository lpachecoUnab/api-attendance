"""Todas las rutas del módulo de usuarios.

Las rutas son delgadas: reciben la petición, llaman a `execute()` del caso de
uso y envuelven el resultado en el sobre estándar. No contienen lógica de negocio.
"""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, File, Path, UploadFile

from app.core.config import get_settings
from app.core.pagination import PageDep
from app.core.responses import ApiResponse, created, ok, paginated
from app.core.codes import ResponseCode
from app.core.storage import StorageBackend
from app.modules.auth.deps import CurrentUserDep, SuperuserDep
from app.modules.users.codes import UserCode
from app.modules.users.deps import (
    CreateUserDep,
    DeleteUserDep,
    GetUserDep,
    ListUsersDep,
    SetAvatarDep,
    StorageDep,
    UpdateUserDep,
)
from app.modules.users.models import User
from app.modules.users.schemas import UserCreate, UserRead, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])

# Id SERIAL (INTEGER): fuera de 1..2^31-1 responde 422 en vez de fallar en la BD.
UserIdPath = Annotated[int, Path(gt=0, le=2_147_483_647)]


async def _to_read(user: User, storage: StorageBackend) -> UserRead:
    data = UserRead.model_validate(user)
    if user.avatar_key:
        data.avatar_url = await storage.get_url(user.avatar_key)
    return data


@router.get("", response_model=ApiResponse[list[UserRead]])
async def list_users(use_case: ListUsersDep, page: PageDep, storage: StorageDep, _: SuperuserDep):
    users, total = await use_case.execute(page)
    return paginated([await _to_read(u, storage) for u in users], total, page)


@router.post("", status_code=201, response_model=ApiResponse[UserRead])
async def create_user(data: UserCreate, use_case: CreateUserDep, storage: StorageDep):
    user = await use_case.execute(data)
    return created(await _to_read(user, storage))


@router.get("/me", response_model=ApiResponse[UserRead])
async def read_me(current_user: CurrentUserDep, storage: StorageDep):
    return ok(await _to_read(current_user, storage))


@router.get("/{user_id}", response_model=ApiResponse[UserRead])
async def get_user(user_id: UserIdPath, use_case: GetUserDep, current_user: CurrentUserDep, storage: StorageDep):
    user = await use_case.execute(user_id, current_user)
    return ok(await _to_read(user, storage))


@router.patch("/{user_id}", response_model=ApiResponse[UserRead])
async def update_user(
    user_id: UserIdPath, data: UserUpdate, use_case: UpdateUserDep, current_user: CurrentUserDep, storage: StorageDep
):
    user = await use_case.execute(user_id, data, current_user)
    return ok(await _to_read(user, storage), code=ResponseCode.SUCCESS_UPDATE)


@router.delete("/{user_id}", response_model=ApiResponse[None])
async def delete_user(
    user_id: UserIdPath, use_case: DeleteUserDep, admin: SuperuserDep, storage: StorageDep, background: BackgroundTasks
):
    avatar_key = await use_case.execute(user_id, admin)
    if avatar_key:
        # Las tareas en segundo plano corren después de enviar la respuesta, es
        # decir, después del commit: no se borra el archivo si la BD falla.
        background.add_task(storage.delete, avatar_key)
    return ok(None, code=ResponseCode.SUCCESS_DELETE)


@router.put("/{user_id}/avatar", response_model=ApiResponse[UserRead])
async def set_avatar(
    user_id: UserIdPath,
    file: Annotated[UploadFile, File(description="Imagen PNG, JPEG o WEBP")],
    use_case: SetAvatarDep,
    current_user: CurrentUserDep,
    storage: StorageDep,
    background: BackgroundTasks,
):
    # Se lee como máximo el límite + 1 byte: el caso de uso decide si excede.
    content = await file.read(get_settings().storage_max_size_bytes + 1)
    user, previous_key = await use_case.execute(user_id, content, current_user)
    if previous_key:
        background.add_task(storage.delete, previous_key)
    return ok(await _to_read(user, storage), code=UserCode.USER_AVATAR_UPDATED)
