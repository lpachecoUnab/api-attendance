import html
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlencode

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.mail import EmailMessageData
from app.core.security import generate_opaque_token, hash_token
from app.modules.auth.models import PasswordResetToken
from app.modules.auth.repository import PasswordResetTokenRepository
from app.modules.auth.use_cases._common import RequestInfo, audit
from app.modules.users.repository import UserRepository

_TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


class ForgotPassword:
    """Genera un token de restablecimiento de un solo uso.

    Devuelve el correo a enviar (o None). El router lo envía en segundo plano y
    responde SIEMPRE lo mismo, exista o no el email, para no revelar cuentas.
    """

    def __init__(self, users: UserRepository, reset_tokens: PasswordResetTokenRepository) -> None:
        self.users = users
        self.reset_tokens = reset_tokens

    async def execute(self, email: str, info: RequestInfo) -> EmailMessageData | None:
        settings = get_settings()
        user = await self.users.get_by_email(email.strip().lower())
        if user is None or not user.is_active:
            audit.info("auth.password_reset_requested", extra={"found": False, "ip": info.ip})
            return None

        now = utcnow()
        await self.reset_tokens.invalidate_for_user(user.id, now)  # solo el último enlace sirve
        token = generate_opaque_token()
        await self.reset_tokens.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(token),
                expires_at=now + timedelta(minutes=settings.password_reset_expire_minutes),
                ip=info.ip,
            )
        )
        audit.info("auth.password_reset_requested", extra={"found": True, "user_id": str(user.id), "ip": info.ip})

        link = f"{settings.frontend_reset_url}?{urlencode({'token': token})}"
        context = {
            "app_name": settings.app_name,
            "first_name": user.first_name,
            "link": link,
            "minutes": settings.password_reset_expire_minutes,
        }
        text = (_TEMPLATES / "reset_password.txt").read_text(encoding="utf-8").format(**context)
        html_body = (_TEMPLATES / "reset_password.html").read_text(encoding="utf-8").format(
            **{k: html.escape(str(v)) for k, v in context.items()}
        )
        return EmailMessageData(to=user.email, subject=f"{settings.app_name}: restablecer contraseña", text=text, html=html_body)
