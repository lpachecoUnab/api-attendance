from datetime import timedelta

from app.core.clock import as_aware, utcnow
from app.core.config import get_settings
from app.core.security import verify_dummy_password, verify_password
from app.modules.auth.exceptions import InvalidCredentialsError
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.auth.use_cases._common import IssuedTokens, RequestInfo, audit, issue_tokens, persist_security_state
from app.modules.users.repository import UserRepository


class Login:
    def __init__(self, users: UserRepository, refresh_tokens: RefreshTokenRepository) -> None:
        self.users = users
        self.refresh_tokens = refresh_tokens

    async def execute(self, username: str, password: str, info: RequestInfo, *, with_refresh: bool = True) -> IssuedTokens:
        settings = get_settings()
        now = utcnow()
        user = await self.users.get_by_username(username.strip().lower())

        # Mismo mensaje y tiempo de respuesta similar en todos los fallos:
        # no se revela si la cuenta existe, está inactiva o bloqueada.
        if user is None:
            verify_dummy_password(password)
            audit.info("auth.login_failed", extra={"reason": "unknown_user", "ip": info.ip})
            raise InvalidCredentialsError()

        if user.locked_until and as_aware(user.locked_until) > now:
            verify_dummy_password(password)
            audit.warning("auth.login_blocked", extra={"user_id": str(user.id), "ip": info.ip})
            raise InvalidCredentialsError()

        valid, new_hash = verify_password(password, user.hashed_password)
        if not valid:
            failed = user.failed_login_count + 1
            changes: dict = {"failed_login_count": failed}
            if failed >= settings.auth_max_failed_logins:
                seconds = min(
                    settings.auth_lockout_base_seconds * 2 ** (failed - settings.auth_max_failed_logins),
                    settings.auth_lockout_max_seconds,
                )
                changes["locked_until"] = now + timedelta(seconds=seconds)
                audit.warning("auth.account_locked", extra={"user_id": str(user.id), "ip": info.ip, "seconds": seconds})
            await self.users.update(user, changes)
            await persist_security_state(self.users)  # el contador debe sobrevivir al rollback
            audit.info("auth.login_failed", extra={"reason": "bad_password", "user_id": str(user.id), "ip": info.ip})
            raise InvalidCredentialsError()

        if not user.is_active:
            audit.info("auth.login_failed", extra={"reason": "inactive", "user_id": str(user.id), "ip": info.ip})
            raise InvalidCredentialsError()

        changes = {"failed_login_count": 0, "locked_until": None, "last_login_at": now}
        if new_hash:  # parámetros de hashing actualizados: se rehashea
            changes["hashed_password"] = new_hash
        user = await self.users.update(user, changes)

        tokens = await issue_tokens(user, self.refresh_tokens, info, with_refresh=with_refresh)
        audit.info("auth.login_success", extra={"user_id": str(user.id), "ip": info.ip})
        return tokens
