# Arquitectura de `api-core`

`api-core` es la base reutilizable para APIs con FastAPI. Este documento explica
cómo está organizado el código, qué reglas sigue y cómo extenderlo. Para
instalar y ejecutar el proyecto, ver el [README](../README.md).

**Stack**: Python 3.14 · FastAPI 0.165 · Pydantic 2.14 · SQLAlchemy 2.1 (async) ·
Alembic 1.20 · PostgreSQL (asyncpg) · PyJWT · pwdlib (argon2id) · aiosmtplib ·
aioboto3 (opcional).

---

## 1. Principios

1. **Organización por módulos (features).** Cada funcionalidad vive en
   `app/modules/<feature>/` y contiene todo lo suyo: models, schemas, casos de
   uso, repository y rutas.
2. **Capas con dependencias en una sola dirección**, verificadas
   automáticamente con import-linter (`uv run lint-imports`).
3. **Un caso de uso por archivo.** Cada acción es una clase con un único método
   público `execute()`.
4. **Infraestructura intercambiable por configuración.** Almacenamiento (disco o
   S3) y correo (consola o SMTP) se eligen en `.env`, sin tocar código.
5. **Respuestas uniformes.** Todo el API, en éxito y en error, responde con el
   mismo sobre JSON.
6. **Seguro por defecto.** En producción, la aplicación no arranca si la
   configuración es insegura.

---

## 2. Estructura

```
app/
  main.py                  create_app(): middleware, handlers, routers, lifespan
  core/                    Transversal. NO conoce las features.
    config.py              Settings (pydantic-settings) + validación de seguridad
    logging.py             Logging JSON/texto, request_id, redacción de secretos
    middleware.py          X-Request-ID + log de acceso
    security_headers.py    Cabeceras de seguridad (HSTS, nosniff, CSP, no-store)
    codes.py               ResponseCode + mensajes por defecto
    responses.py           ApiResponse[T] y helpers ok / created / paginated
    pagination.py          PageParams, PageMeta, PageDep
    exceptions.py          AppError y subclases + handlers globales
    security.py            argon2id, JWT, tokens opacos
    rate_limit.py          RateLimiter + MemoryRateLimiter, IP real del cliente
    clock.py               utcnow(), as_aware()
    mail/                  Mailer: console | smtp
    storage/               StorageBackend: local | s3
  db/
    base.py                Base declarativa, naming convention, SerialIdMixin, IdMixin (UUIDv7), TimestampMixin
    session.py             Engine, SessionFactory, get_session, SessionDep
    repository.py          BaseRepository[ModelT]
    exceptions.py          UniqueViolationError, ForeignKeyViolationError
    models.py              Registro de models para Alembic
  api/
    router.py              Router /api/v1 que incluye los routers de cada módulo
    health.py              /health y /ready
    deps.py                Reexporta las dependencias comunes para módulos nuevos
  modules/
    users/                 CRUD de usuarios (módulo de ejemplo / plantilla)
    auth/                  Autenticación
migrations/                Alembic (plantilla pyproject_async)
docs/ARCHITECTURE.md       Este documento
```

### Anatomía de un módulo

```
modules/users/
  models.py          Tablas (SQLAlchemy)
  schemas.py         Entrada y salida del API (Pydantic)
  codes.py           Códigos de respuesta propios + mensajes
  exceptions.py      Errores de negocio propios
  repository.py      Consultas a la base de datos
  use_cases/
    _common.py       Lógica compartida entre casos de uso
    list_users.py    class ListUsers   → execute(page)
    get_user.py      class GetUser     → execute(user_id, actor)
    create_user.py   class CreateUser  → execute(data)
    update_user.py   class UpdateUser  → execute(user_id, data, actor)
    delete_user.py   class DeleteUser  → execute(user_id, actor)
    set_avatar.py    class SetAvatar   → execute(user_id, content, actor)
  deps.py            Construye cada caso de uso (sesión → repository → caso de uso)
  router.py          TODAS las rutas del módulo
```

---

## 3. Capas y reglas de dependencia

