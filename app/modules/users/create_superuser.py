"""Crea el primer superusuario.

    uv run python -m app.modules.users.create_superuser --username admin --email admin@example.com \
        --first-name Admin --last-name Sistema

La contraseña se pide de forma interactiva (no queda en el historial de la
terminal). En entornos no interactivos puede pasarse en SUPERUSER_PASSWORD.
"""

import argparse
import asyncio
import getpass
import os
import sys

from pydantic import ValidationError

from app.core.exceptions import AppError
from app.db.session import SessionFactory, engine
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserCreate
from app.modules.users.use_cases.create_user import CreateUser


async def create_superuser(data: UserCreate) -> None:
    async with SessionFactory() as session, session.begin():
        repo = UserRepository(session)
        user = await CreateUser(repo).execute(data)
        await repo.update(user, {"is_superuser": True})
    await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Crear superusuario")
    parser.add_argument("--username", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--first-name", required=True)
    parser.add_argument("--last-name", required=True)
    args = parser.parse_args()

    password = os.environ.get("SUPERUSER_PASSWORD") or getpass.getpass("Contraseña: ")
    if not os.environ.get("SUPERUSER_PASSWORD") and password != getpass.getpass("Repita la contraseña: "):
        print("Las contraseñas no coinciden", file=sys.stderr)
        return 1
    try:
        data = UserCreate(
            username=args.username,
            email=args.email,
            first_name=args.first_name,
            last_name=args.last_name,
            password=password,
        )
        asyncio.run(create_superuser(data))
    except ValidationError as exc:
        print(f"Datos inválidos: {exc}", file=sys.stderr)
        return 1
    except AppError as exc:
        details = "; ".join(f"{e.field}: {e.message}" for e in exc.errors or [])
        print(f"{exc.message}{' — ' + details if details else ''}", file=sys.stderr)
        return 1
    print(f"Superusuario '{data.username}' creado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
