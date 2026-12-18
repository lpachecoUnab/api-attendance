"""Dependencias de autenticación y cableado de los casos de uso de auth."""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer

from app.core.config import get_settings
from app.core.exceptions import ForbiddenError
from app.core.mail import Mailer, get_mailer
from app.core.rate_limit import client_ip
from app.core.security import InvalidAccessTokenError, decode_access_token, tokens_equal
from app.db.session import SessionDep
from app.modules.auth.exceptions import CsrfError, NotAuthenticatedError, TokenInvalidError
from app.modules.auth.repository import PasswordResetTokenRepository, RefreshTokenRepository
from app.modules.auth.use_cases._common import RequestInfo
from app.modules.auth.use_cases.change_password import ChangePassword
from app.modules.auth.use_cases.forgot_password import ForgotPassword
from app.modules.auth.use_cases.login import Login
from app.modules.auth.use_cases.logout import Logout
from app.modules.auth.use_cases.logout_all import LogoutAll
from app.modules.auth.use_cases.refresh_token import RotateRefreshToken
from app.modules.auth.use_cases.reset_password import ResetPassword
from app.modules.users.models import User
from app.modules.users.repository import UserRepository

REFRESH_COOKIE = "refresh_token"
CSRF_COOKIE = "csrf_token"
CSRF_HEADER = "X-CSRF-Token"
CLIENT_HEADER = "X-Client"

# auto_error=False: la ausencia de token se maneja con nuestro propio error
# (sobre estándar + código AUTH_NOT_AUTHENTICATED).
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{get_settings().api_prefix}/auth/docs-token",
    auto_error=False,
)


# --- Usuario autenticado ---------------------------------------------------------


async def get_current_user(token: Annotated[str | None, Depends(oauth2_scheme)], session: SessionDep) -> User:
    if not token:
        raise NotAuthenticatedError()
    try:
        claims = decode_access_token(token)
        user_id = int(claims["sub"])
    except (InvalidAccessTokenError, ValueError) as exc:
        raise TokenInvalidError() from exc

    user = await UserRepository(session).get(user_id)
    # token_version distinto = contraseña cambiada, sesiones cerradas o cuenta modificada.
    if user is None or not user.is_active or claims["ver"] != user.token_version:
        raise TokenInvalidError()
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


async def get_superuser(user: CurrentUserDep) -> User:
    if not user.is_superuser:
        raise ForbiddenError()
    return user


SuperuserDep = Annotated[User, Depends(get_superuser)]


# --- Contexto de la petición ---------------------------------------------------


def get_request_info(request: Request) -> RequestInfo:
    return RequestInfo(ip=client_ip(request), user_agent=request.headers.get("user-agent"))


RequestInfoDep = Annotated[RequestInfo, Depends(get_request_info)]


def is_mobile_client(request: Request) -> bool:
    """Clientes móviles envían `X-Client: mobile` y reciben los tokens en el cuerpo."""
    return request.headers.get(CLIENT_HEADER, "").lower() == "mobile"


IsMobileDep = Annotated[bool, Depends(is_mobile_client)]


def verify_csrf(request: Request) -> None:
    """Double-submit: la cabecera X-CSRF-Token debe coincidir con la cookie csrf_token.
    Solo aplica a clientes web, que envían el refresh token en cookie."""
    if is_mobile_client(request):
        return
    cookie = request.cookies.get(CSRF_COOKIE)
    header = request.headers.get(CSRF_HEADER)
    if not cookie or not header or not tokens_equal(cookie, header):
        raise CsrfError()


# --- Casos de uso ------------------------------------------------------------------


def get_login(session: SessionDep) -> Login:
    return Login(UserRepository(session), RefreshTokenRepository(session))


def get_rotate_refresh(session: SessionDep) -> RotateRefreshToken:
    return RotateRefreshToken(UserRepository(session), RefreshTokenRepository(session))


def get_logout(session: SessionDep) -> Logout:
    return Logout(RefreshTokenRepository(session))


def get_logout_all(session: SessionDep) -> LogoutAll:
    return LogoutAll(UserRepository(session), RefreshTokenRepository(session))


def get_change_password(session: SessionDep) -> ChangePassword:
    return ChangePassword(UserRepository(session), RefreshTokenRepository(session))


def get_forgot_password(session: SessionDep) -> ForgotPassword:
    return ForgotPassword(UserRepository(session), PasswordResetTokenRepository(session))


def get_reset_password(session: SessionDep) -> ResetPassword:
    return ResetPassword(UserRepository(session), PasswordResetTokenRepository(session), RefreshTokenRepository(session))


LoginDep = Annotated[Login, Depends(get_login)]
RotateRefreshDep = Annotated[RotateRefreshToken, Depends(get_rotate_refresh)]
LogoutDep = Annotated[Logout, Depends(get_logout)]
LogoutAllDep = Annotated[LogoutAll, Depends(get_logout_all)]
ChangePasswordDep = Annotated[ChangePassword, Depends(get_change_password)]
ForgotPasswordDep = Annotated[ForgotPassword, Depends(get_forgot_password)]
ResetPasswordDep = Annotated[ResetPassword, Depends(get_reset_password)]
MailerDep = Annotated[Mailer, Depends(get_mailer)]
