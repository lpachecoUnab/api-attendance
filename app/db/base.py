"""Base declarativa de SQLAlchemy y mixins comunes."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, MetaData, func
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Nombres de constraints predecibles: Alembic los genera igual en todas las
# bases y los casos de uso pueden identificarlos (p. ej. "uq_users_username").
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(AsyncAttrs, DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class SerialIdMixin:
    """Clave primaria entera autoincremental (SERIAL en PostgreSQL).

    Útil para tablas de negocio referenciadas por personas o sistemas externos
    (p. ej. `users`). Como los ids son secuenciales, cada ruta que reciba uno
    debe verificar permisos antes de buscar el registro (ver `GetUser`).
    """

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)


class IdMixin:
    """Clave primaria UUIDv7: no secuencial (no se puede adivinar) y ordenable por fecha.

    Se usa en tablas internas (tokens) y en las que expongan ids sin control de acceso.
    """

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
