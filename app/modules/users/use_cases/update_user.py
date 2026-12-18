from app.core.exceptions import ForbiddenError
from app.db.exceptions import UniqueViolationError
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserUpdate
from app.modules.users.use_cases._common import (
    ensure_email_free,
    ensure_username_free,
    get_or_404,
    raise_unique_violation,
)

_ADMIN_ONLY_FIELDS = {"is_active", "is_superuser"}


class UpdateUser:
    def __init__(self, repo: UserRepository) -> None:
        self.repo = repo

    async def execute(self, user_id: int, data: UserUpdate, actor: User) -> User:
        if actor.id != user_id and not actor.is_superuser:
            raise ForbiddenError()

        changes = data.model_dump(exclude_unset=True)
        if _ADMIN_ONLY_FIELDS & changes.keys() and not actor.is_superuser:
            raise ForbiddenError()
        # Campos obligatorios en BD: enviar null explícito no está permitido.
        changes = {k: v for k, v in changes.items() if v is not None}

        user = await get_or_404(self.repo, user_id)

        if "username" in changes and changes["username"] != user.username:
            await ensure_username_free(self.repo, changes["username"])
            # El username es el identificador de login: cerrar sesiones activas.
            changes["token_version"] = user.token_version + 1
        if "email" in changes and changes["email"] != user.email:
            await ensure_email_free(self.repo, changes["email"])
        if changes.get("is_active") is False or changes.get("is_superuser") is False:
            # Desactivar o quitar privilegios invalida los tokens vigentes.
            changes["token_version"] = user.token_version + 1

        try:
            return await self.repo.update(user, changes)
        except UniqueViolationError as exc:  # carrera entre peticiones
            raise_unique_violation(exc)
