# api-core

Base reutilizable para APIs con **FastAPI**. Incluye arquitectura por módulos,
casos de uso, SQLAlchemy async con Alembic, autenticación JWT con refresh tokens
rotativos, formato de respuesta uniforme, almacenamiento de archivos
intercambiable (disco o S3) y observabilidad básica.

La arquitectura completa (capas, reglas, manejo de errores y seguridad) está en
**[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

## Requisitos

- Python 3.14 y [uv](https://docs.astral.sh/uv/)
- PostgreSQL 14 o superior

## Puesta en marcha

1. Instalar las dependencias. Para usar S3, añadir `--extra s3`.
   ```powershell
   uv sync
   ```
2. Crear la configuración local y editarla. Como mínimo hay que definir
   `DATABASE_URL` y `JWT_SECRET`.
   ```powershell
   Copy-Item .env.example .env
   ```
   Para generar `JWT_SECRET`:
   ```powershell
   uv run python -c "import secrets; print(secrets.token_hex(32))"
   ```
3. Crear la base de datos en PostgreSQL y aplicar las migraciones.
   ```powershell
   uv run alembic upgrade head
   ```
4. Crear el primer superusuario. La contraseña se pide por consola.
   ```powershell
   uv run python -m app.modules.users.create_superuser --username admin --email admin@example.com --first-name Admin --last-name Sistema
   ```
5. Ejecutar el servidor en modo desarrollo.
   ```powershell
   uv run fastapi dev
   ```
   La documentación interactiva queda en http://localhost:8000/docs. El botón
   **Authorize** pide username y contraseña.

En producción se arranca con un solo worker: el límite de intentos por IP vive
en memoria.

```powershell
uv run fastapi run --workers 1
```

## Comandos útiles

| Comando | Para qué |
|---|---|
| `uv run fastapi dev` | Servidor de desarrollo con recarga |
| `uv run alembic revision --autogenerate -m "mensaje"` | Generar una migración a partir de los models |
| `uv run alembic upgrade head` | Aplicar las migraciones |
| `uv run alembic check` | Comprobar que los models y la BD coinciden |
| `uv run lint-imports` | Verificar los contratos de arquitectura |
| `uv run python -m app.modules.auth.cleanup` | Borrar tokens expirados (programar con cron) |

## Estructura

```
app/
  core/        Infraestructura transversal: config, errores, respuestas, seguridad, mail, storage
  db/          Base declarativa, sesión, BaseRepository
  api/         Router /api/v1, health checks, dependencias comunes
  modules/
    users/     CRUD de usuarios (plantilla para módulos nuevos)
    auth/      Login, refresh, logout y contraseñas
migrations/    Alembic
docs/          Documentación de arquitectura
```

Cada módulo sigue el mismo esquema:
- `models.py`, `schemas.py`, `codes.py`, `exceptions.py` y `repository.py`;
- `use_cases/`, con **un archivo por acción**;
- `deps.py`, con el cableado de dependencias;
- un único `router.py` con todas las rutas.

## Formato de respuesta

```json
{
  "code": "SUCCESS_LIST",
  "message": "Registros obtenidos satisfactoriamente",
  "status": 200,
  "data": [],
  "meta": { "total": 0, "limit": 20, "offset": 0 }
}
```

Los errores usan el mismo formato, con `data: null` y, cuando corresponde, una
lista `errors` con `field` y `message`.

## Endpoints incluidos

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/health`, `/ready` | Público |
| POST | `/api/v1/auth/login` | Público (formulario: `username`, `password`) |
| POST | `/api/v1/auth/refresh` | Cookie + `X-CSRF-Token` (web) o body (móvil, `X-Client: mobile`) |
| POST | `/api/v1/auth/logout`, `/logout-all` | Autenticado |
| POST | `/api/v1/auth/password/change` | Autenticado |
| POST | `/api/v1/auth/password/forgot`, `/password/reset` | Público |
| POST | `/api/v1/users` | Público (registro) |
| GET | `/api/v1/users/me` | Autenticado |
| GET / PATCH | `/api/v1/users/{id}` | El propio usuario o un superusuario |
| PUT | `/api/v1/users/{id}/avatar` | El propio usuario o un superusuario |
| GET | `/api/v1/users` | Superusuario |
| DELETE | `/api/v1/users/{id}` | Superusuario |
## Añadir un módulo

Los pasos están en [docs/ARCHITECTURE.md §13](docs/ARCHITECTURE.md#13-receta-añadir-un-módulo).

## Despliegue

- **HTTPS obligatorio:** TLS en el proxy inverso o en uvicorn.
- **Variables en producción:**
  - `ENVIRONMENT=production`;
  - `JWT_SECRET` propio;
  - `MAIL_BACKEND=smtp`;
  - `CORS_ORIGINS` con orígenes explícitos;
  - `TRUSTED_PROXIES` si hay un proxy delante.

  La aplicación no arranca si la configuración es insegura.
- **Un solo worker:** ver §8.5 de la arquitectura para escalar con Redis.