```mermaid
flowchart TD
    R[router.py<br/>HTTP: recibe, llama, envuelve] --> D[deps.py<br/>cableado]
    D --> U[use_cases/*.py<br/>reglas de negocio]
    U --> RE[repository.py<br/>consultas SQL]
    RE --> M[models.py<br/>tablas]
    R -. usa .-> S[schemas / codes / exceptions]
    U -. usa .-> S
    U --> C[(core: security, storage,<br/>mail, exceptions)]
    RE --> DB[(db: BaseRepository, session)]
```

| Capa | Responsabilidad | Nunca debe |
|---|---|---|
| `router` | Validar entrada (schemas), inyectar dependencias, llamar a `execute()`, envolver en `ApiResponse`, programar tareas en segundo plano | Contener reglas de negocio, consultar la BD, capturar errores para responder |
| `deps` | Construir casos de uso con sus dependencias | Contener lógica |
| `use_cases` | Reglas de negocio y permisos; lanzar `AppError` | Usar `HTTPException`, `JSONResponse` o códigos HTTP; hacer commit (salvo §7.4) |
| `repository` | Consultas SQLAlchemy; `flush` | Hacer commit, conocer `AppError` o HTTP |
| `models` | Definir tablas | Importar capas superiores |

### Contratos verificados (`pyproject.toml` → `[tool.importlinter]`)

| Contrato | Tipo | Qué garantiza |
|---|---|---|
| core y db no dependen de features ni de la capa api | forbidden | `core` y `db` se pueden copiar a otro proyecto tal cual |
| capas dentro de cada módulo | layers | `router → deps → use_cases → repository → models`, nunca al revés |
| casos de uso independientes entre sí (users / auth) | independence | Un caso de uso no importa a otro; lo compartido va en `_common.py` |
| features no importan routers de otras features | forbidden | Los módulos se comunican por casos de uso o repository, no por HTTP |

```powershell
uv run lint-imports
```

---

## 4. Flujo de una petición

```mermaid
sequenceDiagram
    participant C as Cliente
    participant MW as Middleware<br/>(RequestContext, SecurityHeaders, CORS)
    participant R as router
    participant UC as caso de uso
    participant RP as repository
    participant S as get_session

    C->>MW: POST /api/v1/users
    MW->>R: request_id asignado
    R->>S: abre sesión (scope="function")
    R->>UC: execute(data)
    UC->>RP: get_by_username / add
    RP->>RP: flush (savepoint)
    UC-->>R: User
    R-->>S: fin de la función de ruta
    S->>S: COMMIT (antes de responder)
    R-->>C: 201 {code, message, status, data}
    Note over S: Si hubo excepción: ROLLBACK y el handler<br/>global responde con el sobre de error
```

**Transacción por petición.** `get_session` (en `app/db/session.py`) hace commit
al terminar la ruta y rollback si hubo una excepción. Se inyecta con
`Depends(get_session, scope="function")`.

> **Por qué `scope="function"`.** Desde FastAPI 0.121, las dependencias con
> `yield` tienen por defecto `scope="request"`: su código de cierre se ejecuta
> **después** de enviar la respuesta. Con ese valor, un commit fallido llegaría
> al cliente como 200. Con `scope="function"`, el commit ocurre antes de
> responder; está comprobado en la verificación del proyecto.

Las tareas que deben ocurrir **después** del commit se programan con
`BackgroundTasks` desde el router, por ejemplo borrar un archivo del storage o
enviar un correo.

---

## 5. Formato estándar de respuestas

Todas las respuestas JSON usan el mismo sobre:

```json
{
  "code": "SUCCESS_LIST",
  "message": "Registros obtenidos satisfactoriamente",
  "status": 200,
  "data": [ { "id": "…", "username": "juan.perez" } ],
  "meta": { "total": 37, "limit": 20, "offset": 0 }
}
```

```json
{
  "code": "VALIDATION_ERROR",
  "message": "Los datos enviados no son válidos",
  "status": 422,
  "data": null,
  "errors": [ { "field": "email", "message": "value is not a valid email address: …" } ]
}
```

- `code`, `message`, `status` y `data` siempre están presentes.
- `meta` solo aparece en listados paginados y `errors` solo en errores con
  detalle. Se omiten cuando no aplican mediante
  `Field(exclude_if=lambda v: v is None)`, que solo afecta a esos dos campos: los
  `null` legítimos dentro de `data` se conservan.
- `status` repite el código HTTP real.
- `DELETE` responde **200** con `SUCCESS_DELETE` y `data: null`, porque una
  respuesta 204 no puede llevar cuerpo.

