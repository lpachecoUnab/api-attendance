from app.core.security import hash_password
from app.db.exceptions import UniqueViolationError
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserCreate
from app.modules.users.use_cases._common import (
    ensure_email_free,
    ensure_username_free,
    raise_unique_violation,
    validate_password,
)


class CreateUser:
    def __init__(self, repo: UserRepository) -> None:
        self.repo = repo

    async def execute(self, data: UserCreate) -> User:
        # username y email ya llegan normalizados (minúsculas, sin espacios) por el schema.
        validate_password(data.password, username=data.username, email=data.email)
        await ensure_username_free(self.repo, data.username)
        await ensure_email_free(self.repo, data.email)

        user = User(
            username=data.username,
            email=data.email,
            first_name=data.first_name,
            last_name=data.last_name,
            hashed_password=hash_password(data.password),
        )
        try:
            return await self.repo.add(user)
        except UniqueViolationError as exc:  # carrera entre dos registros simultáneos
            raise_unique_violation(exc)
