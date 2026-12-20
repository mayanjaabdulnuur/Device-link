"""Endpoints used by the Android application (Bearer device token)."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, models as m, schemas
from ..database import get_db
from ..deps import current_device, current_device_any
from ..security import client_ip, hash_code, hash_token, limiter, new_token
from ..services import (FEATURES, add_alert, config_for_device, credential_status, device_code, device_url,
                        ensure_permissions, feature_allowed, from_ms, get_bool, get_int, owner_ids,
                        touch_session)
from ..ws import push

router = APIRouter(prefix="/api/devices", tags=["devices"])


def _throttle(device: m.Device) -> None:
    limiter.hit(f"devdata:{device.id}", 240, 60)


def _event(db: Session, device: m.Device, kind: str, count: int, extra: dict = None) -> None:
    payload = {"type": "data", "device": device.device_code, "kind": kind, "count": count}
    payload.update(extra or {})
    push(owner_ids(db, device.id), payload)


def _skipped(feature: str) -> dict:
    return {"accepted": 0, "skipped": "feature_disabled", "feature": feature}


@router.post("/register")
def register_device(body: schemas.DeviceRegisterIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    limiter.hit(f"devreg:{ip}", 10, 600)
    cred = db.scalar(select(m.AccessCredential).where(m.AccessCredential.code_hash == hash_code(body.pairing_code)))
    if not cred or credential_status(cred) != "active":
        audit.log(db, "device", None, "unregistered", "device.register_rejected", ip=ip, category="security")
        db.commit()
        raise HTTPException(400, "This pairing code is invalid, expired or already used.")
    owner = db.get(m.User, cred.owner_user_id)
    if not owner or not owner.is_active:
        raise HTTPException(400, "This pairing code is invalid, expired or already used.")
    owned = db.scalars(select(m.DeviceOwnership.id).where(m.DeviceOwnership.user_id == owner.id)).all()
    if len(owned) >= get_int(db, "max_devices_per_parent"):
        raise HTTPException(409, "This account has reached its device limit.")

    needs_approval = get_bool(db, "require_device_approval")
    token = new_token()
    device = m.Device(name=body.device_name.strip() or "Android device", manufacturer=body.manufacturer,
                      model=body.model, android_version=body.android_version, sdk_int=body.sdk_int,
                      app_version=body.app_version, token_hash=hash_token(token), last_ip=ip,
                      status="pending" if needs_approval else "active",
                      approved_at=None if needs_approval else m.utcnow())
    db.add(device)
    db.flush()
    device.device_code = device_code(device.id)
    db.add(m.DeviceOwnership(device_id=device.id, user_id=owner.id, label=cred.label))
    db.add(m.DeviceStatus(device_id=device.id))
    ensure_permissions(db, device)
    cred.used_at, cred.used_device_id = m.utcnow(), device.id
    db.flush()
    note = ("is waiting for administrator approval" if needs_approval else "is connected")
    notified = add_alert(db, device, "info", "device_registered", f"{device.name} {note}.")
    audit.log(db, "device", device.id, device.device_code, "device.registered", "device", device.device_code,
              detail={"consent_acknowledged": True, "app_version": body.app_version}, ip=ip)
    db.commit()
    push(notified, {"type": "device_registered", "device": device.device_code, "status": device.status})
    return {"device_id": device.device_code, "device_token": token, "device_url": device_url(request, device.device_code),
            "status": device.status, "features": list(FEATURES.keys())}


@router.get("/me")
def device_me(request: Request, db: Session = Depends(get_db), device: m.Device = Depends(current_device_any)):
    """Lets a pending app poll until the administrator approves it."""
    limiter.hit(f"devme:{device.id}", 60, 60)
    return {"device_id": device.device_code, "status": device.status, "device_url": device_url(request, device.device_code),
            "config": config_for_device(db, device.id) if device.status == "active" else None}


@router.get("/config")
def device_config(db: Session = Depends(get_db), device: m.Device = Depends(current_device)):
    _throttle(device)
    return config_for_device(db, device.id)


@router.post("/info")
def device_info(body: schemas.DeviceInfoIn, request: Request, db: Session = Depends(get_db),
                device: m.Device = Depends(current_device)):
    _throttle(device)
    if not feature_allowed(db, device.id, "device_info"):
        return _skipped("device_info")
    data = body.model_dump(exclude_none=True)
    if "device_name" in data:
        device.name = data.pop("device_name").strip() or device.name
    for k, v in data.items():
        setattr(device, k, v)
    touch_session(db, device, client_ip(request), "http")
    db.commit()
    return {"accepted": 1}


@router.post("/status")
def device_status(body: schemas.StatusIn, request: Request, db: Session = Depends(get_db),
                  device: m.Device = Depends(current_device)):
    """Heartbeat: battery, storage and network. Also marks the device online."""
    _throttle(device)
    st = db.get(m.DeviceStatus, device.id) or m.DeviceStatus(device_id=device.id)
    db.add(st)
    if feature_allowed(db, device.id, "battery"):
        if body.battery_level is not None:
            st.battery_level = body.battery_level
        if body.charging is not None:
            st.charging = body.charging
    if feature_allowed(db, device.id, "storage"):
        if body.storage_total is not None:
            st.storage_total = body.storage_total
        if body.storage_free is not None:
            st.storage_free = min(body.storage_free, body.storage_total) if body.storage_total else body.storage_free
    if feature_allowed(db, device.id, "network"):
        if body.network_type is not None:
            st.network_type = body.network_type
        if body.network_name is not None:
            st.network_name = body.network_name
    st.updated_at = m.utcnow()
    touch_session(db, device, client_ip(request), "http")
    notified = []
    threshold = get_int(db, "low_battery_threshold")
    if st.battery_level is not None and st.battery_level <= threshold and not st.charging:
        notified = add_alert(db, device, "warning", "low_battery",
                             f"{device.name} battery is low ({st.battery_level}%).", dedupe_minutes=180)
    db.commit()
    push(owner_ids(db, device.id), {"type": "device_status", "device": device.device_code, "online": True,
                                    "battery_level": st.battery_level, "charging": st.charging,
                                    "network_type": st.network_type})
    if notified:
        push(notified, {"type": "alert"})
    return {"ok": True, "config": config_for_device(db, device.id)}


@router.post("/usage")
def device_usage(body: schemas.UsageIn, db: Session = Depends(get_db), device: m.Device = Depends(current_device)):
    _throttle(device)
    if not feature_allowed(db, device.id, "app_usage"):
        return _skipped("app_usage")
    dates = {i.usage_date for i in body.items}
    existing = {(r.package_name, r.usage_date): r for r in db.scalars(select(m.AppUsage).where(
        m.AppUsage.device_id == device.id, m.AppUsage.usage_date.in_(dates)))}
    for i in body.items:
        row = existing.get((i.package_name, i.usage_date))
        if row:
            row.app_name, row.foreground_seconds, row.launch_count = i.app_name, i.foreground_seconds, i.launch_count
        else:
            row = m.AppUsage(device_id=device.id, package_name=i.package_name, app_name=i.app_name,
                             usage_date=i.usage_date, foreground_seconds=i.foreground_seconds,
                             launch_count=i.launch_count)
            db.add(row)
            existing[(i.package_name, i.usage_date)] = row
    db.commit()
    _event(db, device, "app_usage", len(body.items))
    return {"accepted": len(body.items)}


@router.post("/calls")
def device_calls(body: schemas.CallsIn, db: Session = Depends(get_db), device: m.Device = Depends(current_device)):
    _throttle(device)
    if not feature_allowed(db, device.id, "calls"):
        return _skipped("calls")
    if not body.items:
        return {"accepted": 0}
    lo, hi = from_ms(min(i.occurred_at for i in body.items)), from_ms(max(i.occurred_at for i in body.items))
    seen = {(r.number, r.occurred_at, r.direction) for r in db.scalars(select(m.CallRecord).where(
        m.CallRecord.device_id == device.id, m.CallRecord.occurred_at.between(lo, hi)))}
    added = 0
    for i in body.items:
        key = (i.number, from_ms(i.occurred_at), i.direction)
        if key in seen:
            continue
        seen.add(key)
        db.add(m.CallRecord(device_id=device.id, number=i.number, contact_name=i.contact_name, direction=i.direction,
                            duration_seconds=i.duration_seconds, occurred_at=key[1]))
        added += 1
    db.commit()
    if added:
        _event(db, device, "calls", added)
    return {"accepted": added}


@router.post("/sms")
def device_sms(body: schemas.SmsIn, db: Session = Depends(get_db), device: m.Device = Depends(current_device)):
    _throttle(device)
    if not feature_allowed(db, device.id, "sms"):
        return _skipped("sms")
    if not body.items:
        return {"accepted": 0}
    lo, hi = from_ms(min(i.occurred_at for i in body.items)), from_ms(max(i.occurred_at for i in body.items))
    seen = {(r.address, r.occurred_at, r.direction) for r in db.scalars(select(m.SmsRecord).where(
        m.SmsRecord.device_id == device.id, m.SmsRecord.occurred_at.between(lo, hi)))}
    added = 0
    for i in body.items:
        key = (i.address, from_ms(i.occurred_at), i.direction)
        if key in seen:
            continue
        seen.add(key)
        db.add(m.SmsRecord(device_id=device.id, address=i.address, contact_name=i.contact_name,
                           direction=i.direction, body=i.body, occurred_at=key[1]))
        added += 1
    db.commit()
    if added:
        _event(db, device, "sms", added)
    return {"accepted": added}


@router.post("/notifications")
def device_notifications(body: schemas.NotificationsIn, db: Session = Depends(get_db),
                         device: m.Device = Depends(current_device)):
    _throttle(device)
    if not feature_allowed(db, device.id, "notifications"):
        return _skipped("notifications")
    if not body.items:
        return {"accepted": 0}
    lo, hi = from_ms(min(i.posted_at for i in body.items)), from_ms(max(i.posted_at for i in body.items))
    seen = {(r.package_name, r.posted_at, r.title) for r in db.scalars(select(m.NotificationEvent).where(
        m.NotificationEvent.device_id == device.id, m.NotificationEvent.posted_at.between(lo, hi)))}
    added = 0
    for i in body.items:
        key = (i.package_name, from_ms(i.posted_at), i.title)
        if key in seen:
            continue
        seen.add(key)
        db.add(m.NotificationEvent(device_id=device.id, package_name=i.package_name, app_name=i.app_name,
                                   title=i.title, text=i.text, posted_at=key[1]))
        added += 1
    db.commit()
    if added:
        _event(db, device, "notifications", added)
    return {"accepted": added}


@router.post("/location")
def device_location(body: schemas.LocationsIn, db: Session = Depends(get_db),
                    device: m.Device = Depends(current_device)):
    _throttle(device)
    if not feature_allowed(db, device.id, "location"):
        return _skipped("location")
    if not body.items:
        return {"accepted": 0}
    lo, hi = from_ms(min(i.recorded_at for i in body.items)), from_ms(max(i.recorded_at for i in body.items))
    seen = {r.recorded_at for r in db.scalars(select(m.LocationRecord).where(
        m.LocationRecord.device_id == device.id, m.LocationRecord.recorded_at.between(lo, hi)))}
    added, latest = 0, None
    for i in sorted(body.items, key=lambda x: x.recorded_at):
        when = from_ms(i.recorded_at)
        if when in seen:
            continue
        seen.add(when)
        db.add(m.LocationRecord(device_id=device.id, latitude=i.latitude, longitude=i.longitude,
                                accuracy_m=i.accuracy_m, recorded_at=when))
        latest = i
        added += 1
    db.commit()
    if added:
        _event(db, device, "location", added, {"latitude": latest.latitude, "longitude": latest.longitude})
    return {"accepted": added}


@router.post("/permissions")
def device_permissions(body: schemas.DevicePermissionsIn, request: Request, db: Session = Depends(get_db),
                       device: m.Device = Depends(current_device)):
    """The phone reports which features its user has switched on (and Android has granted)."""
    _throttle(device)
    rows = {p.feature: p for p in db.scalars(select(m.MonitoringPermission).where(
        m.MonitoringPermission.device_id == device.id))}
    notified, changed = [], []
    for feature, value in body.features.items():
        row = rows.get(feature)
        if not row or not isinstance(value, bool) or row.enabled_by_device == value:
            continue
        row.enabled_by_device, row.updated_at = value, m.utcnow()
        changed.append(feature)
        if not value and FEATURES[feature][1]:
            notified += add_alert(db, device, "warning", f"perm_off_{feature}",
                                  f"{FEATURES[feature][0]} was turned off on {device.name}.", dedupe_minutes=60)
    if changed:
        audit.log(db, "device", device.id, device.device_code, "device.permissions_changed", "device",
                  device.device_code, detail={"changed": changed}, ip=client_ip(request))
    touch_session(db, device, client_ip(request), "http")
    db.commit()
    push(owner_ids(db, device.id), {"type": "permissions", "device": device.device_code})
    if notified:
        push(notified, {"type": "alert"})
    return {"config": config_for_device(db, device.id)}


@router.post("/screen/{session_id}/respond")
def screen_respond(session_id: int, body: schemas.ScreenRespondIn, db: Session = Depends(get_db),
                   device: m.Device = Depends(current_device)):
    sess = db.get(m.ScreenSession, session_id)
    if not sess or sess.device_id != device.id or sess.status != "requested":
        raise HTTPException(404, "No pending screen-sharing request.")
    if m.utcnow() - sess.created_at > timedelta(minutes=5):
        sess.status = "expired"
        db.commit()
        raise HTTPException(410, "This request has expired.")
    sess.status = "active" if body.approve else "declined"
    if not body.approve:
        sess.ended_at = m.utcnow()
    audit.log(db, "device", device.id, device.device_code, "screen.approved" if body.approve else "screen.declined",
              "screen_session", sess.id)
    db.commit()
    push([sess.requested_by], {"type": "screen_status", "device": device.device_code, "session_id": sess.id,
                               "status": sess.status})
    return {"status": sess.status}
