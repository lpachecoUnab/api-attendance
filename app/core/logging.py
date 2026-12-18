"""Configuración de logging: JSON en producción, texto legible en desarrollo.

Cada registro incluye el `request_id` de la petición en curso y se redactan
claves sensibles (contraseñas, tokens, cookies, secretos).
"""

import json
import logging
import logging.config
import re
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)

SENSITIVE_KEYS = ("password", "token", "authorization", "cookie", "secret")
_SENSITIVE_PATTERN = re.compile(
    r"(?i)(" + "|".join(SENSITIVE_KEYS) + r")([\"']?\s*[:=]\s*[\"']?)([^\s\"',&]+)"
)
_STANDARD_ATTRS = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "request_id"}


def redact(value: Any) -> Any:
    """Oculta valores de claves sensibles en dicts anidados y en texto."""
    if isinstance(value, dict):
        return {
            k: "***" if any(s in str(k).lower() for s in SENSITIVE_KEYS) else redact(v)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return _SENSITIVE_PATTERN.sub(r"\1\2***", value)
    return value


class ContextFilter(logging.Filter):
    """Añade el request_id y redacta datos sensibles de cada registro."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get() or "-"
        if isinstance(record.msg, str):
            record.msg = redact(record.msg)
        if record.args:
            record.args = tuple(redact(a) for a in record.args) if isinstance(record.args, tuple) else redact(record.args)
        for key in set(vars(record)) - _STANDARD_ATTRS:
            setattr(record, key, redact(getattr(record, key)))
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        extra = {k: v for k, v in vars(record).items() if k not in _STANDARD_ATTRS}
        payload.update(extra)
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)


def setup_logging(level: str = "INFO", json_logs: bool = False) -> None:
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "filters": {"context": {"()": ContextFilter}},
            "formatters": {
                "json": {"()": JsonFormatter},
                "text": {
                    "format": "%(asctime)s %(levelname)-8s [%(request_id)s] %(name)s: %(message)s",
                },
            },
            "handlers": {
                "default": {
                    "class": "logging.StreamHandler",
                    "formatter": "json" if json_logs else "text",
                    "filters": ["context"],
                },
            },
            "root": {"handlers": ["default"], "level": level.upper()},
            "loggers": {
                # El log de acceso lo emite RequestContextMiddleware (sin query string).
                "uvicorn.access": {"handlers": [], "propagate": False},
                "uvicorn.error": {"level": level.upper()},
            },
        }
    )