### Helpers (`app/core/responses.py`)

```python
return ok(data)                                   # 200, SUCCESS_GET
return ok(data, code=ResponseCode.SUCCESS_UPDATE)
return ok(None, code=AuthCode.AUTH_PASSWORD_RESET_REQUESTED, status=202)
return created(data)                              # 201, SUCCESS_CREATE (con status_code=201 en la ruta)
return paginated(items, total, page)              # 200, SUCCESS_LIST + meta
```

Cada ruta declara `response_model=ApiResponse[<Schema>]` para que `/docs`
muestre el formato real.

### Códigos

- **Genéricos** (`app/core/codes.py`): `SUCCESS`, `SUCCESS_LIST`, `SUCCESS_GET`,
  `SUCCESS_CREATE`, `SUCCESS_UPDATE`, `SUCCESS_DELETE`, `BAD_REQUEST`,
  `UNAUTHORIZED`, `FORBIDDEN`, `NOT_FOUND`, `METHOD_NOT_ALLOWED`, `CONFLICT`,
  `PAYLOAD_TOO_LARGE`, `UNSUPPORTED_MEDIA_TYPE`, `VALIDATION_ERROR`,
  `RATE_LIMITED`, `INTERNAL_ERROR`, `SERVICE_UNAVAILABLE`.
- **Por módulo** (`<modulo>/codes.py`): un `StrEnum` y `register_messages({...})`
  con los mensajes por defecto en español.

**Excepción: Swagger.** El botón *Authorize* de `/docs` exige la respuesta OAuth2
plana (`access_token` en la raíz). Por eso existe `POST /api/v1/auth/docs-token`,
que solo se registra cuando `/docs` está habilitado y no crea refresh tokens.
`/auth/login` siempre usa el sobre.

---

## 6. Capa repository

`app/db/repository.py` define `BaseRepository[ModelT]` con `get`, `list`,
`count`, `add`, `update`, `delete` y `flush`. Cada módulo hereda de él y añade
solo sus consultas:

```python
class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_username(self, username: str) -> User | None:
        return await self.session.scalar(select(User).where(User.username == username))
```

**Reglas**
- Hace `flush`, **nunca** `commit`; la transacción es de `get_session`.
- `flush()` corre dentro de un *savepoint* y traduce `IntegrityError` a
  `UniqueViolationError` o `ForeignKeyViolationError`, que llevan el nombre del
  constraint.
- Devuelve `None` cuando no encuentra algo; convertirlo en "no encontrado" es
  decisión del caso de uso.
- Los nombres de los constraints son predecibles gracias a `NAMING_CONVENTION`
  (`uq_users_username`, `fk_refresh_tokens_user_id_users`, …).
- Hay dos tipos de clave primaria, como mixins de `app/db/base.py`:

  | Mixin | Tipo | Se usa en |
  |---|---|---|
  | `SerialIdMixin` | `SERIAL` (entero autoincremental) | Tablas de negocio cuyo id ven las personas: `users` |
  | `IdMixin` | UUIDv7 (`uuid.uuid7()`, Python 3.14) | Tablas internas (`refresh_tokens`, `password_reset_tokens`) |

  Una FK usa el mismo tipo que la PK a la que apunta: `user_id` es `INTEGER`.
- **Ids secuenciales y permisos.** Un id `SERIAL` se puede adivinar
  (`/users/1`, `/users/2`, …). Por eso toda ruta que reciba un id comprueba
  permisos **antes** de buscar el registro. Así un usuario sin permiso recibe 403
  exista o no el id, y no puede saber cuántos usuarios hay. En el router, el id
  se declara con un tipo acotado (`UserIdPath`, de 1 a 2³¹−1), de modo que un
  valor fuera del rango de `INTEGER` devuelve 422 en vez de un error de la BD.

---

## 7. Manejo de errores y excepciones

### 7.1 Regla general

El caso de uso **lanza** excepciones y **no las convierte en respuestas**. Los
handlers globales (`app/core/exceptions.py`) las traducen al sobre estándar, y
`get_session` hace rollback.

### 7.2 Jerarquía

