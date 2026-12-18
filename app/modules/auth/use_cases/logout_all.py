from app.modules.auth.repository import RefreshTokenRepository
from app.modules.auth.use_cases._common import audit, revoke_all_sessions
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


class LogoutAll:
    """Cierra todas las sesiones del usuario en todos los dispositivos."""

    def __init__(self, users: UserRepository, refresh_tokens: RefreshTokenRepository) -> None:
        self.users = users
        self.refresh_tokens = refresh_tokens

    async def execute(self, user: User) -> None:
        await revoke_all_sessions(user, self.users, self.refresh_tokens)
        audit.info("auth.logout_all", extra={"user_id": str(user.id)})
