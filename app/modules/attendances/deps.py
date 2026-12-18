"""Cableado de dependencias: sesión → repositories + settings → caso de uso."""

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.db.session import SessionDep
from app.modules.attendances.repository import AttendanceRepository, UnitRepository
from app.modules.attendances.use_cases.list_my_attendances import ListMyAttendances
from app.modules.attendances.use_cases.mark_attendance import MarkAttendance


def get_mark_attendance(
    session: SessionDep, settings: Annotated[Settings, Depends(get_settings)]
) -> MarkAttendance:
    # Ambos repositories comparten la misma sesión, y por tanto la misma
    # transacción de la petición.
    return MarkAttendance(AttendanceRepository(session), UnitRepository(session), settings)


MarkAttendanceDep = Annotated[MarkAttendance, Depends(get_mark_attendance)]


def get_list_my_attendances(session: SessionDep) -> ListMyAttendances:
    # Solo lee asistencias (con su sede por JOIN): no necesita settings ni UnitRepository.
    return ListMyAttendances(AttendanceRepository(session))


ListMyAttendancesDep = Annotated[ListMyAttendances, Depends(get_list_my_attendances)]
