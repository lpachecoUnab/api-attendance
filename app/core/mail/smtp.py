"""Mailer SMTP con aiosmtplib. Siempre cifra: TLS implícito o STARTTLS obligatorio."""

from email.message import EmailMessage

import aiosmtplib

from app.core.mail.base import EmailMessageData


class SMTPMailer:
    def __init__(
        self,
        *,
        host: str,
        port: int,
        sender: str,
        username: str | None,
        password: str | None,
        use_tls: bool,
        timeout: int,
    ) -> None:
        self.host = host
        self.port = port
        self.sender = sender
        self.username = username
        self.password = password
        self.use_tls = use_tls
        self.timeout = timeout

    async def send(self, message: EmailMessageData) -> None:
        email = EmailMessage()
        email["From"] = self.sender
        email["To"] = message.to
        email["Subject"] = message.subject
        email.set_content(message.text)
        if message.html:
            email.add_alternative(message.html, subtype="html")

        await aiosmtplib.send(
            email,
            hostname=self.host,
            port=self.port,
            username=self.username,
            password=self.password,
            use_tls=self.use_tls,
            # Con TLS implícito no se usa STARTTLS; en otro caso se exige (True) y
            # falla si el servidor no lo ofrece, en lugar de enviar en claro.
            start_tls=False if self.use_tls else True,
            timeout=self.timeout,
        )
