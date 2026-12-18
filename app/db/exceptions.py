"""Errores de base de datos traducidos a excepciones propias.

El repository convierte `IntegrityError` en estas excepciones; los casos de uso
las traducen a errores de negocio (p. ej. `UsernameTakenError`). Así el resto
del código no depende de los mensajes de cada driver.
"""

import re

from sqlalchemy.exc import IntegrityError

_CONSTRAINT_PATTERNS = (
    re.compile(r'constraint "(?P<name>[^"]+)"'),  # PostgreSQL (asyncpg)
    re.compile(r"UNIQUE constraint failed: (?P<name>[\w.]+)"),  # SQLite
)


class DatabaseIntegrityError(Exception):
    def __init__(self, constraint: str | None) -> None:
        self.constraint = constraint
        super().__init__(constraint or "integrity error")


class UniqueViolationError(DatabaseIntegrityError):
    pass


class ForeignKeyViolationError(DatabaseIntegrityError):
    pass


def translate_integrity_error(exc: IntegrityError) -> DatabaseIntegrityError:
    orig = exc.orig
    sqlstate = getattr(orig, "sqlstate", None) or getattr(getattr(orig, "__cause__", None), "sqlstate", None)
    constraint = getattr(getattr(orig, "__cause__", None), "constraint_name", None) or getattr(orig, "constraint_name", None)
    text = str(orig)
    if constraint is None:
        for pattern in _CONSTRAINT_PATTERNS:
            if match := pattern.search(text):
                constraint = match.group("name")
                break
    if sqlstate == "23503" or "FOREIGN KEY" in text.upper():
        return ForeignKeyViolationError(constraint)
    if sqlstate == "23505" or "UNIQUE" in text.upper():
        return UniqueViolationError(constraint)
    return DatabaseIntegrityError(constraint)