| Clase (`app/core/exceptions.py`) | HTTP | Código |
|---|---|---|
| `BadRequestError` | 400 | `BAD_REQUEST` |
| `UnauthorizedError` | 401 (+ `WWW-Authenticate: Bearer`) | `UNAUTHORIZED` |
| `ForbiddenError` | 403 | `FORBIDDEN` |
| `NotFoundError` | 404 | `NOT_FOUND` |
| `ConflictError` | 409 | `CONFLICT` |
| `PayloadTooLargeError` | 413 | `PAYLOAD_TOO_LARGE` |
| `BusinessRuleError` | 422 | `VALIDATION_ERROR` |
| `RateLimitedError` | 429 (+ `Retry-After`) | `RATE_LIMITED` |
| `ServiceUnavailableError` | 503 | `SERVICE_UNAVAILABLE` |

Cada módulo define subclases con su propio código en `<modulo>/exceptions.py`:

```python
class UsernameTakenError(ConflictError):
    code = UserCode.USER_USERNAME_TAKEN

raise UsernameTakenError(errors=[ErrorDetail(field="username", message="Ya está en uso")])
```

### 7.3 Errores de base de datos y carreras

La verificación previa (`ensure_username_free`) puede perder una carrera si dos
peticiones registran el mismo username a la vez. El constraint `UNIQUE` es la
garantía real, y el caso de uso traduce la violación:

```python
try:
    return await self.repo.add(user)
except UniqueViolationError as exc:
    raise_unique_violation(exc)   # → UsernameTakenError / EmailTakenError
```

Si ningún caso de uso la traduce, el handler global responde `409 CONFLICT`
como red de seguridad.

### 7.4 Cuándo sí se captura dentro de un caso de uso

1. **Para traducir** un error técnico a uno de negocio, siempre con `raise … from exc`.
2. **Para compensar** efectos fuera de la base de datos. `SetAvatar` sube el
   archivo y, si la actualización en la BD falla, lo borra y relanza el error.
3. **Para conservar el estado de seguridad.** Los contadores de intentos de
   login fallidos y la revocación de tokens por reutilización deben guardarse
   aunque la respuesta sea 401. Por eso esos casos de uso llaman a
   `persist_security_state()`, que hace commit, antes de lanzar el error. Es la
   **única** excepción a la regla "los casos de uso no hacen commit".

**Nunca** se permite `except Exception: pass`, devolver `None` para indicar un
error ni devolver diccionarios de error.

### 7.5 Handlers globales

| Excepción | Respuesta | Log |
|---|---|---|
| `AppError` 4xx | Su `status`, `code`, `message`, `errors` y `headers` | `INFO`, sin stack trace |
| `AppError` 5xx | Igual | `ERROR`, con stack trace |
| `RequestValidationError` | 422 `VALIDATION_ERROR` con `errors[field]` | `INFO` |
| `StarletteHTTPException` | 404, 405, … con el sobre y mensaje en español | — |
| `DatabaseIntegrityError` sin traducir | 409 `CONFLICT` | `WARNING` |
| `Exception` | 500 `INTERNAL_ERROR`, mensaje genérico | `ERROR`, con stack trace y `request_id` |

Los mensajes que recibe el cliente nunca incluyen SQL, rutas internas ni el
texto de la excepción.

---

## 8. Autenticación

### 8.1 Tablas

**`users`**

| Columna | Tipo | Notas |
|---|---|---|
| `id` | SERIAL (INTEGER) | PK autoincremental. Va en el claim `sub` del JWT como texto |
| `username` | VARCHAR(50) | UNIQUE, minúsculas, `[a-z0-9._-]{3,50}`. **Se usa para el login** |
| `email` | VARCHAR(320) | UNIQUE, minúsculas. Contacto y recuperación de contraseña |
| `hashed_password` | VARCHAR(255) | argon2id |
| `first_name`, `last_name` | VARCHAR(100) | |
| `is_active` | BOOLEAN | default `true` |
| `is_superuser` | BOOLEAN | default `false` |
| `token_version` | INTEGER | Se incluye en el JWT (`ver`). Al incrementarlo se invalidan todos los access tokens |
| `failed_login_count`, `locked_until` | INTEGER, TIMESTAMPTZ | Bloqueo progresivo |
| `last_login_at`, `password_changed_at` | TIMESTAMPTZ | Auditoría |
| `avatar_key` | VARCHAR(512) | Clave del archivo en el storage |
| `created_at`, `updated_at` | TIMESTAMPTZ | |

