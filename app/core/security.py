"""Primitivas criptográficas: hash de contraseñas, JWT y tokens opacos.

- Contraseñas: argon2id vía `pwdlib.PasswordHash.recommended()`.
- Access tokens: JWT (PyJWT) con algoritmo fijo y claims obligatorios.
- Refresh / reset tokens: valores aleatorios opacos; en BD solo se guarda su SHA-256.
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

_password_hash = PasswordHash.recommended()

# Hash señuelo: se verifica contra él cuando el usuario no existe para que el
# tiempo de respuesta no revele si la cuenta existe.
_DUMMY_HASH = _password_hash.hash("dummy-password-for-timing-attacks")

ACCESS_TOKEN_TYPE = "access"
_REQUIRED_CLAIMS = ["exp", "iat", "nbf", "iss", "aud", "sub", "jti", "type", "ver"]


# --- Contraseñas --------------------------------------------------------------


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed: str) -> tuple[bool, str | None]:
    """Verifica la contraseña. Devuelve (válida, nuevo_hash_si_hay_que_actualizar)."""
    return _password_hash.verify_and_update(password, hashed)


def verify_dummy_password(password: str) -> None:
    """Consume el mismo tiempo que una verificación real (usuario inexistente)."""
    _password_hash.verify(password, _DUMMY_HASH)


# --- JWT ------------------------------------------------------------------------


class InvalidAccessTokenError(Exception):
    """El token no es válido (firma, expiración, claims o tipo)."""


def create_access_token(subject: str, token_version: int) -> tuple[str, int]:
    """Crea un access token. Devuelve (token, segundos_de_vida)."""
    settings = get_settings()
    now = datetime.now(UTC)
    expires_in = settings.access_token_expire_minutes * 60
    payload: dict[str, Any] = {
        "sub": subject,
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(seconds=expires_in),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "jti": uuid.uuid4().hex,
        "type": ACCESS_TOKEN_TYPE,
        "ver": token_version,
    }
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm)
    return token, expires_in


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],  # lista fija: nunca se toma del header del token
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            leeway=timedelta(seconds=10),
            options={"require": _REQUIRED_CLAIMS},
        )
    except jwt.InvalidTokenError as exc:
        raise InvalidAccessTokenError(type(exc).__name__) from exc
    if claims.get("type") != ACCESS_TOKEN_TYPE or not isinstance(claims.get("ver"), int):
        raise InvalidAccessTokenError("invalid claims")
    return claims


# --- Tokens opacos ----------------------------------------------------------------


def generate_opaque_token() -> str:
    """Token aleatorio de 256 bits, seguro para URL."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """SHA-256 hex del token (64 caracteres). Es lo único que se guarda en BD."""
    return hashlib.sha256(token.encode()).hexdigest()


def tokens_equal(a: str, b: str) -> bool:
    return secrets.compare_digest(a.encode(), b.encode())
