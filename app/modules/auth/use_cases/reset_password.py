from app.core.clock import as_aware, utcnow
from app.core.security import hash_password, hash_token
from app.modules.auth.exceptions import ResetTokenInvalidError
from app.modules.auth.repository import PasswordResetTokenRepository, RefreshTokenRepository
from app.modules.auth.use_cases._common import RequestInfo, audit, revoke_all_sessions
from app.modules.users.repository import UserRepository
from app.modules.users.use_cases._common import validate_password


class ResetPassword:
    def __init__(
        self,
        users: UserRepository,
        reset_tokens: PasswordResetTokenRepository,
        refresh_tokens: RefreshTokenRepository,
    ) -> None:
        self.users = users
        self.reset_tokens = reset_tokens
        self.refresh_tokens = refresh_tokens

    async def execute(self, token: str, new_password: str, info: RequestInfo) -> None:
        now = utcnow()
        stored = await self.reset_tokens.get_by_hash(hash_token(token))
        if stored is None or stored.used_at is not None or as_aware(stored.expires_at) <= now:
            raise ResetTokenInvalidError()

        user = await self.users.get(stored.user_id)
        if user is None or not user.is_active:
            raise ResetTokenInvalidError()

        # Validar ANTES de consumir el token: si la contraseña es débil, el
        # usuario puede corregirla sin pedir otro enlace.
        validate_password(new_password, username=user.username, email=user.email)

        if not await self.reset_tokens.mark_used(stored.id, now):  # un solo uso, también bajo concurrencia
            raise ResetTokenInvalidError()

        user = await self.users.update(
            user,
            {
                "hashed_password": hash_password(new_password),
                "password_changed_at": now,
                "failed_login_count": 0,
                "locked_until": None,
            },
        )
        await revoke_all_sessions(user, self.users, self.refresh_tokens)
        audit.info("auth.password_reset_completed", extra={"user_id": str(user.id), "ip": info.ip})
