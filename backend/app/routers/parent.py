"""Parent dashboard API. Every query is scoped to devices owned by the logged-in parent."""
from collections import defaultdict
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import audit, models as m, schemas
from ..database import get_db
from ..deps import current_user, owned_device
from ..security import client_ip, hash_code, limiter, new_pairing_code
from ..services import (FEATURES, alert_dict, credential_dict, delete_device, device_summary, device_url,
                        ensure_permissions, iso, owner_ids, permissions_dict)
from ..ws import drop_device, manager, push_device

router = APIRouter(prefix="/api/parent", tags=["parent"])


def _owned_rows(db: Session, user: m.User):
    return db.execute(
        select(m.Device, m.DeviceStatus, m.DeviceOwnership)
        .join(m.DeviceOwnership, m.DeviceOwnership.device_id == m.Device.id)
        .outerjoin(m.DeviceStatus, m.DeviceStatus.device_id == m.Device.id)
        .where(m.DeviceOwnership.user_id == user.id).order_by(m.Device.id)).all()


@router.get("/overview")
def overview(db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    rows = _owned_rows(db, user)
    devices = [device_summary(d, st, own) for d, st, own in rows]
    unread = db.scalar(select(func.count(m.Alert.id)).where(m.Alert.user_id == user.id, m.Alert.read_at.is_(None)))
    recent = db.scalars(select(m.Alert).where(m.Alert.user_id == user.id).order_by(m.Alert.id.desc()).limit(6)).all()
    codes = {d.id: d.device_code for d, _, _ in rows}
    today, ids = m.utcnow().date(), [d.id for d, _, _ in rows]
    apps = []
    if ids:
        apps = db.execute(
            select(m.AppUsage.app_name, func.sum(m.AppUsage.foreground_seconds).label("s"))
            .where(m.AppUsage.device_id.in_(ids), m.AppUsage.usage_date == today)
            .group_by(m.AppUsage.app_name).order_by(func.sum(m.AppUsage.foreground_seconds).desc()).limit(6)).all()
    return {
        "counts": {"devices": len(devices), "online": sum(1 for d in devices if d["online"]),
                   "offline": sum(1 for d in devices if not d["online"] and d["status"] == "active"),
                   "pending": sum(1 for d in devices if d["status"] == "pending"), "alerts": unread},
        "devices": devices,
        "recent_alerts": [alert_dict(a, codes.get(a.device_id)) for a in recent],
        "usage_today": [{"app": a, "seconds": int(s or 0)} for a, s in apps],
    }


@router.get("/devices")
def list_devices(db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    return {"devices": [device_summary(d, st, own) for d, st, own in _owned_rows(db, user)]}


@router.get("/devices/{code}")
def device_detail(code: str, request: Request, db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    device, own = owned_device(db, user, code)
    st = db.get(m.DeviceStatus, device.id)
    since = m.utcnow() - timedelta(hours=24)
    calls = db.execute(select(m.CallRecord.direction, func.count()).where(
        m.CallRecord.device_id == device.id, m.CallRecord.occurred_at >= since).group_by(m.CallRecord.direction)).all()
    sms = db.execute(select(m.SmsRecord.direction, func.count()).where(
        m.SmsRecord.device_id == device.id, m.SmsRecord.occurred_at >= since).group_by(m.SmsRecord.direction)).all()
    loc = db.scalar(select(m.LocationRecord).where(m.LocationRecord.device_id == device.id)
                    .order_by(m.LocationRecord.recorded_at.desc()).limit(1))
    screen = db.scalar(select(m.ScreenSession).where(
        m.ScreenSession.device_id == device.id, m.ScreenSession.status.in_(("requested", "active")))
        .order_by(m.ScreenSession.id.desc()).limit(1))
    data = device_summary(device, st, own)
    data.update({
        "url": device_url(request, device.device_code),
        "permissions": permissions_dict(db, device.id),
        "calls_24h": dict(calls), "sms_24h": dict(sms),
        "location": {"latitude": loc.latitude, "longitude": loc.longitude, "accuracy_m": loc.accuracy_m,
                     "recorded_at": iso(loc.recorded_at)} if loc else None,
        "screen_session": {"id": screen.id, "status": screen.status} if screen else None,
    })
    return data


@router.patch("/devices/{code}")
def rename_device(code: str, body: schemas.DeviceUpdateIn, db: Session = Depends(get_db),
                  user: m.User = Depends(current_user)):
    _, own = owned_device(db, user, code)
    own.label = " ".join(body.label.split())
    db.commit()
    return {"label": own.label}


@router.delete("/devices/{code}")
def remove_device(code: str, request: Request, db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    device, own = owned_device(db, user, code)
    code_ = device.device_code
    others = [i for i in owner_ids(db, device.id) if i != user.id]
    if others:
        db.delete(own)
    else:
        delete_device(db, device)
    audit.log(db, "user", user.id, user.email, "device.removed", "device", code_, ip=client_ip(request))
    db.commit()
    if not others:
        drop_device(device.id, "removed")
    return {"ok": True}


@router.put("/devices/{code}/monitoring")
def toggle_monitoring(code: str, body: schemas.MonitoringToggleIn, request: Request, db: Session = Depends(get_db),
                      user: m.User = Depends(current_user)):
    device, _ = owned_device(db, user, code)
    if body.feature not in FEATURES:
        raise HTTPException(422, "Unknown monitoring feature.")
    ensure_permissions(db, device)
    db.flush()
    perm = db.scalar(select(m.MonitoringPermission).where(
        m.MonitoringPermission.device_id == device.id, m.MonitoringPermission.feature == body.feature))
    perm.enabled_by_parent, perm.updated_at = body.enabled, m.utcnow()
    audit.log(db, "user", user.id, user.email, "monitoring.toggled", "device", device.device_code,
              detail={"feature": body.feature, "enabled": body.enabled}, ip=client_ip(request))
    db.commit()
    push_device(device.id, {"type": "config", "parent_enabled": {p: v["parent"] for p, v in permissions_dict(db, device.id).items()}})
    return {"permissions": permissions_dict(db, device.id)}


def _page(limit: int, offset: int):
    return max(1, min(limit, 200)), max(0, offset)


@router.get("/devices/{code}/calls")
def device_calls(code: str, limit: int = 50, offset: int = 0, db: Session = Depends(get_db),
                 user: m.User = Depends(current_user)):
    device, _ = owned_device(db, user, code)
    limit, offset = _page(limit, offset)
    rows = db.scalars(select(m.CallRecord).where(m.CallRecord.device_id == device.id)
                      .order_by(m.CallRecord.occurred_at.desc()).limit(limit).offset(offset))
    return {"items": [{"number": r.number, "name": r.contact_name, "direction": r.direction,
                       "duration": r.duration_seconds, "at": iso(r.occurred_at)} for r in rows]}


@router.get("/devices/{code}/sms")
def device_sms(code: str, limit: int = 50, offset: int = 0, db: Session = Depends(get_db),
               user: m.User = Depends(current_user)):
    device, _ = owned_device(db, user, code)
    limit, offset = _page(limit, offset)
    rows = db.scalars(select(m.SmsRecord).where(m.SmsRecord.device_id == device.id)
                      .order_by(m.SmsRecord.occurred_at.desc()).limit(limit).offset(offset))
    return {"items": [{"address": r.address, "name": r.contact_name, "direction": r.direction, "body": r.body,
                       "at": iso(r.occurred_at)} for r in rows]}


@router.get("/devices/{code}/notifications")
def device_notifications(code: str, limit: int = 50, offset: int = 0, db: Session = Depends(get_db),
                         user: m.User = Depends(current_user)):
    device, _ = owned_device(db, user, code)
    limit, offset = _page(limit, offset)
    rows = db.scalars(select(m.NotificationEvent).where(m.NotificationEvent.device_id == device.id)
                      .order_by(m.NotificationEvent.posted_at.desc()).limit(limit).offset(offset))
    return {"items": [{"app": r.app_name, "package": r.package_name, "title": r.title, "text": r.text,
                       "at": iso(r.posted_at)} for r in rows]}


@router.get("/devices/{code}/locations")
def device_locations(code: str, limit: int = 50, db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    device, _ = owned_device(db, user, code)
    rows = db.scalars(select(m.LocationRecord).where(m.LocationRecord.device_id == device.id)
                      .order_by(m.LocationRecord.recorded_at.desc()).limit(max(1, min(limit, 200))))
    return {"items": [{"latitude": r.latitude, "longitude": r.longitude, "accuracy_m": r.accuracy_m,
                       "at": iso(r.recorded_at)} for r in rows]}


@router.get("/devices/{code}/apps")
def device_apps(code: str, days: int = Query(7, ge=1, le=90), db: Session = Depends(get_db),
                user: m.User = Depends(current_user)):
    device, _ = owned_device(db, user, code)
    since = m.utcnow().date() - timedelta(days=days - 1)
    rows = db.execute(
        select(m.AppUsage.app_name, m.AppUsage.package_name, func.sum(m.AppUsage.foreground_seconds),
               func.sum(m.AppUsage.launch_count))
        .where(m.AppUsage.device_id == device.id, m.AppUsage.usage_date >= since)
        .group_by(m.AppUsage.app_name, m.AppUsage.package_name)
        .order_by(func.sum(m.AppUsage.foreground_seconds).desc()).limit(50)).all()
    return {"items": [{"app": a, "package": p, "seconds": int(s or 0), "launches": int(l or 0)} for a, p, s, l in rows]}


# ----------------------------------------------------------- screen sharing
@router.post("/devices/{code}/screen/request")
def screen_request(code: str, request: Request, db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    device, _ = owned_device(db, user, code)
    limiter.hit(f"screen:{user.id}", 10, 600)
    if device.status != "active":
        raise HTTPException(409, "This device is not active yet.")
    perm = permissions_dict(db, device.id)["screen_share"]
    if not perm["parent"]:
        raise HTTPException(409, "Live screen sharing is switched off for this device.")
    if not manager.is_connected(device.id):
        raise HTTPException(409, "The device must be online and the app open to start screen sharing.")
    for old in db.scalars(select(m.ScreenSession).where(
            m.ScreenSession.device_id == device.id, m.ScreenSession.status.in_(("requested", "active")))):
        old.status, old.ended_at = "ended", m.utcnow()
    sess = m.ScreenSession(device_id=device.id, requested_by=user.id)
    db.add(sess)
    db.flush()
    audit.log(db, "user", user.id, user.email, "screen.requested", "device", device.device_code, ip=client_ip(request))
    db.commit()
    push_device(device.id, {"type": "screen_request", "session_id": sess.id})
    return {"session_id": sess.id, "status": sess.status}


@router.post("/devices/{code}/screen/stop")
def screen_stop(code: str, db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    device, _ = owned_device(db, user, code)
    for s in db.scalars(select(m.ScreenSession).where(
            m.ScreenSession.device_id == device.id, m.ScreenSession.status.in_(("requested", "active")))):
        s.status, s.ended_at = "ended", m.utcnow()
        push_device(device.id, {"type": "screen_stop", "session_id": s.id})
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------ pairing codes
@router.get("/pairing-codes")
def list_codes(db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    rows = db.scalars(select(m.AccessCredential).where(m.AccessCredential.owner_user_id == user.id)
                      .order_by(m.AccessCredential.id.desc()).limit(30))
    return {"items": [credential_dict(c, user) for c in rows]}


@router.post("/pairing-codes")
def create_code(body: schemas.PairingCodeIn, request: Request, db: Session = Depends(get_db),
                user: m.User = Depends(current_user)):
    limiter.hit(f"paircode:{user.id}", 10, 3600)
    code = new_pairing_code()
    cred = m.AccessCredential(code_hash=hash_code(code), code_hint=code[-4:], owner_user_id=user.id,
                              label=body.label, created_by_type="user", created_by_id=user.id,
                              expires_at=m.utcnow() + timedelta(hours=body.expires_hours))
    db.add(cred)
    audit.log(db, "user", user.id, user.email, "credential.created", "credential", cred.code_hint,
              detail={"confirmed_authorised": True}, ip=client_ip(request))
    db.commit()
    return {"code": code, "credential": credential_dict(cred, user)}


@router.delete("/pairing-codes/{cred_id}")
def revoke_code(cred_id: int, request: Request, db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    cred = db.get(m.AccessCredential, cred_id)
    if not cred or cred.owner_user_id != user.id:
        raise HTTPException(404, "Pairing code not found.")
    if not cred.revoked_at and not cred.used_at:
        cred.revoked_at = m.utcnow()
        audit.log(db, "user", user.id, user.email, "credential.revoked", "credential", cred.code_hint, ip=client_ip(request))
        db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ alerts
@router.get("/alerts")
def list_alerts(unread: bool = False, db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    q = select(m.Alert).where(m.Alert.user_id == user.id)
    if unread:
        q = q.where(m.Alert.read_at.is_(None))
    rows = db.scalars(q.order_by(m.Alert.id.desc()).limit(100)).all()
    codes = dict(db.execute(select(m.Device.id, m.Device.device_code).join(
        m.DeviceOwnership, m.DeviceOwnership.device_id == m.Device.id).where(m.DeviceOwnership.user_id == user.id)).all())
    return {"items": [alert_dict(a, codes.get(a.device_id)) for a in rows]}


@router.post("/alerts/read-all")
def read_all(db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    for a in db.scalars(select(m.Alert).where(m.Alert.user_id == user.id, m.Alert.read_at.is_(None))):
        a.read_at = m.utcnow()
    db.commit()
    return {"ok": True}


@router.post("/alerts/{alert_id}/read")
def read_alert(alert_id: int, db: Session = Depends(get_db), user: m.User = Depends(current_user)):
    a = db.get(m.Alert, alert_id)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "Alert not found.")
    a.read_at = a.read_at or m.utcnow()
    db.commit()
    return {"ok": True}


# ----------------------------------------------------------------- reports
@router.get("/reports/usage")
def usage_report(days: int = Query(7, ge=1, le=90), device: str = "", db: Session = Depends(get_db),
                 user: m.User = Depends(current_user)):
    rows = _owned_rows(db, user)
    if device:
        rows = [r for r in rows if r[0].device_code == device.upper()]
        if not rows:
            raise HTTPException(404, "Device not found.")
    ids = [d.id for d, _, _ in rows]
    names = {d.id: (own.label or d.name) for d, _, own in rows}
    today = m.utcnow().date()
    since = today - timedelta(days=days - 1)
    per_day, per_app, per_device = defaultdict(int), defaultdict(lambda: [0, ""]), defaultdict(int)
    calls = {"incoming": 0, "outgoing": 0, "missed": 0}
    sms = {"received": 0, "sent": 0}
    if ids:
        for usage_date, pkg, app, secs, dev_id in db.execute(
                select(m.AppUsage.usage_date, m.AppUsage.package_name, m.AppUsage.app_name,
                       m.AppUsage.foreground_seconds, m.AppUsage.device_id)
                .where(m.AppUsage.device_id.in_(ids), m.AppUsage.usage_date >= since)).all():
            per_day[str(usage_date)] += secs
            per_app[pkg][0] += secs
            per_app[pkg][1] = app
            per_device[dev_id] += secs
        start = m.utcnow() - timedelta(days=days)
        for direction, n in db.execute(select(m.CallRecord.direction, func.count()).where(
                m.CallRecord.device_id.in_(ids), m.CallRecord.occurred_at >= start).group_by(m.CallRecord.direction)).all():
            calls[direction] = n
        for direction, n in db.execute(select(m.SmsRecord.direction, func.count()).where(
                m.SmsRecord.device_id.in_(ids), m.SmsRecord.occurred_at >= start).group_by(m.SmsRecord.direction)).all():
            sms[direction] = n
    total = sum(per_day.values())
    series = [{"date": str(since + timedelta(days=i)), "seconds": per_day.get(str(since + timedelta(days=i)), 0)}
              for i in range(days)]
    top = sorted(per_app.items(), key=lambda kv: kv[1][0], reverse=True)[:8]
    return {"days": series, "total_seconds": total,
            "apps": [{"package": p, "app": v[1], "seconds": v[0], "percent": round(v[0] * 100 / total) if total else 0}
                     for p, v in top],
            "devices": [{"name": names[i], "seconds": s} for i, s in per_device.items()],
            "calls": calls, "sms": sms}
