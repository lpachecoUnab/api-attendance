# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Cómo trabajar conmigo 
- Responde siempre en español.
- Antes de escribir código, explica tu plan en máximo 5 pasos y espera mi aprobación.
- Haz cambios pequeños: un archivo a la vez.
- Comenta cada bloque nuevo: qué hace y por qué.
- Al terminar, resume qué cambiaste y hazme 2 preguntas para comprobar que entendí.
- Si generaste nuevos endpoint. Muestra su documentación incluyendo la estructura del schema

## Descripción general

API de asistencia construida sobre `api-core`, una base reutilizable para FastAPI (Python 3.14, SQLAlchemy 2 async + asyncpg, Alembic, PostgreSQL, JWT con refresh tokens rotativos). La referencia completa de la arquitectura está en `docs/ARCHITECTURE.md`; leer la sección correspondiente antes de hacer cambios estructurales. La documentación, los docstrings, los comentarios y los mensajes al usuario están en **español**; mantener esa convención.

## Comandos

Todo se ejecuta con `uv` (PowerShell en Windows):

```powershell
uv sync                                   # instalar dependencias (añadir --extra s3 para almacenamiento en S3)
uv run fastapi dev                        # servidor de desarrollo, entrypoint app.main:app, docs en /docs
uv run alembic revision --autogenerate -m "mensaje"
uv run alembic upgrade head
uv run alembic check                      # diferencias entre models y BD
uv run lint-imports                       # contratos de arquitectura (el único paso de "lint")
uv run python -m app.modules.users.create_superuser --username admin --email a@b.c --first-name A --last-name B
uv run python -m app.modules.auth.cleanup # borrar tokens expirados (cron)
```

No hay suite de tests automatizados, linter de estilo ni pre-commit (fuera de alcance según ARCHITECTURE §14). `.env` necesita como mínimo `DATABASE_URL` y `JWT_SECRET` (≥32 bytes); ver `.env.example`. En producción se debe ejecutar con `--workers 1` (el rate limiter vive en memoria), y `Settings` impide arrancar con una configuración de producción insegura.

## Arquitectura

**Módulos por feature** en `app/modules/<feature>/` (`users`, `auth`, `courses`). `users` es la plantilla para módulos nuevos. Cada módulo tiene `models.py`, `schemas.py`, `codes.py`, `exceptions.py`, `repository.py`, `use_cases/` (una clase por archivo, con un único método público `execute()`), `deps.py` (cableado sesión → repository → caso de uso, que expone alias `…Dep` con `Annotated`) y un único `router.py`.

**Las capas las verifica import-linter** (`[tool.importlinter]` en `pyproject.toml`):
- `router → deps → use_cases → repository → models`, nunca hacia arriba.
- `app.core` y `app.db` no deben importar `app.modules` ni `app.api` (excepción: `app/db/models.py`, el registro de models para Alembic).
- Los casos de uso de un módulo no deben importarse entre sí; la lógica compartida va en `use_cases/_common.py`.
- Los módulos no deben importar los routers de otros módulos.

**Responsabilidades por capa:**
- Los routers validan la entrada, llaman a `execute()`, envuelven el resultado con `ok()` / `created()` / `paginated()` de `app/core/responses.py`, declaran `response_model=ApiResponse[Schema]` y programan el trabajo posterior al commit (borrar archivos, enviar correos) con `BackgroundTasks`. Sin lógica de negocio, sin acceso a la BD y sin capturar errores para construir respuestas.
- Los casos de uso contienen las reglas de negocio y los permisos, y lanzan subclases de `AppError` (`app/core/exceptions.py`; las subclases propias de cada módulo van en `<modulo>/exceptions.py`, con códigos de `<modulo>/codes.py`). Nunca `HTTPException` ni códigos HTTP. No hacen commit; la única excepción es `persist_security_state()` en auth (contadores de login fallido, revocación por reutilización de tokens).
- Los repositories heredan de `BaseRepository[Model]` (`app/db/repository.py`), solo hacen `flush` (dentro de un savepoint, que traduce `IntegrityError` a `UniqueViolationError`/`ForeignKeyViolationError`) y devuelven `None` cuando no encuentran algo.

**Transacciones:** una por petición. `get_session` (`app/db/session.py`) se inyecta con `Depends(..., scope="function")` para que el commit ocurra *antes* de enviar la respuesta; si hay una excepción, hace rollback. No cambiar ese scope.

**Sobre de respuesta:** toda respuesta, de éxito o de error, es `{code, message, status, data, meta?, errors?}`. Los handlers globales traducen las excepciones a este sobre. `DELETE` responde 200 con `SUCCESS_DELETE`. La única ruta sin sobre es `/auth/docs-token`, para el botón Authorize de Swagger.

**IDs:** `SerialIdMixin` (entero) para tablas de negocio cuyo id ven las personas, `IdMixin` (UUIDv7) para tablas internas; las FK usan el mismo tipo que la PK. Las rutas que reciben un id serial deben comprobar permisos *antes* de cargar el registro y usar un tipo de path acotado (como `UserIdPath`), para que un entero fuera de rango devuelva 422.

**Dependencias de auth:** `CurrentUserDep` / `SuperuserDep` están en `app/modules/auth/deps.py`; las dependencias comunes se reexportan en `app/api/deps.py`.

**Infraestructura intercambiable** desde `.env`: almacenamiento `local` (servido en `/files`) o `s3`; correo `console` o `smtp`.

## Añadir un módulo (ARCHITECTURE §13)

1. Copiar la estructura de `app/modules/users/`.
2. Registrar los models en `app/db/models.py` y el router en `app/api/router.py` (`build_api_router`).
3. En `pyproject.toml`, añadir el módulo a `containers` del contrato de capas y crear un contrato `independence` con sus casos de uso.
4. Generar y aplicar la migración, y luego ejecutar `uv run lint-imports`.

## Tablas heredadas de la BD

`courses_assigned` (módulo `courses`) y `attendances` y `units` (módulo `attendances`) se crearon en la BD fuera de Alembic; la migración `0001` no las crea. Sus models declaran los nombres reales de PK y FK (`cursos_assigned_pkey`, `fk_attendances_user_id`, …) en vez de los de la naming convention, para que `alembic check` no detecte diferencias falsas. Los cambios posteriores sí van por migraciones (p. ej. las columnas GPS de `attendances` y la geocerca de `units`).

## Asistencia

`POST /api/v1/attendances`: el docente escanea el QR de la sede (`unit_code`) y la app envía la posición GPS. La asistencia es a la sede, no a un curso, y se permiten varias marcas al día. `MarkAttendance` valida en orden: la sede existe, tiene geocerca (`latitude`/`longitude`/`radius_m`), `accuracy` ≤ `ATTENDANCE_MAX_ACCURACY_M`. La distancia al centro (haversine) no rechaza la marca: se guarda en `distance_m` y `in_range` indica si quedó dentro del radio (código de respuesta `ATTENDANCE_REGISTERED` o `ATTENDANCE_REGISTERED_OUT_OF_RANGE`). `GET /api/v1/attendances/me` lista las marcas del usuario del token (paginado, más recientes primero; filtros `date_from`/`date_to`/`in_range`). `clock_in` se guarda como hora local naive de `APP_TIMEZONE` (`America/Bogota`, requiere `tzdata`) con `app.core.clock.local_now`.

Si Windows bloquea un `.exe` de `.venv\Scripts` ("Control de aplicaciones"), ejecutar el módulo: `uv run python -m alembic ...`.
