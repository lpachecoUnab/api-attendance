"""Lógica compartida entre los casos de uso de usuarios (y reutilizada por auth).

Los casos de uso no se importan entre sí: lo que comparten vive aquí.
"""

from typing import NoReturn

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.responses import ErrorDetail
from app.db.exceptions import DatabaseIntegrityError
from app.modules.users.exceptions import EmailTakenError, UsernameTakenError, UserNotFoundError, WeakPasswordError
from app.modules.users.models import UQ_EMAIL, UQ_USERNAME, User
from app.modules.users.repository import UserRepository


async def get_or_404(repo: UserRepository, user_id: int) -> User:
    user = await repo.get(user_id)
    if user is None:
        raise UserNotFoundError()
    return user


async def ensure_username_free(repo: UserRepository, username: str) -> None:
    if await repo.get_by_username(username) is not None:
        raise UsernameTakenError(errors=[ErrorDetail(field="username", message="Ya está en uso")])


async def ensure_email_free(repo: UserRepository, email: str) -> None:
    if await repo.get_by_email(email) is not None:
        raise EmailTakenError(errors=[ErrorDetail(field="email", message="Ya está registrado")])


def raise_unique_violation(exc: DatabaseIntegrityError) -> NoReturn:
    """Convierte una violación de unicidad (p. ej. por una carrera entre dos
    peticiones) en el error de negocio correspondiente. Si el constraint no es
    conocido, relanza el error original (el handler global responde 409)."""
    constraint = (exc.constraint or "").lower()
    error: AppError | None = None
    if UQ_USERNAME in constraint or constraint.endswith("users.username"):
        error = UsernameTakenError(errors=[ErrorDetail(field="username", message="Ya está en uso")])
    elif UQ_EMAIL in constraint or constraint.endswith("users.email"):
        error = EmailTakenError(errors=[ErrorDetail(field="email", message="Ya está registrado")])
    if error is None:
        raise exc
    raise error from exc


def validate_password(password: str, *, username: str, email: str) -> None:
    """Política NIST 800-63B: longitud mínima/máxima, sin reglas de composición,
    y sin reutilizar datos de la cuenta."""
    settings = get_settings()
    problems: list[str] = []
    if len(password) < settings.password_min_length:
        problems.append(f"Debe tener al menos {settings.password_min_length} caracteres")
    if len(password) > settings.password_max_length:
        problems.append(f"Debe tener como máximo {settings.password_max_length} caracteres")
    lowered = password.lower()
    if username and username.lower() in lowered:
        problems.append("No puede contener el nombre de usuario")
    if email and lowered == email.lower():
        problems.append("No puede ser igual al email")
    if password.strip() != password or not password.strip():
        problems.append("No puede empezar ni terminar con espacios")
    if problems:
        raise WeakPasswordError(errors=[ErrorDetail(field="password", message=p) for p in problems])
