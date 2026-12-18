"""Configuración de la aplicación leída de variables de entorno y `.env`.

Toda la configuración pasa por `Settings`. En `production` se valida al arrancar
que no haya valores inseguros; si los hay, la aplicación no inicia.
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BeforeValidator, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

INSECURE_SECRET_PREFIX = "change-me"


def _split_comma(value: Any) -> Any:
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return value


CommaSeparated = Annotated[list[str], NoDecode, BeforeValidator(_split_comma)]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        env_ignore_empty=True,  # VAR= (vacía) → se usa el valor por defecto
    )

    # --- Aplicación -------------------------------------------------------
    app_name: str = "API Core"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"
    docs_enabled: bool | None = None  # None → habilitado salvo en producción
    log_level: str = "INFO"
    log_json: bool | None = None  # None → JSON solo en producción
    cors_origins: CommaSeparated = []
    trusted_proxies: CommaSeparated = []

    # --- Base de datos ----------------------------------------------------
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/api_core"
    database_echo: bool = False

    # --- JWT / autenticación ---------------------------------------------
    jwt_secret: SecretStr = SecretStr(f"{INSECURE_SECRET_PREFIX}-generate-with-openssl-rand-hex-32")
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    jwt_issuer: str = "api-core"
    jwt_audience: str = "api-core-clients"
    access_token_expire_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=90)
    password_reset_expire_minutes: int = Field(default=30, ge=5, le=120)
    auth_max_failed_logins: int = 5
    auth_lockout_base_seconds: int = 60
    auth_lockout_max_seconds: int = 3600
    auth_rate_limit_per_minute: int = 10
    password_min_length: int = 12
    password_max_length: int = 128

    # --- Correo -------------------------------------------------------------
    mail_backend: Literal["console", "smtp"] = "console"
    mail_from: str = "API Core <no-reply@example.com>"
    smtp_host: str = "localhost"
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_use_tls: bool = False  # TLS implícito (465). Si es False se exige STARTTLS.
    smtp_timeout: int = 30
    frontend_reset_url: str = "http://localhost:3000/reset-password"

    # --- Almacenamiento de archivos -----------------------------------------
    storage_backend: Literal["local", "s3"] = "local"
    storage_local_path: Path = Path("./uploads")
    storage_public_base_url: str = "http://localhost:8000/files"
    storage_max_size_mb: int = Field(default=5, ge=1)
    s3_bucket: str | None = None
    s3_region: str | None = None
    s3_endpoint_url: str | None = None

    # --- Asistencia ---------------------------------------------------------
    # Zona horaria IANA en la que se guardan las horas locales (p. ej. `clock_in`
    # de asistencias, que en la BD es TIMESTAMP sin zona). En Windows requiere el
    # paquete `tzdata`, que trae la base de zonas horarias.
    app_timezone: str = "America/Bogota"
    # Margen de error máximo (metros) aceptado en la posición GPS de una marca.
    attendance_max_accuracy_m: float = Field(default=100, gt=0)

    # --- Propiedades derivadas ----------------------------------------------
    @property
    def timezone(self) -> ZoneInfo:
        return ZoneInfo(self.app_timezone)

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def show_docs(self) -> bool:
        return self.docs_enabled if self.docs_enabled is not None else not self.is_production

    @property
    def use_json_logs(self) -> bool:
        return self.log_json if self.log_json is not None else self.is_production

    @property
    def storage_max_size_bytes(self) -> int:
        return self.storage_max_size_mb * 1024 * 1024

    @model_validator(mode="after")
    def _validate_security(self) -> Self:
        secret = self.jwt_secret.get_secret_value()
        if len(secret.encode()) < 32:
            raise ValueError("JWT_SECRET debe tener al menos 32 bytes")
        if self.storage_backend == "s3" and not self.s3_bucket:
            raise ValueError("S3_BUCKET es obligatorio cuando STORAGE_BACKEND=s3")
        # Una zona mal escrita (o sin `tzdata` instalado) debe impedir el
        # arranque, no fallar en la primera marca de asistencia.
        try:
            ZoneInfo(self.app_timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"APP_TIMEZONE no es una zona horaria válida: {self.app_timezone}") from exc
        if self.is_production:
            problems: list[str] = []
            if secret.startswith(INSECURE_SECRET_PREFIX):
                problems.append("JWT_SECRET tiene el valor de ejemplo")
            if self.debug:
                problems.append("DEBUG debe ser false")
            if self.mail_backend == "console":
                problems.append("MAIL_BACKEND=console no está permitido")
            if "*" in self.cors_origins:
                problems.append("CORS_ORIGINS no puede contener '*'")
            if problems:
                raise ValueError("Configuración insegura para producción: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
