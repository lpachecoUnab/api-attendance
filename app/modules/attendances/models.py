"""Models de asistencia: sedes (`units`) y registros de asistencia (`attendances`).

Estas tablas ya existían en la BD (no las creó Alembic). Por eso los nombres de
PK y FK se declaran explícitamente con los nombres reales de la BD: la naming
convention de `Base` generaría otros (p. ej. `pk_units`) y `alembic check`
reportaría diferencias que no existen.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, Numeric, PrimaryKeyConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, SerialIdMixin

# Coordenadas en grados decimales: 9 dígitos en total, 6 decimales (~11 cm de
# precisión). Alcanza para latitud (-90..90) y longitud (-180..180).
# NUMERIC guarda el valor exacto, sin errores de redondeo de coma flotante.
Coordinate = Numeric(9, 6)


class Unit(SerialIdMixin, Base):
    """Sede o unidad donde se dictan las clases (p. ej. MONTERIA, código "0001")."""

    __tablename__ = "units"
    __table_args__ = (PrimaryKeyConstraint("id", name="units_pkey"),)

    name: Mapped[str] = mapped_column(String(255))
    # Código de la sede, el que va en el QR. Único: con él se identifica la sede
    # al marcar asistencia. La naming convention genera `uq_units_code`, el mismo
    # nombre que tiene la restricción en la BD.
    code: Mapped[str] = mapped_column(String(10), unique=True)

    # Geocerca de la sede: centro (latitude, longitude) y radio permitido en
    # metros. Sirven para validar que una marca de asistencia se hizo dentro de
    # la sede. Son opcionales porque las sedes existentes aún no tienen estos
    # datos; una sede sin geocerca no puede validar la ubicación.
    latitude: Mapped[Decimal | None] = mapped_column(Coordinate)
    longitude: Mapped[Decimal | None] = mapped_column(Coordinate)
    radius_m: Mapped[int | None] = mapped_column(Integer)

    def __repr__(self) -> str:
        return f"<Unit id={self.id} code={self.code}>"


class Attendance(SerialIdMixin, Base):
    """Marca de asistencia de un docente en una sede, con su posición GPS.

    La asistencia es a la sede (escaneando su QR), no a un curso: un docente
    puede marcar varias veces al día.
    """

    __tablename__ = "attendances"
    __table_args__ = (PrimaryKeyConstraint("id", name="attendances_pkey"),)

    # La FK se declara con texto ("users.id") en vez de importar el model User,
    # para no acoplar módulos entre sí.
    # RESTRICT en BD: no se puede borrar un usuario o sede con asistencias.
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_attendances_user_id", ondelete="RESTRICT", onupdate="RESTRICT")
    )
    # Hora local de Colombia (America/Bogota). En la BD es TIMESTAMP sin zona
    # horaria, por eso timezone=False; la zona la fija `Settings.app_timezone`.
    clock_in: Mapped[datetime] = mapped_column(DateTime(timezone=False))
    unit_id: Mapped[int] = mapped_column(
        ForeignKey("units.id", name="fk_attendances_unit_id", ondelete="RESTRICT", onupdate="RESTRICT")
    )

    # Posición GPS desde donde el docente marcó la asistencia. Obligatoria:
    # una marca sin ubicación se rechaza.
    latitude: Mapped[Decimal] = mapped_column(Coordinate)
    longitude: Mapped[Decimal] = mapped_column(Coordinate)
    # Margen de error en metros que informa el dispositivo. Opcional porque no
    # todos los dispositivos lo envían; si viene, permite descartar lecturas
    # demasiado imprecisas.
    accuracy: Mapped[float | None] = mapped_column(Float)

    # Resultado de la validación de geocerca al momento de marcar. Se registran
    # también las marcas fuera del área: `in_range` dice si quedó dentro del
    # radio de la sede y `distance_m` guarda la distancia calculada como
    # evidencia (si luego cambia la geocerca de la sede, no podría recalcularse).
    in_range: Mapped[bool] = mapped_column(Boolean)
    distance_m: Mapped[float] = mapped_column(Float)

    def __repr__(self) -> str:
        return f"<Attendance id={self.id} user_id={self.user_id} unit_id={self.unit_id} in_range={self.in_range}>"
