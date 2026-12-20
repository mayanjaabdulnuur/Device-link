"""Secure initial administrator provisioning.

Option 1: set OWNER_EMAIL and OWNER_PASSWORD as environment variables (Render dashboard).
          The account is created once at startup when no administrator exists.
Option 2: run `python -m backend.app.create_admin` and type the password at the prompt.
"""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import audit, models as m
from .config import settings
from .security import hash_password, validate_password_strength

log = logging.getLogger("devicelink")


def create_admin(db: Session, email: str, password: str, name: str) -> m.Administrator:
    validate_password_strength(password)
    if len(password) < 12:
        raise ValueError("Administrator password must be at least 12 characters long")
    admin = m.Administrator(email=email.strip().lower(), display_name=name, password_hash=hash_password(password))
    db.add(admin)
    audit.log(db, "system", None, "bootstrap", "admin.provisioned", "admin", email, category="security")
    db.commit()
    return admin


def provision_admin(db: Session) -> None:
    if db.scalar(select(m.Administrator.id).limit(1)):
        return
    if not (settings.owner_email and settings.owner_password):
        log.warning("No administrator exists. Set OWNER_EMAIL and OWNER_PASSWORD, or run "
                    "'python -m backend.app.create_admin'.")
        return
    if settings.owner_password == "change-this-long-password-123":
        log.error("OWNER_PASSWORD is still the placeholder from .env.example. Choose your own password.")
        return
    try:
        create_admin(db, settings.owner_email, settings.owner_password, settings.owner_name)
        log.info("Administrator account created for %s", settings.owner_email)
    except ValueError as exc:
        log.error("Could not provision administrator: %s", exc)
