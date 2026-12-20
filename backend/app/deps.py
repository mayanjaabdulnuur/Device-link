"""Authentication dependencies for parents, administrators and devices."""
from typing import Optional

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .database import get_db
from .policies import has_accepted_current
from .security import hash_token

USER_COOKIE = "dl_session"
ADMIN_COOKIE = "dl_owner"
POLICY_REQUIRED = "policy_acceptance_required"
_SAFE = {"GET", "HEAD", "OPTIONS"}


def check_csrf(request: Request) -> None:
    """Cookie-authenticated state changes must carry a custom header, which
    cross-site forms cannot send."""
    if request.method not in _SAFE and request.headers.get("x-requested-with") != "DeviceLink":
        raise HTTPException(403, "Request blocked (missing security header).")


def _session_subject(request: Request, db: Session, cookie: str, subject_type: str):
    token = request.cookies.get(cookie)
    if not token:
        return None, None
    s = db.scalar(select(m.AuthSession).where(
        m.AuthSession.token_hash == hash_token(token), m.AuthSession.subject_type == subject_type))
    if not s or s.revoked or s.expires_at <= m.utcnow():
        return None, None
    model = m.User if subject_type == "user" else m.Administrator
    subject = db.get(model, s.subject_id)
    if not subject or not subject.is_active:
        return None, None
    return subject, s


def optional_user(request: Request, db: Session) -> Optional[m.User]:
    return _session_subject(request, db, USER_COOKIE, "user")[0]


def current_user_unchecked(request: Request, db: Session = Depends(get_db)) -> m.User:
    """Logged-in parent, WITHOUT the policy check. Only for endpoints a user must reach in order to
    accept the policies, log out or delete the account."""
    user, _ = _session_subject(request, db, USER_COOKIE, "user")
    if not user:
        raise HTTPException(401, "Please log in to continue.")
    check_csrf(request)
    return user


def current_user(db: Session = Depends(get_db), user: m.User = Depends(current_user_unchecked)) -> m.User:
    """Logged-in parent who has accepted the current Terms and Privacy Policy."""
    if not has_accepted_current(db, user.id):
        raise HTTPException(403, POLICY_REQUIRED)
    return user


def current_user_session(request: Request, db: Session = Depends(get_db)):
    user, session = _session_subject(request, db, USER_COOKIE, "user")
    if not user:
        raise HTTPException(401, "Please log in to continue.")
    check_csrf(request)
    return user, session


def current_admin(request: Request, db: Session = Depends(get_db)) -> m.Administrator:
    admin, _ = _session_subject(request, db, ADMIN_COOKIE, "admin")
    if not admin:
        raise HTTPException(401, "Administrator login required.")
    check_csrf(request)
    return admin


def current_admin_session(request: Request, db: Session = Depends(get_db)):
    admin, session = _session_subject(request, db, ADMIN_COOKIE, "admin")
    if not admin:
        raise HTTPException(401, "Administrator login required.")
    check_csrf(request)
    return admin, session


def owned_device(db: Session, user: m.User, code: str):
    """Returns (device, ownership) if the device belongs to this parent, else 404."""
    row = db.execute(
        select(m.Device, m.DeviceOwnership).join(m.DeviceOwnership, m.DeviceOwnership.device_id == m.Device.id)
        .where(m.Device.device_code == code.upper(), m.DeviceOwnership.user_id == user.id)).first()
    if not row:
        raise HTTPException(404, "Device not found.")
    return row[0], row[1]


def _bearer(request: Request) -> str:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise HTTPException(401, "Device token required.")
    return header[7:].strip()


def device_from_token(db: Session, token: str) -> m.Device:
    device = db.scalar(select(m.Device).where(m.Device.token_hash == hash_token(token)))
    if not device:
        raise HTTPException(401, "Invalid device token.")
    return device


def current_device_any(request: Request, db: Session = Depends(get_db)) -> m.Device:
    return device_from_token(db, _bearer(request))


def current_device(request: Request, db: Session = Depends(get_db)) -> m.Device:
    """Active devices only. Pending/suspended devices get a clear machine-readable error."""
    device = device_from_token(db, _bearer(request))
    if device.status == "pending":
        raise HTTPException(403, "device_pending_approval")
    if device.status == "suspended":
        raise HTTPException(403, "device_suspended")
    return device
