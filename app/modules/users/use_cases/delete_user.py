from app.modules.users.exceptions import CannotDeleteSelfError
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.use_cases._common import get_or_404


class DeleteUser:
    def __init__(self, repo: UserRepository) -> None:
        self.repo = repo

    async def execute(self, user_id: int, actor: User) -> str | None:
        """Elimina el usuario. Devuelve la clave de su avatar (si tenía) para que
        se borre del storage DESPUÉS de confirmar la transacción."""
        if actor.id == user_id:
            raise CannotDeleteSelfError()
        user = await get_or_404(self.repo, user_id)
        avatar_key = user.avatar_key
        await self.repo.delete(user)
        return avatar_key
