"""Almacenamiento en una carpeta del disco local."""

from collections.abc import AsyncIterable, AsyncIterator
from pathlib import Path

import anyio

from app.core.storage.base import InvalidStorageKeyError, StoredFile, validate_key

CHUNK_SIZE = 64 * 1024


class LocalStorage:
    def __init__(self, root: Path, public_base_url: str) -> None:
        self.root = root.resolve()
        self.public_base_url = public_base_url.rstrip("/")

    def _path(self, key: str) -> Path:
        path = (self.root / validate_key(key)).resolve()
        if not path.is_relative_to(self.root):  # defensa adicional contra path traversal
            raise InvalidStorageKeyError(key)
        return path

    async def save(self, key: str, data: bytes | AsyncIterable[bytes], content_type: str) -> StoredFile:
        path = anyio.Path(self._path(key))
        await path.parent.mkdir(parents=True, exist_ok=True)
        size = 0
        async with await anyio.open_file(path, "wb") as f:
            if isinstance(data, bytes):
                await f.write(data)
                size = len(data)
            else:
                async for chunk in data:
                    await f.write(chunk)
                    size += len(chunk)
        return StoredFile(key=key, size=size, content_type=content_type)

    async def delete(self, key: str) -> None:
        await anyio.Path(self._path(key)).unlink(missing_ok=True)

    async def exists(self, key: str) -> bool:
        return await anyio.Path(self._path(key)).is_file()

    async def get_url(self, key: str, expires_in: int = 3600) -> str:
        validate_key(key)
        return f"{self.public_base_url}/{key}"

    async def open(self, key: str) -> AsyncIterator[bytes]:
        async with await anyio.open_file(self._path(key), "rb") as f:
            while chunk := await f.read(CHUNK_SIZE):
                yield chunk
