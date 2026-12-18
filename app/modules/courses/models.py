import datetime as dt

from sqlalchemy import Integer, PrimaryKeyConstraint, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, SerialIdMixin


class CourseAssigned(SerialIdMixin, Base):
    """Curso asignado a un docente (`user_id`) con su día y horario semanal."""

    __tablename__ = "courses_assigned"
    # La tabla ya existía en la BD (no la creó Alembic): se declara el nombre real
    # de su PK para que el model coincida con la BD y `alembic check` no la vea distinta.
    __table_args__ = (PrimaryKeyConstraint("id", name="cursos_assigned_pkey"),)

    user_id: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(500))
    time_ini: Mapped[dt.time] = mapped_column(Time)
    time_end: Mapped[dt.time] = mapped_column(Time)
    # Día de la semana como texto, igual que en la BD: `day` es el número
    # ("6") y `day_name` el nombre ("SABADO"). Ambos admiten NULL en la tabla.
    day: Mapped[str | None] = mapped_column(String(200))
    day_name: Mapped[str | None] = mapped_column(String(200))

    def __repr__(self) -> str:
        return f"<CourseAssigned id={self.id} user_id={self.user_id}>"
