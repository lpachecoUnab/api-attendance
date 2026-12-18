from enum import StrEnum

from app.core.codes import register_messages


class UserCode(StrEnum):
    USER_NOT_FOUND = "USER_NOT_FOUND"
    USER_USERNAME_TAKEN = "USER_USERNAME_TAKEN"
    USER_EMAIL_TAKEN = "USER_EMAIL_TAKEN"
    USER_WEAK_PASSWORD = "USER_WEAK_PASSWORD"
    USER_INVALID_FILE = "USER_INVALID_FILE"
    USER_CANNOT_DELETE_SELF = "USER_CANNOT_DELETE_SELF"
    USER_AVATAR_UPDATED = "USER_AVATAR_UPDATED"


register_messages(
    {
        UserCode.USER_NOT_FOUND: "Usuario no encontrado",
        UserCode.USER_USERNAME_TAKEN: "El nombre de usuario ya está en uso",
        UserCode.USER_EMAIL_TAKEN: "El email ya está registrado",
        UserCode.USER_WEAK_PASSWORD: "La contraseña no cumple la política de seguridad",
        UserCode.USER_INVALID_FILE: "El archivo no es válido",
        UserCode.USER_CANNOT_DELETE_SELF: "No puede eliminar su propia cuenta",
        UserCode.USER_AVATAR_UPDATED: "Avatar actualizado satisfactoriamente",
    }
)
