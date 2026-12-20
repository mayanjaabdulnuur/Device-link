"""Shared business logic and serialisers."""
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import models as m
from .config import settings
from .ws import manager

FEATURES = {
    "device_info": ("Device information", False),
    "battery": ("Battery", False),
    "storage": ("Storage", False),
    "network": ("Network", False),
    "app_usage": ("App usage", True),
    "calls": ("Call log", True),
    "sms": ("SMS", True),
    "notifications": ("Notifications", True),
    "location": ("Location sharing", True),
    "screen_share": ("Live screen sharing", True),
}

DEFAULT_SETTINGS = {
    "allow_registration": "true",
    "require_device_approval": "true",
    "max_devices_per_parent": "10",
    "low_battery_threshold": "15",
    "data_retention_days": "90",
}


def iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def from_ms(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------- settings
def seed_settings(db: Session) -> None:
    existing = {s.key for s in db.scalars(select(m.PlatformSetting))}
    for k, v in DEFAULT_SETTINGS.items():
        if k not in existing:
            db.add(m.PlatformSetting(key=k, value=v))
    db.commit()


def all_settings(db: Session) -> dict:
    out = dict(DEFAULT_SETTINGS)
    out.update({s.key: s.value for s in db.scalars(select(m.PlatformSetting))})
    return out


def get_bool(db: Session, key: str) -> bool:
    return all_settings(db)[key].lower() == "true"


def get_int(db: Session, key: str) -> int:
    return int(all_settings(db)[key])


def save_settings(db: Session, values: dict) -> dict:
    clean = {}
    for key, raw in values.items():
        if key not in DEFAULT_SETTINGS:
            raise ValueError(f"Unknown setting: {key}")
        if DEFAULT_SETTINGS[key] in ("true", "false"):
            clean[key] = "true" if str(raw).lower() in ("true", "1", "yes", "on") else "false"
        else:
            n = int(raw)
            limits = {"max_devices_per_parent": (1, 100), "low_battery_threshold": (1, 50), "data_retention_days": (7, 3650)}
            lo, hi = limits[key]
            if not lo <= n <= hi:
                raise ValueError(f"{key} must be between {lo} and {hi}")
            clean[key] = str(n)
    for key, val in clean.items():
        row = db.get(m.PlatformSetting, key)
        if row:
            row.value, row.updated_at = val, m.utcnow()
        else:
            db.add(m.PlatformSetting(key=key, value=val))
    return clean


# ---------------------------------------------------------------- devices
def device_code(device_id: int) -> str:
    return f"DL{device_id:06d}"


def base_url(request) -> str:
    return settings.public_base_url or str(request.base_url).rstrip("/")


def device_url(request, code: str) -> str:
    return f"{base_url(request)}/device/{code}"


def is_online(device: m.Device) -> bool:
    if device.status != "active":
        return False
    if manager.is_connected(device.id):
        return True
    if not device.last_seen_at:
        return False
    return (m.utcnow() - device.last_seen_at).total_seconds() <= settings.device_online_seconds


def owner_ids(db: Session, device_id: int) -> List[int]:
    return list(db.scalars(select(m.DeviceOwnership.user_id).where(m.DeviceOwnership.device_id == device_id)))


def ensure_permissions(db: Session, device: m.Device) -> None:
    have = {p.feature for p in db.scalars(select(m.MonitoringPermission).where(m.MonitoringPermission.device_id == device.id))}
    for feature, (_label, sensitive) in FEATURES.items():
        if feature not in have:
            db.add(m.MonitoringPermission(device_id=device.id, feature=feature,
                                          enabled_by_device=not sensitive, enabled_by_parent=True))


def permissions_dict(db: Session, device_id: int) -> dict:
    rows = db.scalars(select(m.MonitoringPermission).where(m.MonitoringPermission.device_id == device_id))
    out = {}
    for p in rows:
        label, sensitive = FEATURES.get(p.feature, (p.feature, True))
        out[p.feature] = {"label": label, "sensitive": sensitive, "device": p.enabled_by_device,
                          "parent": p.enabled_by_parent, "active": p.enabled_by_device and p.enabled_by_parent}
    return out


def feature_allowed(db: Session, device_id: int, feature: str) -> bool:
    p = db.scalar(select(m.MonitoringPermission).where(
        m.MonitoringPermission.device_id == device_id, m.MonitoringPermission.feature == feature))
    return bool(p and p.enabled_by_device and p.enabled_by_parent)


def config_for_device(db: Session, device_id: int) -> dict:
    """What the Android app needs to know: which features the parent allows, and which are live."""
    perms = permissions_dict(db, device_id)
    return {"parent_enabled": {k: v["parent"] for k, v in perms.items()},
            "active": {k: v["active"] for k, v in perms.items()}}


def device_summary(d: m.Device, st: Optional[m.DeviceStatus] = None, own: Optional[m.DeviceOwnership] = None) -> dict:
    return {
        "device_id": d.device_code, "name": d.name, "label": (own.label if own and own.label else d.name),
        "manufacturer": d.manufacturer, "model": d.model, "android_version": d.android_version,
        "sdk_int": d.sdk_int, "app_version": d.app_version, "status": d.status, "online": is_online(d),
        "registered_at": iso(d.registered_at), "last_seen_at": iso(d.last_seen_at),
        "battery_level": st.battery_level if st else None, "charging": st.charging if st else None,
        "storage_total": st.storage_total if st else None, "storage_free": st.storage_free if st else None,
        "network_type": st.network_type if st else None, "network_name": st.network_name if st else None,
    }


def touch_session(db: Session, device: m.Device, ip: Optional[str], transport: str) -> None:
    now = m.utcnow()
    device.last_seen_at, device.last_ip = now, ip
    open_session = db.scalar(
        select(m.DeviceSession).where(m.DeviceSession.device_id == device.id, m.DeviceSession.ended_at.is_(None))
        .order_by(m.DeviceSession.id.desc()).limit(1))
    if open_session and (now - open_session.last_ping_at).total_seconds() < 300:
        open_session.last_ping_at = now
        if transport == "ws":
            open_session.transport = "ws"
    else:
        if open_session:
            open_session.ended_at = open_session.last_ping_at
        db.add(m.DeviceSession(device_id=device.id, transport=transport, ip=ip))


def end_sessions(db: Session, device_id: int) -> None:
    now = m.utcnow()
    for s in db.scalars(select(m.DeviceSession).where(m.DeviceSession.device_id == device_id, m.DeviceSession.ended_at.is_(None))):
        s.ended_at = now


def add_alert(db: Session, device: m.Device, severity: str, kind: str, message: str, dedupe_minutes: int = 0) -> List[int]:
    """Creates an alert for every owner. Returns the user ids that received a new one."""
    notified = []
    since = m.utcnow() - timedelta(minutes=dedupe_minutes)
    for uid in owner_ids(db, device.id):
        if dedupe_minutes:
            exists = db.scalar(select(m.Alert.id).where(
                m.Alert.user_id == uid, m.Alert.device_id == device.id, m.Alert.kind == kind,
                m.Alert.created_at >= since, m.Alert.read_at.is_(None)).limit(1))
            if exists:
                continue
        db.add(m.Alert(user_id=uid, device_id=device.id, severity=severity, kind=kind, message=message))
        notified.append(uid)
    return notified


def alert_dict(a: m.Alert, code: Optional[str] = None) -> dict:
    return {"id": a.id, "device_id": code, "severity": a.severity, "kind": a.kind, "message": a.message,
            "created_at": iso(a.created_at), "read": a.read_at is not None}


_CHILD_TABLES = (m.DeviceStatus, m.DeviceSession, m.MonitoringPermission, m.AppUsage, m.CallRecord, m.SmsRecord,
                 m.NotificationEvent, m.LocationRecord, m.ScreenSession, m.Alert, m.DeviceOwnership)


def delete_device(db: Session, device: m.Device) -> None:
    for table in _CHILD_TABLES:
        db.execute(delete(table).where(table.device_id == device.id))
    db.execute(m.AccessCredential.__table__.update().where(m.AccessCredential.used_device_id == device.id)
               .values(used_device_id=None))
    db.delete(device)


def revoke_sessions(db: Session, subject_type: str, subject_id: int) -> None:
    for s in db.scalars(select(m.AuthSession).where(
            m.AuthSession.subject_type == subject_type, m.AuthSession.subject_id == subject_id,
            m.AuthSession.revoked.is_(False))):
        s.revoked = True


def credential_status(c: m.AccessCredential) -> str:
    if c.revoked_at:
        return "revoked"
    if c.used_at:
        return "used"
    if c.expires_at <= m.utcnow():
        return "expired"
    return "active"


def credential_dict(c: m.AccessCredential, owner: Optional[m.User] = None) -> dict:
    return {"id": c.id, "hint": "••••" + c.code_hint, "label": c.label, "status": credential_status(c),
            "created_at": iso(c.created_at), "expires_at": iso(c.expires_at), "used_at": iso(c.used_at),
            "created_by": c.created_by_type, "owner_email": owner.email if owner else None,
            "owner_name": owner.full_name if owner else None}


def delete_user_account(db: Session, user: m.User) -> List[int]:
    """Deletes an account, the devices only this user owns, and everything stored for it.
    Returns the ids of removed devices so their sockets can be closed after commit."""
    dropped = []
    for dev_id in db.scalars(select(m.DeviceOwnership.device_id).where(m.DeviceOwnership.user_id == user.id)).all():
        if owner_ids(db, dev_id) == [user.id]:
            delete_device(db, db.get(m.Device, dev_id))
            dropped.append(dev_id)
    for table, col in ((m.Alert, m.Alert.user_id), (m.PasswordReset, m.PasswordReset.user_id),
                       (m.AccessCredential, m.AccessCredential.owner_user_id),
                       (m.DeviceOwnership, m.DeviceOwnership.user_id), (m.ScreenSession, m.ScreenSession.requested_by),
                       (m.PolicyAcceptance, m.PolicyAcceptance.user_id)):
        db.execute(delete(table).where(col == user.id))
    revoke_sessions(db, "user", user.id)
    db.delete(user)
    return dropped


def purge_old_data(db: Session) -> None:
    days = get_int(db, "data_retention_days")
    cutoff = m.utcnow() - timedelta(days=days)
    for table, col in ((m.CallRecord, m.CallRecord.occurred_at), (m.SmsRecord, m.SmsRecord.occurred_at),
                       (m.NotificationEvent, m.NotificationEvent.posted_at),
                       (m.LocationRecord, m.LocationRecord.recorded_at), (m.AuditLog, m.AuditLog.created_at),
                       (m.AppUsage, m.AppUsage.usage_date), (m.DeviceSession, m.DeviceSession.started_at),
                       (m.Alert, m.Alert.created_at)):
        c = cutoff.date() if table is m.AppUsage else cutoff
        db.execute(delete(table).where(col < c))
    db.execute(delete(m.ScreenSession).where(m.ScreenSession.created_at < cutoff))
    db.execute(delete(m.AuthSession).where(m.AuthSession.expires_at < m.utcnow() - timedelta(days=1)))
    db.commit()
