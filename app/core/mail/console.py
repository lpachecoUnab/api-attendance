"""Mailer de desarrollo: imprime el correo en consola. Prohibido en producción
(lo impide la validación de `Settings`)."""

import sys

from app.core.mail.base import EmailMessageData


class ConsoleMailer:
    async def send(self, message: EmailMessageData) -> None:
        # Se escribe directo a stdout (no al logger) para que el filtro de
        # redacción no oculte el enlace que el desarrollador necesita probar.
        sys.stdout.write(
            "\n----- EMAIL (console) -----\n"
            f"To: {message.to}\nSubject: {message.subject}\n\n{message.text}\n"
            "---------------------------\n"
        )
        sys.stdout.flush()
