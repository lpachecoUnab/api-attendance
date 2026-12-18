from collections.abc import Sequence

from app.core.pagination import PageParams
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


class ListUsers:
    def __init__(self, repo: UserRepository) -> None:
        self.repo = repo

    async def execute(self, page: PageParams) -> tuple[Sequence[User], int]:
        users = await self.repo.list(limit=page.limit, offset=page.offset)
        total = await self.repo.count()
        return users, total
