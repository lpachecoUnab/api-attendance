import logging
import uuid

from app.core.config import get_settings
from app.core.exceptions import ForbiddenError, PayloadTooLargeError
from app.core.storage import StorageBackend
from app.modules.users.exceptions import InvalidFileError
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.use_cases._common import get_or_404

logger = logging.getLogger(__name__)

# Firma (magic bytes) → (content-type, extensión). No se confía en la extensión
# ni en el content-type enviados por el cliente.
_SIGNATURES: tuple[tuple[bytes, int, str, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", 0, "image/png", "png"),
    (b"\xff\xd8\xff", 0, "image/jpeg", "jpg"),
    (b"WEBP", 8, "image/webp", "webp"),
)


def _detect_image(content: bytes) -> tuple[str, str]:
    for signature, offset, content_type, ext in _SIGNATURES:
        if content[offset : offset + len(signature)] == signature:
            if ext == "webp" and content[:4] != b"RIFF":
                continue
            return content_type, ext
    raise InvalidFileError("Formato no permitido. Use PNG, JPEG o WEBP")


class SetAvatar:
    def __init__(self, repo: UserRepository, storage: StorageBackend) -> None:
        self.repo = repo
        self.storage = storage

    async def execute(self, user_id: int, content: bytes, actor: User) -> tuple[User, str | None]:
        """Guarda el avatar. Devuelve (usuario, clave_del_avatar_anterior) para que
        el anterior se borre del storage DESPUÉS de confirmar la transacción."""
        if actor.id != user_id and not actor.is_superuser:
            raise ForbiddenError()
        if len(content) > get_settings().storage_max_size_bytes:
            raise PayloadTooLargeError()
        if not content:
            raise InvalidFileError("El archivo está vacío")
        content_type, ext = _detect_image(content)

        user = await get_or_404(self.repo, user_id)
        previous_key = user.avatar_key
        key = f"users/{user.id}/avatar/{uuid.uuid4().hex}.{ext}"

        await self.storage.save(key, content, content_type)
        try:
            user = await self.repo.update(user, {"avatar_key": key})
        except Exception:
            # Compensación: el archivo está fuera de la transacción de BD.
            await self.storage.delete(key)
            raise
        return user, previous_key
