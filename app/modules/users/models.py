from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, false, func, text, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, SerialIdMixin, TimestampMixin

# Nombres generados por NAMING_CONVENTION; los casos de uso los usan para
# traducir violaciones de unicidad a errores de negocio.
UQ_USERNAME = "uq_users_username"
UQ_EMAIL = "uq_users_email"


class User(SerialIdMixin, TimestampMixin, Base):
    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String(50), unique=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    # Seguridad de autenticación
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    failed_login_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    avatar_key: Mapped[str | None] = mapped_column(String(512))

    def __repr__(self) -> str:  # nunca incluir datos sensibles
        return f"<User id={self.id} username={self.username!r}>"
