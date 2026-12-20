"""Owner console API (separate administrator session)."""
import json
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import audit, models as m, schemas
from ..database import get_db
from ..deps import current_admin
from ..config import settings
from ..policies import acceptance_stats, policy_dict, publish_policy
from ..security import client_ip, hash_code, limiter, new_pairing_code
from ..services import (all_settings, credential_dict, delete_device, device_summary, ensure_permissions, iso,
                        owner_ids, revoke_sessions, save_settings, add_alert, end_sessions, delete_user_account)
from ..ws import drop_device, manager, push

router = APIRouter(prefix="/api/owner", tags=["owner"])


def _find_device(db: Session, code: str) -> m.Device:
    d = db.scalar(select(m.Device).where(m.Device.device_code == code.upper()))
    if not d:
        raise HTTPException(404, "Device not found.")
    return d


@router.get("/stats")
def stats(db: Session = Depends(get_db), admin: m.Administrator = Depends(current_admin)):
    cutoff = m.utcnow() - timedelta(seconds=120)
    live_ids = list(manager.devices.keys())
    total = db.scalar(select(func.count(m.Device.id)).where(m.Device.status != "pending")) or 0
    online = db.scalar(select(func.count(m.Device.id)).where(
        m.Device.status == "active", or_(m.Device.last_seen_at >= cutoff, m.Device.id.in_(live_ids)))) or 0
    active = db.scalar(select(func.count(m.Device.id)).where(m.Device.status == "active")) or 0
    pending = db.scalar(select(func.count(m.Device.id)).where(m.Device.status == "pending")) or 0
    suspended = db.scalar(select(func.count(m.Device.id)).where(m.Device.status == "suspended")) or 0
    parents = db.scalar(select(func.count(m.User.id))) or 0

    today = m.utcnow().date()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    start = m.utcnow() - timedelta(days=7)
    conn_rows = dict((str(d), n) for d, n in db.execute(
        select(func.date(m.DeviceSession.started_at), func.count()).where(m.DeviceSession.started_at >= start)
        .group_by(func.date(m.DeviceSession.started_at))).all())
    reg_rows = dict((str(d), n) for d, n in db.execute(
        select(func.date(m.Device.registered_at), func.count()).where(m.Device.registered_at >= start)
        .group_by(func.date(m.Device.registered_at))).all())
    recent = db.scalars(select(m.AuditLog).order_by(m.AuditLog.id.desc()).limit(8)).all()
    return {
        "devices_total": total + pending, "online": online, "offline": max(active - online, 0), "pending": pending,
        "suspended": suspended, "parents": parents,
        "chart": {"labels": [d.strftime("%a") for d in days],
                  "connections": [conn_rows.get(str(d), 0) for d in days],
                  "registrations": [reg_rows.get(str(d), 0) for d in days]},
        "recent": [_log_dict(r) for r in recent],
    }


def _log_dict(r: m.AuditLog) -> dict:
    return {"id": r.id, "category": r.category, "actor": r.actor_label or r.actor_type, "actor_type": r.actor_type,
            "action": r.action, "target": r.target_id, "detail": r.detail, "ip": r.ip, "at": iso(r.created_at)}


# ----------------------------------------------------------------- parents
@router.get("/parents")
def list_parents(q: str = "", db: Session = Depends(get_db), admin: m.Administrator = Depends(current_admin)):
    counts = dict(db.execute(select(m.DeviceOwnership.user_id, func.count()).group_by(m.DeviceOwnership.user_id)).all())
    query = select(m.User).order_by(m.User.id.desc()).limit(300)
    if q.strip():
        like = f"%{q.strip().lower()}%"
        query = select(m.User).where(or_(func.lower(m.User.email).like(like), func.lower(m.User.full_name).like(like))) \
            .order_by(m.User.id.desc()).limit(300)
    return {"items": [{"id": u.id, "full_name": u.full_name, "email": u.email, "account_type": u.account_type,
                       "is_active": u.is_active, "devices": counts.get(u.id, 0), "created_at": iso(u.created_at),
                       "last_login_at": iso(u.last_login_at)} for u in db.scalars(query)]}


@router.patch("/parents/{user_id}")
def update_parent(user_id: int, body: schemas.ParentUpdateIn, request: Request, db: Session = Depends(get_db),
                  admin: m.Administrator = Depends(current_admin)):
    user = db.get(m.User, user_id)
    if not user:
        raise HTTPException(404, "Parent account not found.")
    user.is_active = body.is_active
    if not body.is_active:
        revoke_sessions(db, "user", user.id)
    audit.log(db, "admin", admin.id, admin.email, "parent.activated" if body.is_active else "parent.suspended",
              "user", user.id, ip=client_ip(request), category="security")
    db.commit()
    return {"is_active": user.is_active}


