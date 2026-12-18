"""Punto único de importación de las dependencias transversales para módulos nuevos.

    from app.api.deps import SessionDep, CurrentUserDep, SuperuserDep, StorageDep, PageDep
"""

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.pagination import PageDep
from app.core.storage import StorageBackend, get_storage
from app.db.session import SessionDep
from app.modules.auth.deps import CurrentUserDep, SuperuserDep

SettingsDep = Annotated[Settings, Depends(get_settings)]
StorageDep = Annotated[StorageBackend, Depends(get_storage)]

__all__ = ["CurrentUserDep", "PageDep", "SessionDep", "SettingsDep", "StorageDep", "SuperuserDep"]
