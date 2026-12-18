"""Códigos de respuesta genéricos y sus mensajes por defecto.

Cada módulo puede definir sus propios códigos en `<modulo>/codes.py` usando
`register_messages()` para asociarles un mensaje por defecto.
"""

from enum import StrEnum


class ResponseCode(StrEnum):
    # Éxito
    SUCCESS = "SUCCESS"
    SUCCESS_LIST = "SUCCESS_LIST"
    SUCCESS_GET = "SUCCESS_GET"
    SUCCESS_CREATE = "SUCCESS_CREATE"
    SUCCESS_UPDATE = "SUCCESS_UPDATE"
    SUCCESS_DELETE = "SUCCESS_DELETE"
    # Error
    BAD_REQUEST = "BAD_REQUEST"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    CONFLICT = "CONFLICT"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    UNSUPPORTED_MEDIA_TYPE = "UNSUPPORTED_MEDIA_TYPE"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"


_MESSAGES: dict[str, str] = {
    ResponseCode.SUCCESS: "Operación realizada satisfactoriamente",
    ResponseCode.SUCCESS_LIST: "Registros obtenidos satisfactoriamente",
    ResponseCode.SUCCESS_GET: "Registro obtenido satisfactoriamente",
    ResponseCode.SUCCESS_CREATE: "Registro creado satisfactoriamente",
    ResponseCode.SUCCESS_UPDATE: "Registro actualizado satisfactoriamente",
    ResponseCode.SUCCESS_DELETE: "Registro eliminado satisfactoriamente",
    ResponseCode.BAD_REQUEST: "La solicitud no es válida",
    ResponseCode.UNAUTHORIZED: "No autenticado",
    ResponseCode.FORBIDDEN: "No tiene permisos para realizar esta acción",
    ResponseCode.NOT_FOUND: "Recurso no encontrado",
    ResponseCode.METHOD_NOT_ALLOWED: "Método no permitido",
    ResponseCode.CONFLICT: "El recurso entra en conflicto con uno existente",
    ResponseCode.PAYLOAD_TOO_LARGE: "El contenido enviado supera el tamaño permitido",
    ResponseCode.UNSUPPORTED_MEDIA_TYPE: "Tipo de contenido no soportado",
    ResponseCode.VALIDATION_ERROR: "Los datos enviados no son válidos",
    ResponseCode.RATE_LIMITED: "Demasiadas solicitudes, intente más tarde",
    ResponseCode.INTERNAL_ERROR: "Ocurrió un error interno",
    ResponseCode.SERVICE_UNAVAILABLE: "Servicio no disponible",
}


def register_messages(messages: dict[str, str]) -> None:
    """Registra los mensajes por defecto de los códigos de un módulo."""
    _MESSAGES.update(messages)


def default_message(code: str) -> str:
    return _MESSAGES.get(code, _MESSAGES[ResponseCode.SUCCESS if code.startswith("SUCCESS") else ResponseCode.INTERNAL_ERROR])
