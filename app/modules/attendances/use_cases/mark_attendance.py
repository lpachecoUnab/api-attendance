"""Marcar asistencia en una sede: QR (código de sede) + posición GPS."""

import math
from dataclasses import dataclass
from decimal import Decimal

from app.core.clock import local_now
from app.core.config import Settings
from app.core.responses import ErrorDetail
from app.modules.attendances.exceptions import (
    LowAccuracyError,
    UnitNotFoundError,
    UnitWithoutLocationError,
)
from app.modules.attendances.models import Attendance, Unit
from app.modules.attendances.repository import AttendanceRepository, UnitRepository
from app.modules.attendances.schemas import AttendanceCreate
from app.modules.users.models import User

# Radio medio de la Tierra en metros (valor de la IUGG), usado por haversine.
EARTH_RADIUS_M = 6_371_008.8
# Las columnas de coordenadas son NUMERIC(9,6): se redondea a 6 decimales
# (~11 cm) para que PostgreSQL no tenga que truncar el valor.
COORDINATE_STEP = Decimal("0.000001")


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia en metros entre dos puntos (fórmula de haversine).

    Trata la Tierra como una esfera: el error es menor al 0,5 %, despreciable
    para radios de sede de decenas o cientos de metros.
    """
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


@dataclass(frozen=True)
class MarkAttendanceResult:
    """Lo que devuelve el caso de uso: la asistencia guardada (que ya incluye
    `in_range` y `distance_m`) y su sede, cuyo código y nombre muestra la app."""

    attendance: Attendance
    unit: Unit


class MarkAttendance:
    """Registra la asistencia del docente autenticado en la sede del QR,
    siempre que su posición GPS sea precisa. Si queda fuera del radio de la
    sede, la marca se guarda igual con `in_range=False`."""

    def __init__(self, attendances: AttendanceRepository, units: UnitRepository, settings: Settings) -> None:
        self.attendances = attendances
        self.units = units
        self.settings = settings

    async def execute(self, data: AttendanceCreate, actor: User) -> MarkAttendanceResult:
        # 1. La sede del QR debe existir. Se busca por código, no por id: es lo
        #    que trae el QR.
        unit = await self.units.get_by_code(data.unit_code)
        if unit is None:
            raise UnitNotFoundError(errors=[ErrorDetail(field="unit_code", message="No existe una sede con ese código")])

        # 2. Sin centro y radio no hay contra qué comparar la posición. Se
        #    rechaza en vez de aceptar la marca sin validar.
        if unit.latitude is None or unit.longitude is None or unit.radius_m is None:
            raise UnitWithoutLocationError()

        # 3. Una lectura muy imprecisa no prueba que el docente esté en la sede,
        #    aunque el punto caiga dentro del radio.
        max_accuracy = self.settings.attendance_max_accuracy_m
        if data.accuracy > max_accuracy:
            raise LowAccuracyError(
                errors=[
                    ErrorDetail(
                        field="accuracy",
                        message=f"El margen de error es de {data.accuracy:.0f} m; el máximo permitido es {max_accuracy:.0f} m",
                    )
                ]
            )

        # 4. Se calcula si la posición cae dentro del radio de la sede. Ya no se
        #    rechaza la marca: se registra igual y queda constancia en `in_range`
        #    (y la distancia en `distance_m`) para revisarla después.
        distance = distance_m(data.latitude, data.longitude, float(unit.latitude), float(unit.longitude))
        in_range = distance <= unit.radius_m

        # 5. Se guarda. `user_id` sale del token (actor) y `clock_in` del reloj
        #    del servidor en hora de Colombia, nunca del cliente.
        attendance = await self.attendances.add(
            Attendance(
                user_id=actor.id,
                unit_id=unit.id,
                clock_in=local_now(self.settings.timezone),
                latitude=Decimal(str(data.latitude)).quantize(COORDINATE_STEP),
                longitude=Decimal(str(data.longitude)).quantize(COORDINATE_STEP),
                accuracy=data.accuracy,
                in_range=in_range,
                distance_m=round(distance, 1),
            )
        )
        return MarkAttendanceResult(attendance=attendance, unit=unit)
