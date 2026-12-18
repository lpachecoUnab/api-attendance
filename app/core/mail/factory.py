from functools import lru_cache

from app.core.config import get_settings
from app.core.mail.base import Mailer
from app.core.mail.console import ConsoleMailer
from app.core.mail.smtp import SMTPMailer


@lru_cache
def get_mailer() -> Mailer:
    s = get_settings()
    match s.mail_backend:
        case "console":
            return ConsoleMailer()
        case "smtp":
            return SMTPMailer(
                host=s.smtp_host,
                port=s.smtp_port,
                sender=s.mail_from,
                username=s.smtp_username,
                password=s.smtp_password.get_secret_value() if s.smtp_password else None,
                use_tls=s.smtp_use_tls,
                timeout=s.smtp_timeout,
            )
