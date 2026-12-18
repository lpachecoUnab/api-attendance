"""Rutas del módulo de asistencia.

Rutas delgadas: reciben la petición, llaman a `execute()` del caso de uso y
envuelven el resultado en el sobre estándar. Las validaciones viven en el caso de uso.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.pagination import PageDep
from app.core.responses import ApiResponse, created, paginated
from app.modules.attendances.codes import AttendanceCode
from app.modules.attendances.deps import ListMyAttendancesDep, MarkAttendanceDep
from app.modules.attendances.models import Attendance, Unit
from app.modules.attendances.schemas import AttendanceCreate, AttendanceRead, MyAttendancesFilter
from app.modules.auth.deps import CurrentUserDep

router = APIRouter(prefix="/attendances", tags=["attendances"])


@router.post(
    "",
    status_code=201,
    response_model=ApiResponse[AttendanceRead],
    summary="Marcar asistencia en una sede",
    description=(
        "El docente escanea el QR de la sede (`unit_code`), la app captura la posición GPS "
        "y la envía. Se valida que la sede exista y tenga ubicación configurada, y que la "
        "precisión del GPS no supere el máximo. La marca se registra aunque la posición quede "
        "fuera del radio de la sede: `in_range` indica si quedó dentro y el código de la "
        "respuesta es `ATTENDANCE_REGISTERED` o `ATTENDANCE_REGISTERED_OUT_OF_RANGE`. "
        "El usuario sale del token y la hora del reloj del servidor (America/Bogota)."
    ),
)
async def mark_attendance(data: AttendanceCreate, use_case: MarkAttendanceDep, current_user: CurrentUserDep):
    result = await use_case.execute(data, current_user)
    # La respuesta combina la asistencia guardada con el código y el nombre de
    # la sede, que no están en la tabla `attendances`.
    attendance = result.attendance
    # Mismo status 201 en ambos casos; el código distinto permite a la app
    # avisar al docente que su marca quedó fuera del área.
    code = (
        AttendanceCode.ATTENDANCE_REGISTERED
        if attendance.in_range
        else AttendanceCode.ATTENDANCE_REGISTERED_OUT_OF_RANGE
    )
    return created(_to_read(attendance, result.unit), code=code)


@router.get(
    "/me",
    response_model=ApiResponse[list[AttendanceRead]],
    summary="Listar mis asistencias",
    description=(
        "Marcas del usuario autenticado (el id sale del token), de la más reciente a la más "
        "antigua, paginadas con `limit`/`offset`. Filtros opcionales: rango de días "
        "(`date_from`, `date_to`, inclusivos, hora de Colombia) e `in_range`."
    ),
)
async def list_my_attendances(
    use_case: ListMyAttendancesDep,
    page: PageDep,
    filters: Annotated[MyAttendancesFilter, Query()],
    current_user: CurrentUserDep,
):
    items, total = await use_case.execute(current_user, page, filters)
    return paginated([_to_read(attendance, unit) for attendance, unit in items], total, page)


def _to_read(attendance: Attendance, unit: Unit) -> AttendanceRead:
    """Arma la respuesta de una marca: sus columnas más el código y el nombre
    de la sede, que no están en `attendances`. La usan el POST y el listado."""
    return AttendanceRead(
        id=attendance.id,
        user_id=attendance.user_id,
        unit_id=attendance.unit_id,
        unit_code=unit.code,
        unit_name=unit.name,
        clock_in=attendance.clock_in,
        # Decimal → float: Pydantic serializaría Decimal como texto en JSON.
        latitude=float(attendance.latitude),
        longitude=float(attendance.longitude),
        accuracy=attendance.accuracy,
        distance_m=attendance.distance_m,
        in_range=attendance.in_range,
    )
