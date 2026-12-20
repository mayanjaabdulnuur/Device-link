import logging
import smtplib
from email.message import EmailMessage

from .config import settings

log = logging.getLogger("devicelink")


def smtp_enabled() -> bool:
    return bool(settings.smtp_host and settings.smtp_from)


def send_mail(to: str, subject: str, body: str) -> bool:
    if not smtp_enabled():
        log.warning("SMTP not configured. Mail to %s: %s\n%s", to, subject, body)
        return False
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.smtp_from, to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as s:
            s.starttls()
            if settings.smtp_user:
                s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(msg)
        return True
    except Exception as exc:  # pragma: no cover
        log.error("Could not send mail: %s", exc)
        return False
