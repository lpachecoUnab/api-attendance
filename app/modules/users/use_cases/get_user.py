from app.core.exceptions import ForbiddenError
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.use_cases._common import get_or_404


class GetUser:
    def __init__(self, repo: UserRepository) -> None:
        self.repo = repo

    async def execute(self, user_id: int, actor: User) -> User:
        if actor.id != user_id and not actor.is_superuser:
            raise ForbiddenError()
        return await get_or_404(self.repo, user_id)