@router.delete("/parents/{user_id}")
def delete_parent(user_id: int, request: Request, db: Session = Depends(get_db),
                  admin: m.Administrator = Depends(current_admin)):
    user = db.get(m.User, user_id)
    if not user:
        raise HTTPException(404, "Parent account not found.")
    email = user.email
    dropped = delete_user_account(db, user)
    audit.log(db, "admin", admin.id, admin.email, "parent.deleted", "user", user_id, detail={"email": email},
              ip=client_ip(request), category="security")
    db.commit()
    for dev_id in dropped:
        drop_device(dev_id, "removed")
    return {"ok": True}


# ----------------------------------------------------------------- devices
@router.get("/devices")
def list_devices(status: str = "", q: str = "", db: Session = Depends(get_db),
                 admin: m.Administrator = Depends(current_admin)):
    query = (select(m.Device, m.DeviceStatus, m.User)
             .outerjoin(m.DeviceStatus, m.DeviceStatus.device_id == m.Device.id)
             .outerjoin(m.DeviceOwnership, m.DeviceOwnership.device_id == m.Device.id)
             .outerjoin(m.User, m.User.id == m.DeviceOwnership.user_id)
             .order_by(m.Device.id.desc()).limit(300))
    if status in ("pending", "active", "suspended"):
        query = query.where(m.Device.status == status)
    if q.strip():
        like = f"%{q.strip().lower()}%"
        query = query.where(or_(func.lower(m.Device.device_code).like(like), func.lower(m.Device.name).like(like),
                                func.lower(m.User.email).like(like)))
    out = []
    for d, st, owner in db.execute(query).all():
        item = device_summary(d, st)
        item["owner_email"], item["owner_name"] = (owner.email, owner.full_name) if owner else (None, None)
        out.append(item)
    return {"items": out}


def _device_action(db, admin, request, code, action, new_status=None):
    device = _find_device(db, code)
    audit.log(db, "admin", admin.id, admin.email, action, "device", device.device_code, ip=client_ip(request))
    return device


@router.post("/devices/{code}/approve")
def approve(code: str, request: Request, db: Session = Depends(get_db), admin: m.Administrator = Depends(current_admin)):
    device = _device_action(db, admin, request, code, "device.approved")
    if device.status != "pending":
        raise HTTPException(409, "Only pending devices can be approved.")
    device.status, device.approved_at, device.approved_by = "active", m.utcnow(), admin.id
    ensure_permissions(db, device)
    db.flush()
    notified = add_alert(db, device, "info", "device_approved", f"{device.name} was approved and is now connected.")
    db.commit()
    push(notified, {"type": "device_registered", "device": device.device_code, "status": "active"})
    return {"status": device.status}


@router.post("/devices/{code}/reject")
def reject(code: str, request: Request, db: Session = Depends(get_db), admin: m.Administrator = Depends(current_admin)):
    device = _device_action(db, admin, request, code, "device.rejected")
    if device.status != "pending":
        raise HTTPException(409, "Only pending devices can be rejected.")
    dev_id = device.id
    delete_device(db, device)
    db.commit()
    drop_device(dev_id, "rejected")
    return {"ok": True}


@router.post("/devices/{code}/suspend")
def suspend(code: str, request: Request, db: Session = Depends(get_db), admin: m.Administrator = Depends(current_admin)):
    device = _device_action(db, admin, request, code, "device.suspended")
    if device.status != "active":
        raise HTTPException(409, "Only active devices can be suspended.")
    device.status = "suspended"
    end_sessions(db, device.id)
    db.flush()
    notified = add_alert(db, device, "warning", "device_suspended", f"{device.name} was suspended by the administrator.")
    db.commit()
    drop_device(device.id, "suspended")
    push(notified, {"type": "device_status", "device": device.device_code, "online": False})
    return {"status": device.status}


@router.post("/devices/{code}/reactivate")
def reactivate(code: str, request: Request, db: Session = Depends(get_db),
               admin: m.Administrator = Depends(current_admin)):
    device = _device_action(db, admin, request, code, "device.reactivated")
    if device.status != "suspended":
        raise HTTPException(409, "Only suspended devices can be reactivated.")
    device.status = "active"
    db.commit()
    return {"status": device.status}


@router.delete("/devices/{code}")
def remove(code: str, request: Request, db: Session = Depends(get_db), admin: m.Administrator = Depends(current_admin)):
    device = _device_action(db, admin, request, code, "device.removed")
    dev_id = device.id
    delete_device(db, device)
    db.commit()
    drop_device(dev_id, "removed")
    return {"ok": True}


