"""Errores de negocio del módulo de asistencia.

Cada uno hereda de la clase genérica que fija su status HTTP (404 o 422) y
aporta su propio código; el handler global los convierte en el sobre estándar.
"""

from app.core.exceptions import BusinessRuleError, NotFoundError
from app.modules.attendances.codes import AttendanceCode


class UnitNotFoundError(NotFoundError):
    """El `unit_code` leído del QR no corresponde a ninguna sede (404)."""

    code = AttendanceCode.ATTENDANCE_UNIT_NOT_FOUND


class UnitWithoutLocationError(BusinessRuleError):
    """La sede no tiene latitud, longitud o radio: no hay contra qué validar (422)."""

    code = AttendanceCode.ATTENDANCE_UNIT_WITHOUT_LOCATION


class LowAccuracyError(BusinessRuleError):
    """El margen de error del GPS supera el máximo configurado (422)."""

    code = AttendanceCode.ATTENDANCE_LOW_ACCURACY


class InvalidDateRangeError(BusinessRuleError):
    """En el listado, `date_from` es posterior a `date_to` (422)."""

    code = AttendanceCode.ATTENDANCE_INVALID_DATE_RANGE

# Ya no hay error por estar fuera del radio: esas marcas se registran con
# `in_range=False` (código de éxito ATTENDANCE_REGISTERED_OUT_OF_RANGE).
