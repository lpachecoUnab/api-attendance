from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.users.schemas import Email


class TokenData(BaseModel):
    """`data` de /login, /refresh y /password/change.

    `refresh_token` solo viaja en el cuerpo para clientes móviles; los clientes
    web lo reciben en una cookie httpOnly.
    """

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    refresh_token: str | None = None


class OAuth2TokenResponse(BaseModel):
    """Formato OAuth2 plano, solo para el botón Authorize de Swagger (/docs-token)."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"


class RefreshIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    refresh_token: str | None = Field(default=None, max_length=256)


class ChangePasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


class ForgotPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Email


class ResetPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=1, max_length=128)