# ------------------------------------------------------------- credentials
@router.get("/credentials")
def list_credentials(db: Session = Depends(get_db), admin: m.Administrator = Depends(current_admin)):
    rows = db.execute(select(m.AccessCredential, m.User).join(m.User, m.User.id == m.AccessCredential.owner_user_id)
                      .order_by(m.AccessCredential.id.desc()).limit(200)).all()
    return {"items": [credential_dict(c, u) for c, u in rows]}


@router.post("/credentials")
def create_credential(body: schemas.AdminCredentialIn, request: Request, db: Session = Depends(get_db),
                      admin: m.Administrator = Depends(current_admin)):
    limiter.hit(f"admcred:{admin.id}", 30, 3600)
    user = db.get(m.User, body.user_id)
    if not user or not user.is_active:
        raise HTTPException(404, "Parent account not found or suspended.")
    code = new_pairing_code()
    cred = m.AccessCredential(code_hash=hash_code(code), code_hint=code[-4:], owner_user_id=user.id, label=body.label,
                              created_by_type="admin", created_by_id=admin.id,
                              expires_at=m.utcnow() + timedelta(hours=body.expires_hours))
    db.add(cred)
    audit.log(db, "admin", admin.id, admin.email, "credential.created", "credential", cred.code_hint,
              detail={"for": user.email}, ip=client_ip(request), category="security")
    db.commit()
    return {"code": code, "credential": credential_dict(cred, user)}


@router.delete("/credentials/{cred_id}")
def revoke_credential(cred_id: int, request: Request, db: Session = Depends(get_db),
                      admin: m.Administrator = Depends(current_admin)):
    cred = db.get(m.AccessCredential, cred_id)
    if not cred:
        raise HTTPException(404, "Credential not found.")
    if not cred.revoked_at and not cred.used_at:
        cred.revoked_at = m.utcnow()
        audit.log(db, "admin", admin.id, admin.email, "credential.revoked", "credential", cred.code_hint,
                  ip=client_ip(request), category="security")
        db.commit()
    return {"ok": True}


# -------------------------------------------------------- logs & settings
@router.get("/logs")
def logs(category: str = "", limit: int = 50, offset: int = 0, db: Session = Depends(get_db),
         admin: m.Administrator = Depends(current_admin)):
    q = select(m.AuditLog).order_by(m.AuditLog.id.desc())
    if category in ("activity", "security"):
        q = q.where(m.AuditLog.category == category)
    rows = db.scalars(q.limit(max(1, min(limit, 200))).offset(max(0, offset))).all()
    return {"items": [_log_dict(r) for r in rows]}


@router.get("/settings")
def get_settings(db: Session = Depends(get_db), admin: m.Administrator = Depends(current_admin)):
    return {"settings": all_settings(db)}


@router.put("/settings")
def put_settings(body: schemas.SettingsIn, request: Request, db: Session = Depends(get_db),
                 admin: m.Administrator = Depends(current_admin)):
    try:
        clean = save_settings(db, body.settings)
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc))
    audit.log(db, "admin", admin.id, admin.email, "settings.updated", detail=json.dumps(clean),
              ip=client_ip(request), category="security")
    db.commit()
    return {"settings": all_settings(db)}


# ----------------------------------------------------------------- policies
@router.get("/policies")
def list_policies(db: Session = Depends(get_db), admin: m.Administrator = Depends(current_admin)):
    rows = db.scalars(select(m.PolicyVersion).order_by(m.PolicyVersion.id.desc())).all()
    return {"items": [policy_dict(p, full=False) for p in rows], "stats": acceptance_stats(db),
            "contact_configured": bool(settings.contact_email)}


@router.get("/policies/{policy_id}")
def get_policy(policy_id: int, db: Session = Depends(get_db), admin: m.Administrator = Depends(current_admin)):
    p = db.get(m.PolicyVersion, policy_id)
    if not p:
        raise HTTPException(404, "Policy version not found.")
    d = policy_dict(p, full=False)
    d["body"] = p.body  # raw text with placeholders, ready to copy into a new version
    return d


@router.post("/policies")
def publish(body: schemas.PolicyPublishIn, request: Request, db: Session = Depends(get_db),
            admin: m.Administrator = Depends(current_admin)):
    limiter.hit(f"publish:{admin.id}", 20, 3600)
    try:
        row = publish_policy(db, admin, body.doc_type, body.version.strip(), body.title, body.body,
                             body.change_summary, body.material)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    db.flush()
    audit.log(db, "admin", admin.id, admin.email, "policy.published", "policy", f"{row.doc_type} {row.version}",
              detail={"material": row.material}, ip=client_ip(request), category="security")
    db.commit()
    return {"policy": policy_dict(row, full=False), "stats": acceptance_stats(db)}
