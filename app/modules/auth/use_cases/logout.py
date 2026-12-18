from app.core.clock import utcnow
from app.core.security import hash_token
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.auth.use_cases._common import audit


class Logout:
    """Cierra la sesión actual revocando la familia del refresh token. Es
    idempotente: un token inexistente o ya revocado no produce error."""

    def __init__(self, refresh_tokens: RefreshTokenRepository) -> None:
        self.refresh_tokens = refresh_tokens

    async def execute(self, refresh_token: str | None) -> None:
        if not refresh_token:
            return
        stored = await self.refresh_tokens.get_by_hash(hash_token(refresh_token))
        if stored is not None:
            await self.refresh_tokens.revoke_family(stored.family_id, utcnow())
            audit.info("auth.logout", extra={"user_id": str(stored.user_id)})
