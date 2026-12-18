from app.core.clock import utcnow
from app.core.responses import ErrorDetail
from app.core.security import hash_password, verify_password
from app.modules.auth.exceptions import InvalidCurrentPasswordError
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.auth.use_cases._common import IssuedTokens, RequestInfo, audit, issue_tokens, revoke_all_sessions
from app.modules.users.exceptions import WeakPasswordError
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.use_cases._common import validate_password


class ChangePassword:
    """Cambia la contraseña, cierra todas las sesiones y emite tokens nuevos
    para la sesión actual."""

    def __init__(self, users: UserRepository, refresh_tokens: RefreshTokenRepository) -> None:
        self.users = users
        self.refresh_tokens = refresh_tokens

    async def execute(self, user: User, current_password: str, new_password: str, info: RequestInfo) -> IssuedTokens:
        valid, _ = verify_password(current_password, user.hashed_password)
        if not valid:
            raise InvalidCurrentPasswordError(errors=[ErrorDetail(field="current_password", message="No es correcta")])
        if new_password == current_password:
            raise WeakPasswordError(errors=[ErrorDetail(field="new_password", message="Debe ser distinta de la actual")])
        validate_password(new_password, username=user.username, email=user.email)

        user = await self.users.update(user, {"hashed_password": hash_password(new_password), "password_changed_at": utcnow()})
        user = await revoke_all_sessions(user, self.users, self.refresh_tokens)
        audit.info("auth.password_changed", extra={"user_id": str(user.id), "ip": info.ip})
        return await issue_tokens(user, self.refresh_tokens, info)
