import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, models as m, schemas
from ..config import settings
from ..database import get_db
from ..deps import (ADMIN_COOKIE, USER_COOKIE, current_admin_session, current_user, current_user_session,
                    current_user_unchecked)
from ..policies import current_policies, has_accepted_current, latest_acceptance, record_acceptance
from ..mailer import send_mail, smtp_enabled
from ..security import (burn_password_check, client_ip, hash_password, hash_token, limiter, new_token,
                        verify_password)
from ..services import all_settings, base_url, delete_user_account, iso, revoke_sessions
from ..ws import drop_device

router = APIRouter(prefix="/api", tags=["auth"])
log = logging.getLogger("devicelink")

MAX_FAILS = 5


def user_dict(u: m.User) -> dict:
    return {"id": u.id, "full_name": u.full_name, "email": u.email, "account_type": u.account_type,
            "created_at": iso(u.created_at), "last_login_at": iso(u.last_login_at)}


def _start_session(db: Session, request: Request, response: Response, subject_type: str, subject_id: int,
                   cookie: str, hours: int, persistent: bool) -> None:
    token = new_token()
    db.add(m.AuthSession(
        token_hash=hash_token(token), subject_type=subject_type, subject_id=subject_id,
        expires_at=m.utcnow() + timedelta(hours=hours), ip=client_ip(request),
        user_agent=(request.headers.get("user-agent") or "")[:255]))
    response.set_cookie(cookie, token, max_age=hours * 3600 if persistent else None, httponly=True,
                        secure=settings.cookie_secure, samesite="lax", path="/")


