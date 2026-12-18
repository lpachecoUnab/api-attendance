import uuid
from typing import NoReturn

from app.core.clock import as_aware, utcnow
from app.core.security import hash_token
from app.modules.auth.exceptions import TokenInvalidError
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.auth.use_cases._common import IssuedTokens, RequestInfo, audit, issue_tokens, persist_security_state
from app.modules.users.repository import UserRepository


class RotateRefreshToken:
    """Rota el refresh token: el usado queda marcado y se emite uno nuevo de la
    misma familia. Si llega uno ya usado o revocado, se asume robo y se revoca
    la familia completa."""

    def __init__(self, users: UserRepository, refresh_tokens: RefreshTokenRepository) -> None:
        self.users = users
        self.refresh_tokens = refresh_tokens

    async def execute(self, refresh_token: str | None, info: RequestInfo) -> IssuedTokens:
        if not refresh_token:
            raise TokenInvalidError()
        now = utcnow()
        stored = await self.refresh_tokens.get_by_hash(hash_token(refresh_token))
        if stored is None:
            raise TokenInvalidError()

        if stored.used_at is not None or stored.revoked_at is not None:
            await self._handle_reuse(stored.family_id, stored.user_id, info)

        if as_aware(stored.expires_at) <= now:
            raise TokenInvalidError()

        # Marcado atómico: si dos peticiones usan el mismo token a la vez, solo una gana.
        if not await self.refresh_tokens.mark_used(stored.id, now):
            await self._handle_reuse(stored.family_id, stored.user_id, info)

        user = await self.users.get(stored.user_id)
        if user is None or not user.is_active:
            raise TokenInvalidError()

        return await issue_tokens(user, self.refresh_tokens, info, family_id=stored.family_id)

    async def _handle_reuse(self, family_id: uuid.UUID, user_id: int, info: RequestInfo) -> NoReturn:
        await self.refresh_tokens.revoke_family(family_id, utcnow())
        await persist_security_state(self.refresh_tokens)  # la revocación debe sobrevivir al 401
        audit.warning("auth.refresh_reuse_detected", extra={"user_id": str(user_id), "ip": info.ip})
        raise TokenInvalidError()
