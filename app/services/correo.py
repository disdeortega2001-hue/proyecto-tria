"""Envío de correos del sistema.

Sin `smtp_host` configurado, el mensaje se escribe en el log (desarrollo).
Con SMTP configurado, se envía por el servidor institucional.
"""
import logging
import smtplib
from email.message import EmailMessage

from app.config import settings

log = logging.getLogger("tria.correo")


def enviar(destinatario: str, asunto: str, cuerpo: str) -> None:
    if not settings.smtp_host:
        log.warning("Correo (desarrollo) para %s | %s\n%s", destinatario, asunto, cuerpo)
        return

    mensaje = EmailMessage()
    mensaje["From"] = settings.smtp_remitente
    mensaje["To"] = destinatario
    mensaje["Subject"] = asunto
    mensaje.set_content(cuerpo)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_puerto) as servidor:
        servidor.starttls()
        if settings.smtp_usuario:
            servidor.login(settings.smtp_usuario, settings.smtp_clave or "")
        servidor.send_message(mensaje)