**`refresh_tokens`**: `id` (UUIDv7) · `user_id` (INTEGER, FK, CASCADE) ·
`token_hash` (SHA-256, UNIQUE) · `family_id` · `expires_at` · `used_at` ·
`revoked_at` · `ip` · `user_agent`.

**`password_reset_tokens`**: `id` (UUIDv7) · `user_id` (INTEGER, FK, CASCADE) ·
`token_hash` (UNIQUE) · `expires_at` · `used_at` · `ip`.

En la base de datos **nunca** se guarda un token en claro, solo su SHA-256.

### 8.2 Tokens

| | Access token | Refresh token |
|---|---|---|
| Formato | JWT HS256 (PyJWT) | Opaco: `secrets.token_urlsafe(32)` |
| Vida | 15 min | 7 días; rota en cada uso |
| Servidor | Sin estado | Tabla `refresh_tokens` (hash) |
| Cliente **web** | Cuerpo de la respuesta → memoria de la SPA (no localStorage) | Cookie `httpOnly; SameSite=Strict; Path=/api/v1/auth`, y `Secure` en producción |
| Cliente **móvil** (`X-Client: mobile`) | Cuerpo de la respuesta | Cuerpo de la respuesta → Keychain o Keystore |

**Validación del JWT**
- La lista de algoritmos es fija (`algorithms=[...]`), lo que bloquea `alg=none`
  y la confusión de algoritmos.
- Los claims `exp`, `iat`, `nbf`, `iss`, `aud`, `sub`, `jti`, `type` y `ver` son
  obligatorios.
- Se valida que `type == "access"` y que `ver` coincida con `user.token_version`.
- Se rechaza si el usuario está inactivo.

### 8.3 Rotación del refresh token y detección de robo

```mermaid
sequenceDiagram
    participant A as Cliente legítimo
    participant X as Atacante
    participant API
    A->>API: POST /auth/refresh (RT1)
    API->>API: marca RT1 usado (UPDATE atómico)
    API-->>A: AT nuevo + RT2 (misma familia)
    X->>API: POST /auth/refresh (RT1 robado)
    API->>API: RT1 ya usado ⇒ revoca TODA la familia (commit)
    API-->>X: 401 AUTH_TOKEN_INVALID
    A->>API: POST /auth/refresh (RT2)
    API-->>A: 401 (familia revocada; el usuario vuelve a iniciar sesión)
```

Marcar el token como usado es un `UPDATE … WHERE used_at IS NULL`. Si dos
peticiones usan el mismo token a la vez, solo una gana y la otra se trata como
reutilización.

### 8.4 Contraseñas

- Se almacenan con **argon2id** (`PasswordHash.recommended()`). Al iniciar
  sesión se usa `verify_and_update`, que rehashea si cambian los parámetros.
- **Política** (NIST 800-63B):
  - Entre 12 y 128 caracteres, sin reglas de composición.
  - No puede contener el username ni ser igual al email.
  - No puede empezar ni terminar con espacios.
- **Tiempo constante.** Si el username no existe, la contraseña se verifica
  contra un hash señuelo para que la respuesta tarde lo mismo.
- **Mensaje único.** Usuario inexistente, contraseña incorrecta, cuenta
  inactiva y cuenta bloqueada responden igual: `AUTH_INVALID_CREDENTIALS`.

### 8.5 Fuerza bruta

- **Por cuenta**, guardado en la BD:
  - Tras 5 fallos la cuenta se bloquea 60 s, y cada fallo siguiente duplica el
    tiempo hasta un máximo de 1 h.
  - El contador se reinicia con un login exitoso o un restablecimiento de
    contraseña.
- **Por IP**, en memoria:
  - 10 peticiones por minuto en cada grupo: `auth:login`, `auth:refresh` y
    `auth:password`.
  - Al superarlo responde 429 con `Retry-After`.
- **IP real.** `X-Forwarded-For` solo se tiene en cuenta si la conexión viene de
  una IP listada en `TRUSTED_PROXIES`.
- **Requisito de despliegue.** Debe correr **un solo proceso o worker**. Para
  varias instancias, implementar `RateLimiter` con Redis y cambiar
  `get_rate_limiter()`.

