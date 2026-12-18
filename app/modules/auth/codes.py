from enum import StrEnum

from app.core.codes import register_messages


class AuthCode(StrEnum):
    AUTH_LOGIN_SUCCESS = "AUTH_LOGIN_SUCCESS"
    AUTH_TOKEN_REFRESHED = "AUTH_TOKEN_REFRESHED"
    AUTH_LOGOUT_SUCCESS = "AUTH_LOGOUT_SUCCESS"
    AUTH_PASSWORD_CHANGED = "AUTH_PASSWORD_CHANGED"
    AUTH_PASSWORD_RESET_REQUESTED = "AUTH_PASSWORD_RESET_REQUESTED"
    AUTH_PASSWORD_RESET_DONE = "AUTH_PASSWORD_RESET_DONE"
    # Errores. Deliberadamente genéricos: no revelan si la cuenta existe,
    # está inactiva o bloqueada.
    AUTH_NOT_AUTHENTICATED = "AUTH_NOT_AUTHENTICATED"
    AUTH_INVALID_CREDENTIALS = "AUTH_INVALID_CREDENTIALS"
    AUTH_TOKEN_INVALID = "AUTH_TOKEN_INVALID"
    AUTH_CSRF_FAILED = "AUTH_CSRF_FAILED"
    AUTH_INVALID_PASSWORD = "AUTH_INVALID_PASSWORD"
    AUTH_RESET_TOKEN_INVALID = "AUTH_RESET_TOKEN_INVALID"


register_messages(
    {
        AuthCode.AUTH_LOGIN_SUCCESS: "Inicio de sesión exitoso",
        AuthCode.AUTH_TOKEN_REFRESHED: "Sesión renovada",
        AuthCode.AUTH_LOGOUT_SUCCESS: "Sesión cerrada",
        AuthCode.AUTH_PASSWORD_CHANGED: "Contraseña actualizada; se cerraron las demás sesiones",
        AuthCode.AUTH_PASSWORD_RESET_REQUESTED: (
            "Si el email está registrado, recibirá un enlace para restablecer la contraseña"
        ),
        AuthCode.AUTH_PASSWORD_RESET_DONE: "Contraseña restablecida. Inicie sesión nuevamente",
        AuthCode.AUTH_NOT_AUTHENTICATED: "No autenticado",
        AuthCode.AUTH_INVALID_CREDENTIALS: "Credenciales inválidas",
        AuthCode.AUTH_TOKEN_INVALID: "Token inválido o expirado",
        AuthCode.AUTH_CSRF_FAILED: "Verificación CSRF fallida",
        AuthCode.AUTH_INVALID_PASSWORD: "La contraseña actual no es correcta",
        AuthCode.AUTH_RESET_TOKEN_INVALID: "El enlace de restablecimiento no es válido o expiró",
    }
)
