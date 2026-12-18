"""Cableado de dependencias: sesión → repository (+ storage) → caso de uso.

En tests se puede reemplazar cada caso de uso por separado con
`app.dependency_overrides[get_create_user] = ...`.
"""

from typing import Annotated

from fastapi import Depends

from app.core.storage import StorageBackend, get_storage
from app.db.session import SessionDep
from app.modules.users.repository import UserRepository
from app.modules.users.use_cases.create_user import CreateUser
from app.modules.users.use_cases.delete_user import DeleteUser
from app.modules.users.use_cases.get_user import GetUser
from app.modules.users.use_cases.list_users import ListUsers
from app.modules.users.use_cases.set_avatar import SetAvatar
from app.modules.users.use_cases.update_user import UpdateUser

StorageDep = Annotated[StorageBackend, Depends(get_storage)]


def get_list_users(session: SessionDep) -> ListUsers:
    return ListUsers(UserRepository(session))


def get_get_user(session: SessionDep) -> GetUser:
    return GetUser(UserRepository(session))


def get_create_user(session: SessionDep) -> CreateUser:
    return CreateUser(UserRepository(session))


def get_update_user(session: SessionDep) -> UpdateUser:
    return UpdateUser(UserRepository(session))


def get_delete_user(session: SessionDep) -> DeleteUser:
    return DeleteUser(UserRepository(session))


def get_set_avatar(session: SessionDep, storage: StorageDep) -> SetAvatar:
    return SetAvatar(UserRepository(session), storage)


ListUsersDep = Annotated[ListUsers, Depends(get_list_users)]
GetUserDep = Annotated[GetUser, Depends(get_get_user)]
CreateUserDep = Annotated[CreateUser, Depends(get_create_user)]
UpdateUserDep = Annotated[UpdateUser, Depends(get_update_user)]
DeleteUserDep = Annotated[DeleteUser, Depends(get_delete_user)]
SetAvatarDep = Annotated[SetAvatar, Depends(get_set_avatar)]
