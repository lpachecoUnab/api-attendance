"""Interfaz de almacenamiento de archivos. Las features dependen solo de
`StorageBackend`; el backend concreto (disco o S3) se elige por configuración."""

import re
from collections.abc import AsyncIterable, AsyncIterator
from dataclasses import dataclass
from typing import Protocol

_VALID_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/_.-]{0,511}$")


@dataclass(frozen=True, slots=True)
class StoredFile:
    key: str
    size: int
    content_type: str


class StorageBackend(Protocol):
    async def save(self, key: str, data: bytes | AsyncIterable[bytes], content_type: str) -> StoredFile: ...

    async def delete(self, key: str) -> None:
        """Elimina el archivo. No falla si no existe."""
        ...

    async def exists(self, key: str) -> bool: ...

    async def get_url(self, key: str, expires_in: int = 3600) -> str: ...

    def open(self, key: str) -> AsyncIterator[bytes]:
        """Lee el archivo por bloques (para descargas a través del API)."""
        ...


class InvalidStorageKeyError(ValueError):
    pass


def validate_key(key: str) -> str:
    """Rechaza claves con rutas absolutas, `..`, `\\` o caracteres no permitidos."""
    if not _VALID_KEY.match(key) or any(part in ("", ".", "..") for part in key.split("/")):
        raise InvalidStorageKeyError(f"Clave de almacenamiento no válida: {key!r}")
    return key
