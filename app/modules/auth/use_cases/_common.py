"""Lógica compartida por los casos de uso de autenticación."""

import logging
import uuid
from dataclasses import dataclass
from datetime import timedelta

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.security import create_access_token, generate_opaque_token, hash_token
from app.db.repository import BaseRepository
from app.modules.auth.models import RefreshToken
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.users.models import User
from app.modules.users.repository import UserRepository

# Eventos de seguridad (auditoría). Nunca incluir contraseñas ni tokens.
audit = logging.getLogger("app.audit")


@dataclass(frozen=True, slots=True)
class RequestInfo:
    ip: str | None
    user_agent: str | None


@dataclass(frozen=True, slots=True)
class IssuedTokens:
    user: User
    access_token: str
    expires_in: int
    refresh_token: str | None


async def issue_tokens(
    user: User,
    refresh_repo: RefreshTokenRepository,
    info: RequestInfo,
    *,
    family_id: uuid.UUID | None = None,
    with_refresh: bool = True,
) -> IssuedTokens:
    """Emite un access token y, opcionalmente, un refresh token nuevo de la familia dada
    (o de una familia nueva si es un login)."""
    access_token, expires_in = create_access_token(str(user.id), user.token_version)
    refresh_token: str | None = None
    if with_refresh:
        refresh_token = generate_opaque_token()
        await refresh_repo.add(
            RefreshToken(
                user_id=user.id,
                token_hash=hash_token(refresh_token),
                family_id=family_id or uuid.uuid7(),
                expires_at=utcnow() + timedelta(days=get_settings().refresh_token_expire_days),
                ip=info.ip,
                user_agent=(info.user_agent or "")[:255] or None,
            )
        )
    return IssuedTokens(user=user, access_token=access_token, expires_in=expires_in, refresh_token=refresh_token)


async def revoke_all_sessions(user: User, users: UserRepository, refresh_repo: RefreshTokenRepository) -> User:
    """Invalida todos los access tokens (sube token_version) y revoca todos los refresh."""
    await refresh_repo.revoke_all_for_user(user.id, utcnow())
    return await users.update(user, {"token_version": user.token_version + 1})


async def persist_security_state(repo: BaseRepository) -> None:
    """Confirma la transacción ANTES de lanzar un error de seguridad.

    Regla general: lanzar una excepción hace rollback. Pero los contadores de
    intentos fallidos y las revocaciones por robo de token deben persistir
    aunque la respuesta sea 401. Es el único caso en que un caso de uso hace
    commit explícito.
    """
    await repo.session.commit()
