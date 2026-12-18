from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints


def _lower(value: str) -> str:
    return value.lower()


Username = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=3, max_length=50),
    AfterValidator(_lower),
    StringConstraints(pattern=r"^[a-z0-9._-]{3,50}$"),
]
Email = Annotated[EmailStr, Field(max_length=320), AfterValidator(_lower)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
# La política completa (longitud configurable, no contener el username, etc.)
# se valida en el caso de uso; aquí solo se acota el tamaño de entrada.
Password = Annotated[str, Field(min_length=1, max_length=128)]


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username
    email: Email
    first_name: Name
    last_name: Name
    password: Password


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username | None = None
    email: Email | None = None
    first_name: Name | None = None
    last_name: Name | None = None
    is_active: bool | None = None
    is_superuser: bool | None = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    first_name: str
    last_name: str
    is_active: bool
    is_superuser: bool
    avatar_url: str | None = None
    created_at: datetime
