"""Registro de todos los models para que Alembic los detecte con autogenerate.

Al crear un módulo nuevo, importar aquí su `models`.
"""

from app.db.base import Base
from app.modules.attendances import models as attendances_models  # noqa: F401
from app.modules.auth import models as auth_models  # noqa: F401
from app.modules.courses import models as courses_models  # noqa: F401
from app.modules.users import models as users_models  # noqa: F401
__all__ = ["Base"]
