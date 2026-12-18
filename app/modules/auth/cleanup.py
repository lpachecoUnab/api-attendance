"""Limpia refresh tokens expirados y tokens de restablecimiento usados o vencidos.

Programar con cron (p. ej. una vez al día):

    uv run python -m app.modules.auth.cleanup
"""

import asyncio

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db.session import SessionFactory, engine
from app.modules.auth.repository import PasswordResetTokenRepository, RefreshTokenRepository


async def cleanup() -> tuple[int, int]:
    now = utcnow()
    async with SessionFactory() as session, session.begin():
        refresh = await RefreshTokenRepository(session).delete_expired(now)
        resets = await PasswordResetTokenRepository(session).delete_expired(now)
    await engine.dispose()
    return refresh, resets


if __name__ == "__main__":
    settings = get_settings()
    setup_logging(settings.log_level, settings.use_json_logs)
    refresh_count, reset_count = asyncio.run(cleanup())
    print(f"Eliminados: {refresh_count} refresh tokens, {reset_count} tokens de restablecimiento")
