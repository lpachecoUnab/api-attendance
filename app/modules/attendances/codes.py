from enum import StrEnum

from app.core.codes import register_messages


class AttendanceCode(StrEnum):
    """Códigos de respuesta propios del módulo de asistencia."""

    # Éxito: la marca quedó registrada. Hay dos códigos para que la app pueda
    # avisar al docente cuando su marca quedó fuera del área de la sede.
    ATTENDANCE_REGISTERED = "ATTENDANCE_REGISTERED"
    ATTENDANCE_REGISTERED_OUT_OF_RANGE = "ATTENDANCE_REGISTERED_OUT_OF_RANGE"
    # Errores: uno por cada validación del caso de uso, para que la app pueda
    # mostrar un mensaje específico según el código.
    ATTENDANCE_UNIT_NOT_FOUND = "ATTENDANCE_UNIT_NOT_FOUND"
    ATTENDANCE_UNIT_WITHOUT_LOCATION = "ATTENDANCE_UNIT_WITHOUT_LOCATION"
    ATTENDANCE_LOW_ACCURACY = "ATTENDANCE_LOW_ACCURACY"
    # Listado: `date_from` posterior a `date_to`.
    ATTENDANCE_INVALID_DATE_RANGE = "ATTENDANCE_INVALID_DATE_RANGE"


# Mensajes por defecto (en español) que viajan en el campo `message` del sobre.
register_messages(
    {
        AttendanceCode.ATTENDANCE_REGISTERED: "Asistencia registrada satisfactoriamente",
        AttendanceCode.ATTENDANCE_REGISTERED_OUT_OF_RANGE: "Asistencia registrada fuera del área permitida de la sede",
        AttendanceCode.ATTENDANCE_UNIT_NOT_FOUND: "La sede del código QR no existe",
        AttendanceCode.ATTENDANCE_UNIT_WITHOUT_LOCATION: "La sede no tiene ubicación configurada; no se puede validar la asistencia",
        AttendanceCode.ATTENDANCE_LOW_ACCURACY: "La precisión del GPS es insuficiente; intente de nuevo en un lugar abierto",
        AttendanceCode.ATTENDANCE_INVALID_DATE_RANGE: "La fecha inicial no puede ser posterior a la fecha final",
    }
)
