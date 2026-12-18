"""Motor async y sesión por petición.

`get_session` abre una transacción por petición: hace commit si el endpoint
termina bien y rollback si se lanza cualquier excepción. Se inyecta con
`scope="function"` (ver `SessionDep` abajo) para que el commit ocurra ANTES de
enviar la respuesta: así un fallo al confirmar nunca llega al cliente como 200.
"""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings


def _create_engine() -> AsyncEngine:
    settings = get_settings()
    return create_async_engine(settings.database_url, echo=settings.database_echo, pool_pre_ping=True)


engine: AsyncEngine = _create_engine()
SessionFactory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionFactory() as session:
        try:
            yield session
            await session.commit()
        except BaseException:
            await session.rollback()
            raise


# scope="function": el commit/rollback corre antes de enviar la respuesta.
SessionDep = Annotated[AsyncSession, Depends(get_session, scope="function")]
