"""Todas las rutas de autenticación (/auth/...).

Entrega de tokens según el cliente:
- Web (por defecto): access token en el cuerpo; refresh token en cookie httpOnly
  + cookie csrf_token para la protección double-submit.
- Móvil (cabecera `X-Client: mobile`): access y refresh token en el cuerpo.
"""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from fastapi.security import OAuth2PasswordRequestForm

from app.core.config import get_settings
from app.core.rate_limit import rate_limit
from app.core.responses import ApiResponse, ok
from app.core.security import generate_opaque_token
from app.modules.auth.codes import AuthCode
from app.modules.auth.deps import (
    CSRF_COOKIE,
    REFRESH_COOKIE,
    ChangePasswordDep,
    CurrentUserDep,
    ForgotPasswordDep,
    IsMobileDep,
    LoginDep,
    LogoutAllDep,
    LogoutDep,
    MailerDep,
    RequestInfoDep,
    ResetPasswordDep,
    RotateRefreshDep,
    verify_csrf,
)
from app.modules.auth.schemas import (
    ChangePasswordIn,
    ForgotPasswordIn,
    OAuth2TokenResponse,
    RefreshIn,
    ResetPasswordIn,
    TokenData,
)
from app.modules.auth.use_cases._common import IssuedTokens

router = APIRouter(prefix="/auth", tags=["auth"])
LoginForm = Annotated[OAuth2PasswordRequestForm, Depends()]


# --- Cookies ----------------------------------------------------------------------


def _cookie_path() -> str:
    return f"{get_settings().api_prefix}/auth"


def _set_session_cookies(response: Response, refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=settings.refresh_token_expire_days * 86400,
        path=_cookie_path(),
        httponly=True,
        secure=settings.is_production,
        samesite="strict",
    )
    # Legible por JavaScript (no httpOnly) para que el frontend la copie en X-CSRF-Token.
    response.set_cookie(
        CSRF_COOKIE,
        generate_opaque_token(),
        max_age=settings.refresh_token_expire_days * 86400,
        path="/",
        httponly=False,
        secure=settings.is_production,
        samesite="strict",
    )


def _clear_session_cookies(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(REFRESH_COOKIE, path=_cookie_path(), httponly=True, secure=settings.is_production, samesite="strict")
    response.delete_cookie(CSRF_COOKIE, path="/", secure=settings.is_production, samesite="strict")


def _token_response(tokens: IssuedTokens, response: Response, is_mobile: bool, code: str) -> ApiResponse:
    refresh_in_body: str | None = None
    if tokens.refresh_token:
        if is_mobile:
            refresh_in_body = tokens.refresh_token
        else:
            _set_session_cookies(response, tokens.refresh_token)
    data = TokenData(access_token=tokens.access_token, expires_in=tokens.expires_in, refresh_token=refresh_in_body)
    return ok(data, code=code)


def _read_refresh_token(request: Request, body: RefreshIn | None, is_mobile: bool) -> str | None:
    if is_mobile:
        return body.refresh_token if body else None
    return request.cookies.get(REFRESH_COOKIE)


# --- Rutas --------------------------------------------------------------------------


@router.post("/login", response_model=ApiResponse[TokenData], dependencies=[Depends(rate_limit("auth:login"))])
async def login(form: LoginForm, use_case: LoginDep, info: RequestInfoDep, is_mobile: IsMobileDep, response: Response):
    tokens = await use_case.execute(form.username, form.password, info)
    return _token_response(tokens, response, is_mobile, AuthCode.AUTH_LOGIN_SUCCESS)


@router.post("/refresh", response_model=ApiResponse[TokenData], dependencies=[Depends(rate_limit("auth:refresh")), Depends(verify_csrf)])
async def refresh(
    request: Request,
    use_case: RotateRefreshDep,
    info: RequestInfoDep,
    is_mobile: IsMobileDep,
    response: Response,
    body: RefreshIn | None = None,
):
    tokens = await use_case.execute(_read_refresh_token(request, body, is_mobile), info)
    return _token_response(tokens, response, is_mobile, AuthCode.AUTH_TOKEN_REFRESHED)


@router.post("/logout", response_model=ApiResponse[None], dependencies=[Depends(verify_csrf)])
async def logout(request: Request, use_case: LogoutDep, is_mobile: IsMobileDep, response: Response, body: RefreshIn | None = None):
    await use_case.execute(_read_refresh_token(request, body, is_mobile))
    _clear_session_cookies(response)
    return ok(None, code=AuthCode.AUTH_LOGOUT_SUCCESS)


@router.post("/logout-all", response_model=ApiResponse[None])
async def logout_all(current_user: CurrentUserDep, use_case: LogoutAllDep, response: Response):
    await use_case.execute(current_user)
    _clear_session_cookies(response)
    return ok(None, code=AuthCode.AUTH_LOGOUT_SUCCESS)


@router.post("/password/change", response_model=ApiResponse[TokenData], dependencies=[Depends(rate_limit("auth:password"))])
async def change_password(
    data: ChangePasswordIn,
    current_user: CurrentUserDep,
    use_case: ChangePasswordDep,
    info: RequestInfoDep,
    is_mobile: IsMobileDep,
    response: Response,
):
    tokens = await use_case.execute(current_user, data.current_password, data.new_password, info)
    return _token_response(tokens, response, is_mobile, AuthCode.AUTH_PASSWORD_CHANGED)


@router.post("/password/forgot", status_code=202, response_model=ApiResponse[None], dependencies=[Depends(rate_limit("auth:password"))])
async def forgot_password(
    data: ForgotPasswordIn, use_case: ForgotPasswordDep, info: RequestInfoDep, mailer: MailerDep, background: BackgroundTasks
):
    message = await use_case.execute(data.email, info)
    if message is not None:
        # En segundo plano: el tiempo de respuesta no revela si el email existe,
        # y el correo se envía después del commit del token.
        background.add_task(mailer.send, message)
    return ok(None, code=AuthCode.AUTH_PASSWORD_RESET_REQUESTED, status=202)


@router.post("/password/reset", response_model=ApiResponse[None], dependencies=[Depends(rate_limit("auth:password"))])
async def reset_password(data: ResetPasswordIn, use_case: ResetPasswordDep, info: RequestInfoDep):
    await use_case.execute(data.token, data.new_password, info)
    return ok(None, code=AuthCode.AUTH_PASSWORD_RESET_DONE)


# --- Solo para Swagger UI ------------------------------------------------------------

docs_router = APIRouter(prefix="/auth", tags=["auth"])


@docs_router.post(
    "/docs-token",
    response_model=OAuth2TokenResponse,
    dependencies=[Depends(rate_limit("auth:login"))],
    summary="Token para el botón Authorize de /docs (solo fuera de producción)",
)
async def docs_token(form: LoginForm, use_case: LoginDep, info: RequestInfoDep) -> OAuth2TokenResponse:
    """Devuelve el formato OAuth2 plano que exige Swagger UI. No crea refresh token.
    Solo se registra cuando /docs está habilitado."""
    tokens = await use_case.execute(form.username, form.password, info, with_refresh=False)
    return OAuth2TokenResponse(access_token=tokens.access_token)