### 8.6 CSRF (solo cliente web)

El refresh token viaja en una cookie, así que `/auth/refresh` y `/auth/logout`
exigen además la protección **double-submit**:
- La cookie `csrf_token` no es `httpOnly`, para que el frontend pueda leerla.
- El frontend la copia en la cabecera `X-CSRF-Token`.
- El servidor compara ambas con `secrets.compare_digest`.

Esto se suma a `SameSite=Strict` y a CORS con orígenes explícitos. Los clientes
móviles no usan cookies y no necesitan esta protección.

### 8.7 Endpoints (`/api/v1/auth`)

| Endpoint | Descripción |
|---|---|
| `POST /login` | Formulario OAuth2 (`username`, `password`). Crea una familia de refresh tokens |
| `POST /refresh` | Rota el refresh token. Web: cookie + `X-CSRF-Token`. Móvil: `{"refresh_token": …}` |
| `POST /logout` | Revoca la familia actual y borra las cookies. Es idempotente |
| `POST /logout-all` | Incrementa `token_version` y revoca todos los refresh tokens |
| `POST /password/change` | Exige la contraseña actual, cierra todas las sesiones y emite tokens nuevos |
| `POST /password/forgot` | Recibe el email y **siempre** responde 202 con el mismo mensaje. El correo se envía en segundo plano |
| `POST /password/reset` | El token sirve una vez y dura 30 min. Cambia la contraseña, cierra todas las sesiones y desbloquea la cuenta |
| `POST /docs-token` | Solo con `/docs` habilitado. Formato OAuth2 plano para Swagger |

### 8.8 Autorización

`CurrentUserDep` y `SuperuserDep` están en `app/modules/auth/deps.py` y se
reexportan en `app/api/deps.py`.

| Acción | Quién |
|---|---|
| `POST /users` (registro) | Público |
| `GET /users/me` | Usuario autenticado |
| `GET/PATCH /users/{id}`, `PUT /users/{id}/avatar` | El propio usuario o un superusuario |
| Cambiar `is_active` / `is_superuser` | Superusuario |
| `GET /users`, `DELETE /users/{id}` | Superusuario (no puede borrarse a sí mismo) |

Cambiar el username, desactivar la cuenta o quitar privilegios incrementa
`token_version`, lo que cierra las sesiones de ese usuario.

### 8.9 Auditoría y logs

Los eventos se registran en el logger `app.audit`: `auth.login_success`,
`auth.login_failed`, `auth.login_blocked`, `auth.account_locked`,
`auth.refresh_reuse_detected`, `auth.logout`, `auth.logout_all`,
`auth.password_changed`, `auth.password_reset_requested` y
`auth.password_reset_completed`. Cada uno incluye `user_id`, la IP y el
`request_id`.

El filtro de logging oculta (`***`) los valores de claves que contengan
`password`, `token`, `authorization`, `cookie` o `secret`. El log de acceso no
incluye la query string.

---

## 9. Almacenamiento de archivos

**Patrón:** una interfaz (`StorageBackend`), varias implementaciones y una
función `get_storage()` que elige la implementación según `STORAGE_BACKEND`.

```python
class StorageBackend(Protocol):
    async def save(self, key: str, data: bytes | AsyncIterable[bytes], content_type: str) -> StoredFile: ...
    async def delete(self, key: str) -> None: ...
    async def exists(self, key: str) -> bool: ...
    async def get_url(self, key: str, expires_in: int = 3600) -> str: ...
    def open(self, key: str) -> AsyncIterator[bytes]: ...
```

| Backend | Detalles |
|---|---|
| `local` | Escribe en `STORAGE_LOCAL_PATH`. Valida la clave y comprueba que la ruta resuelta quede dentro de la carpeta raíz, para evitar *path traversal*. Los archivos se sirven en `/files` |
| `s3` | aioboto3 (`uv sync --extra s3`). `get_url` devuelve una URL prefirmada. Con `S3_ENDPOINT_URL` funciona con MinIO, R2 o Spaces. Las credenciales se toman de la cadena estándar de AWS |

**Uso en una feature** (avatar):
- En la BD se guarda solo la **clave** (`avatar_key`), nunca el archivo.
- El router lee como máximo el tamaño permitido más 1 byte. El caso de uso
  valida el tamaño (413) y el tipo **por sus primeros bytes** (PNG, JPEG o WEBP),
  no por la extensión.
