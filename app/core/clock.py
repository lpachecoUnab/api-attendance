"""Utilidades de tiempo: todo en UTC y con zona horaria."""

from datetime import UTC, datetime, tzinfo


def utcnow() -> datetime:
    return datetime.now(UTC)


def local_now(tz: tzinfo) -> datetime:
    """Hora actual en la zona `tz`, SIN zona adjunta (naive).

    Para columnas TIMESTAMP sin zona que guardan hora local (p. ej. `clock_in`
    de asistencias): se calcula en la zona correcta y se quita `tzinfo` para que
    asyncpg no la convierta a otra hora al guardarla.
    """
    return datetime.now(tz).replace(tzinfo=None)


def as_aware(value: datetime) -> datetime:
    """Algunos drivers (p. ej. SQLite) devuelven fechas sin zona; se asume UTC."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
