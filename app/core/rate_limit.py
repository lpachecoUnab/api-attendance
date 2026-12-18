"""Límite de peticiones por clave (p. ej. IP) con ventana deslizante.

`MemoryRateLimiter` sirve para un único proceso. Si en el futuro se despliegan
varias instancias o workers, implementar `RateLimiter` con Redis y cambiar
`get_rate_limiter()`.
"""

import asyncio
import ipaddress
import math
import time
from collections import deque
from functools import lru_cache
from typing import Protocol

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import RateLimitedError


class RateLimiter(Protocol):
    async def hit(self, key: str, limit: int, window_seconds: int) -> int | None:
        """Registra un intento. Devuelve None si se permite o los segundos a esperar."""
        ...


class MemoryRateLimiter:
    def __init__(self, max_keys: int = 100_000) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = asyncio.Lock()
        self._max_keys = max_keys

    async def hit(self, key: str, limit: int, window_seconds: int) -> int | None:
        now = time.monotonic()
        async with self._lock:
            if len(self._hits) >= self._max_keys:
                self._evict(now, window_seconds)
            bucket = self._hits.setdefault(key, deque())
            while bucket and now - bucket[0] >= window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                return max(1, math.ceil(window_seconds - (now - bucket[0])))
            bucket.append(now)
            return None

    def _evict(self, now: float, window_seconds: int) -> None:
        stale = [k for k, b in self._hits.items() if not b or now - b[-1] >= window_seconds]
        for k in stale:
            del self._hits[k]
        if len(self._hits) >= self._max_keys:  # aún lleno: descarta la mitad más antigua
            for k in list(self._hits)[: self._max_keys // 2]:
                del self._hits[k]


@lru_cache
def get_rate_limiter() -> RateLimiter:
    return MemoryRateLimiter()


def client_ip(request: Request) -> str:
    """IP del cliente. Solo confía en X-Forwarded-For si la conexión viene de un
    proxy listado en TRUSTED_PROXIES (evita que el cliente falsifique su IP)."""
    peer = request.client.host if request.client else "unknown"
    trusted = get_settings().trusted_proxies
    if not trusted or not _ip_in(peer, trusted):
        return peer
    forwarded = request.headers.get("x-forwarded-for", "")
    # Se recorre de derecha a izquierda descartando proxies de confianza.
    for candidate in reversed([p.strip() for p in forwarded.split(",") if p.strip()]):
        if not _ip_in(candidate, trusted):
            return candidate
    return peer


def _ip_in(ip: str, networks: list[str]) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(addr in ipaddress.ip_network(n, strict=False) for n in networks)


def rate_limit(scope: str, limit: int | None = None, window_seconds: int = 60):
    """Dependencia de FastAPI: limita peticiones por IP para un grupo de rutas.

    Uso: `dependencies=[Depends(rate_limit("auth"))]`
    """

    async def dependency(request: Request) -> None:
        max_hits = limit or get_settings().auth_rate_limit_per_minute
        retry_after = await get_rate_limiter().hit(f"{scope}:{client_ip(request)}", max_hits, window_seconds)
        if retry_after is not None:
            raise RateLimitedError(retry_after)

    return dependency