- La clave se genera en el servidor: `users/{id}/avatar/{uuid}.{ext}`.
- El avatar anterior se borra con `BackgroundTasks`, es decir, después del commit.

---

## 10. Correo

El patrón es el mismo que en el almacenamiento: `Mailer` (Protocol) y
`get_mailer()` según `MAIL_BACKEND`.

- **`console`**: imprime el correo. Solo se permite en desarrollo; en producción
  la app no arranca.
- **`smtp`**: usa aiosmtplib. Exige siempre cifrado: TLS implícito
  (`SMTP_USE_TLS=true`, puerto 465) o STARTTLS obligatorio (puerto 587).

Las plantillas están en `app/modules/auth/templates/`. Los valores que se
insertan en la versión HTML se escapan.

---

## 11. Configuración

Toda la configuración está en `app/core/config.py` (`Settings`). Se lee de
variables de entorno y de `.env`; ver `.env.example`, que documenta cada
variable. Las variables vacías (`VAR=`) toman el valor por defecto.

**Validaciones al arrancar:**
- `JWT_SECRET` debe tener al menos 32 bytes.
- `STORAGE_BACKEND=s3` exige `S3_BUCKET`.
- En `ENVIRONMENT=production` la app **no arranca** si:
  - `JWT_SECRET` tiene el valor de ejemplo (`change-me…`),
  - `DEBUG=true`,
  - `MAIL_BACKEND=console`, o
  - `CORS_ORIGINS` contiene `*`.
- En producción, además: `/docs` y `/openapi.json` quedan desactivados, las
  cookies se envían con `Secure`, se activa HSTS y los logs se escriben en JSON.

---

## 12. Observabilidad

- **`X-Request-ID`:** se reutiliza el que envía el cliente si es válido; si no,
  se genera uno. Se devuelve en la respuesta y aparece en cada línea de log.
- **Log de acceso:** método, ruta, estado y duración.
- **`GET /health`:** indica que el proceso está vivo.
- **`GET /ready`:** ejecuta `SELECT 1`; responde 503 con el sobre si la BD no
  responde.

---

## 13. Receta: añadir un módulo

1. Copiar `app/modules/users/` como plantilla en `app/modules/<nuevo>/`.
2. Definir `models.py`, `schemas.py`, `codes.py`, `exceptions.py` y `repository.py`.
3. Por **cada acción**:
   - un archivo `use_cases/<accion>.py` con una clase y su `execute()`;
   - su función y su alias `…Dep` en `deps.py`;
   - su ruta en `router.py`.
4. Registrar el módulo en dos sitios:
   - `app/db/models.py`: `from app.modules.<nuevo> import models`;
   - `app/api/router.py`: `api_router.include_router(<nuevo>.router)`.
5. En `pyproject.toml`:
   - añadir `app.modules.<nuevo>` a `containers` del contrato de capas;
   - crear un contrato `independence` con sus casos de uso.
6. Generar y aplicar la migración:
   ```powershell
   uv run alembic revision --autogenerate -m "crear tabla <nuevo>"
   ```
   ```powershell
   uv run alembic upgrade head
   ```
7. Verificar los contratos: `uv run lint-imports`.

Dependencias comunes disponibles:

```python
from app.api.deps import SessionDep, CurrentUserDep, SuperuserDep, StorageDep, PageDep, SettingsDep
```

---

## 14. Decisiones y límites conocidos

- **Un solo proceso.** El límite por IP vive en memoria. Para escalar
  horizontalmente hay que pasarlo a Redis (§8.5).
- **Archivos huérfanos.** Si la BD confirma pero falla el borrado en segundo
  plano de un archivo anterior, ese archivo queda huérfano. Para limpiarlos se
  puede añadir una tarea periódica.
- **Limpieza de tokens.** `uv run python -m app.modules.auth.cleanup` borra los
  refresh tokens expirados y los tokens de restablecimiento usados o vencidos.
  Debe programarse con cron.
- **HTTPS.** Es responsabilidad del despliegue: TLS en el proxy o en uvicorn.
- **Fuera de alcance por ahora:** Docker, suite de tests automatizados,
  linters de estilo y pre-commit.