def _check_lock(subject) -> None:
    if subject.locked_until and subject.locked_until > m.utcnow():
        mins = int((subject.locked_until - m.utcnow()).total_seconds() // 60) + 1
        raise HTTPException(423, f"Too many failed attempts. Try again in {mins} minutes.")


def _register_failure(db: Session, subject, who: str, request: Request, lock_minutes: int) -> None:
    subject.failed_logins = (subject.failed_logins or 0) + 1
    if subject.failed_logins >= MAX_FAILS:
        subject.locked_until = m.utcnow() + timedelta(minutes=lock_minutes)
        subject.failed_logins = 0
    audit.log(db, who, subject.id, subject.email, f"{who}.login_failed", ip=client_ip(request), category="security")
    db.commit()


# ------------------------------------------------------------------ parents
@router.post("/auth/register")
def register(body: schemas.RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = client_ip(request)
    limiter.hit(f"register:{ip}", 5, 3600)
    if all_settings(db)["allow_registration"] != "true":
        raise HTTPException(403, "Registration is currently closed.")
    if db.scalar(select(m.User.id).where(m.User.email == body.email)):
        raise HTTPException(409, "An account with this email already exists.")
    user = m.User(full_name=body.full_name, email=body.email, account_type=body.account_type,
                  password_hash=hash_password(body.password), last_login_at=m.utcnow())
    cur = current_policies(db)
    if not cur["terms"] or not cur["privacy"]:
        raise HTTPException(503, "The Terms of Service and Privacy Policy are not available yet. Please try again shortly.")
    if (body.terms_version and body.terms_version != cur["terms"].version) or \
            (body.privacy_version and body.privacy_version != cur["privacy"].version):
        raise HTTPException(409, "The Terms or Privacy Policy were updated while you were reading. Reload the page and review the new versions.")
    db.add(user)
    db.flush()
    rec = record_acceptance(db, user, ip, request.headers.get("user-agent"))
    audit.log(db, "user", user.id, user.email, "user.registered", "user", user.id,
              detail={"terms": rec.terms_version, "privacy": rec.privacy_version}, ip=ip)
    _start_session(db, request, response, "user", user.id, USER_COOKIE, settings.short_session_hours, False)
    db.commit()
    return {"user": user_dict(user)}


@router.post("/auth/login")
def login(body: schemas.LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = client_ip(request)
    limiter.hit(f"login:ip:{ip}", 20, 300)
    limiter.hit(f"login:acct:{body.email}", 8, 300)
    user = db.scalar(select(m.User).where(m.User.email == body.email))
    if not user:
        burn_password_check(body.password)
        audit.log(db, "user", None, body.email, "user.login_unknown", ip=ip, category="security")
        db.commit()
        raise HTTPException(401, "Incorrect email or password.")
    _check_lock(user)
    if not verify_password(body.password, user.password_hash):
        _register_failure(db, user, "user", request, 15)
        raise HTTPException(401, "Incorrect email or password.")
    if not user.is_active:
        raise HTTPException(403, "This account has been suspended. Contact the platform administrator.")
    user.failed_logins, user.locked_until, user.last_login_at = 0, None, m.utcnow()
    hours = settings.session_hours if body.remember else settings.short_session_hours
    _start_session(db, request, response, "user", user.id, USER_COOKIE, hours, body.remember)
    audit.log(db, "user", user.id, user.email, "user.login", ip=ip)
    db.commit()
    return {"user": user_dict(user)}


@router.post("/auth/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db),
           ctx=Depends(current_user_session)):
    user, session = ctx
    session.revoked = True
    audit.log(db, "user", user.id, user.email, "user.logout", ip=client_ip(request))
    db.commit()
    response.delete_cookie(USER_COOKIE, path="/")
    return {"ok": True}


@router.get("/auth/me")
def me(db: Session = Depends(get_db), user: m.User = Depends(current_user_unchecked)):
    acc = latest_acceptance(db, user.id)
    return {"user": user_dict(user), "policy_accepted": has_accepted_current(db, user.id),
            "acceptance": {"terms_version": acc.terms_version, "privacy_version": acc.privacy_version,
                           "accepted_at": iso(acc.accepted_at)} if acc else None}


@router.post("/auth/accept-policies")
def accept_policies(body: schemas.AcceptPoliciesIn, request: Request, db: Session = Depends(get_db),
                    user: m.User = Depends(current_user_unchecked)):
    """Appends an acceptance of the current versions. Nothing here edits or deletes earlier records."""
    limiter.hit(f"accept:{user.id}", 20, 600)
    cur = current_policies(db)
    if not cur["terms"] or not cur["privacy"]:
        raise HTTPException(503, "The policies are not available yet.")
    if (body.terms_version and body.terms_version != cur["terms"].version) or \
            (body.privacy_version and body.privacy_version != cur["privacy"].version):
        raise HTTPException(409, "The documents were updated while you were reading. Reload the page and review the new versions.")
    if has_accepted_current(db, user.id):
        return {"accepted": True, "already": True}
    rec = record_acceptance(db, user, client_ip(request), request.headers.get("user-agent"))
    audit.log(db, "user", user.id, user.email, "user.policies_accepted", "user", user.id,
              detail={"terms": rec.terms_version, "privacy": rec.privacy_version}, ip=client_ip(request))
    db.commit()
    return {"accepted": True, "already": False}


@router.post("/auth/delete-account")
def delete_account(body: schemas.DeleteAccountIn, request: Request, response: Response, db: Session = Depends(get_db),
                   user: m.User = Depends(current_user_unchecked)):
    limiter.hit(f"delacct:{user.id}", 5, 600)
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(400, "Your password is incorrect.")
    email, uid = user.email, user.id
    dropped = delete_user_account(db, user)
    audit.log(db, "user", uid, email, "user.account_deleted", "user", uid, ip=client_ip(request), category="security")
    db.commit()
    for dev_id in dropped:
        drop_device(dev_id, "removed")
    response.delete_cookie(USER_COOKIE, path="/")
    return {"ok": True}


@router.patch("/auth/me")
def update_me(body: schemas.ProfileIn, db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    user.full_name = " ".join(body.full_name.split())
    db.commit()
    return {"user": user_dict(user)}


@router.post("/auth/change-password")
def change_password(body: schemas.ChangePasswordIn, request: Request, db: Session = Depends(get_db),
                    ctx=Depends(current_user_session)):
    user, session = ctx
    limiter.hit(f"chpw:{user.id}", 5, 600)
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Your current password is incorrect.")
    user.password_hash = hash_password(body.new_password)
    for s in db.scalars(select(m.AuthSession).where(
            m.AuthSession.subject_type == "user", m.AuthSession.subject_id == user.id,
            m.AuthSession.revoked.is_(False), m.AuthSession.id != session.id)):
        s.revoked = True
    audit.log(db, "user", user.id, user.email, "user.password_changed", ip=client_ip(request), category="security")
    db.commit()
    return {"ok": True}


@router.post("/auth/forgot-password")
def forgot_password(body: schemas.ForgotIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    limiter.hit(f"forgot:{ip}", 5, 3600)
    result = {"message": "If an account exists for that email, a reset link has been sent."}
    user = db.scalar(select(m.User).where(m.User.email == body.email, m.User.is_active.is_(True)))
    if not user:
        return result
    token = new_token()
    db.add(m.PasswordReset(user_id=user.id, token_hash=hash_token(token),
                           expires_at=m.utcnow() + timedelta(hours=1)))
    audit.log(db, "user", user.id, user.email, "user.password_reset_requested", ip=ip, category="security")
    db.commit()
    link = f"{base_url(request)}/reset-password?token={token}"
    sent = send_mail(user.email, "Reset your DEVICE LINK password",
                     f"Hello {user.full_name},\n\nUse this link within one hour to choose a new password:\n{link}\n\n"
                     "If you did not ask for this, you can ignore this message.")
    if not sent and not smtp_enabled() and not settings.is_production:
        result["dev_reset_link"] = link  # local testing only (no SMTP configured)
    return result


@router.post("/auth/reset-password")
def reset_password(body: schemas.ResetIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    limiter.hit(f"reset:{ip}", 10, 3600)
    row = db.scalar(select(m.PasswordReset).where(m.PasswordReset.token_hash == hash_token(body.token)))
    if not row or row.used_at or row.expires_at <= m.utcnow():
        raise HTTPException(400, "This reset link is invalid or has expired. Request a new one.")
    user = db.get(m.User, row.user_id)
    user.password_hash = hash_password(body.password)
    user.failed_logins, user.locked_until = 0, None
    row.used_at = m.utcnow()
    revoke_sessions(db, "user", user.id)
    audit.log(db, "user", user.id, user.email, "user.password_reset", ip=ip, category="security")
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------ administrators
def admin_dict(a: m.Administrator) -> dict:
    return {"id": a.id, "display_name": a.display_name, "email": a.email, "last_login_at": iso(a.last_login_at)}


@router.post("/owner/login")
def owner_login(body: schemas.LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = client_ip(request)
    limiter.hit(f"owner:ip:{ip}", 10, 600)
    limiter.hit(f"owner:acct:{body.email}", 5, 600)
    admin = db.scalar(select(m.Administrator).where(m.Administrator.email == body.email))
    if not admin:
        burn_password_check(body.password)
        audit.log(db, "admin", None, body.email, "admin.login_unknown", ip=ip, category="security")
        db.commit()
        raise HTTPException(401, "Incorrect email or password.")
    _check_lock(admin)
    if not verify_password(body.password, admin.password_hash):
        _register_failure(db, admin, "admin", request, 30)
        raise HTTPException(401, "Incorrect email or password.")
    if not admin.is_active:
        raise HTTPException(403, "This administrator account is disabled.")
    admin.failed_logins, admin.locked_until, admin.last_login_at = 0, None, m.utcnow()
    _start_session(db, request, response, "admin", admin.id, ADMIN_COOKIE, settings.admin_session_hours, False)
    audit.log(db, "admin", admin.id, admin.email, "admin.login", ip=ip, category="security")
    db.commit()
    return {"admin": admin_dict(admin)}


@router.post("/owner/logout")
def owner_logout(request: Request, response: Response, db: Session = Depends(get_db),
                 ctx=Depends(current_admin_session)):
    admin, session = ctx
    session.revoked = True
    audit.log(db, "admin", admin.id, admin.email, "admin.logout", ip=client_ip(request), category="security")
    db.commit()
    response.delete_cookie(ADMIN_COOKIE, path="/")
    return {"ok": True}


@router.get("/owner/me")
def owner_me(ctx=Depends(current_admin_session)):
    return {"admin": admin_dict(ctx[0])}
