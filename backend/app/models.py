"""Database schema. All timestamps are stored as naive UTC."""
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (BigInteger, Boolean, CheckConstraint, Date, DateTime, Float,
                        ForeignKey, Index, Integer, String, Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    """Parent / guardian / individual account."""
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("account_type in ('parent','individual')", name="ck_user_type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    account_type: Mapped[str] = mapped_column(String(20), default="parent")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class Administrator(Base):
    __tablename__ = "administrators"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class AuthSession(Base):
    """Browser sessions for both parents (subject_type='user') and admins ('admin')."""
    __tablename__ = "auth_sessions"
    __table_args__ = (
        CheckConstraint("subject_type in ('user','admin')", name="ck_session_subject"),
        Index("ix_auth_sessions_subject", "subject_type", "subject_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    subject_type: Mapped[str] = mapped_column(String(10))
    subject_id: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class PasswordReset(Base):
    __tablename__ = "password_resets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class Device(Base):
    __tablename__ = "devices"
    __table_args__ = (CheckConstraint("status in ('pending','active','suspended')", name="ck_device_status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_code: Mapped[Optional[str]] = mapped_column(String(16), unique=True, index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(120), default="Android device")
    manufacturer: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    model: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    android_version: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    sdk_int: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    app_version: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="pending", index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    registered_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    approved_by: Mapped[Optional[int]] = mapped_column(ForeignKey("administrators.id", ondelete="SET NULL"), nullable=True)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class DeviceOwnership(Base):
    __tablename__ = "device_ownership"
    __table_args__ = (UniqueConstraint("device_id", "user_id", name="uq_device_owner"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    label: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class DeviceStatus(Base):
    """Latest status snapshot (one row per device)."""
    __tablename__ = "device_status"

    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), primary_key=True)
    battery_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    charging: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    storage_total: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    storage_free: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    network_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    network_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class DeviceSession(Base):
    """A period during which a device was connected (WebSocket or heartbeat)."""
    __tablename__ = "device_sessions"
    __table_args__ = (Index("ix_device_sessions_started", "started_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    transport: Mapped[str] = mapped_column(String(10), default="http")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_ping_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class MonitoringPermission(Base):
    """Two-sided consent: the device user enables a feature on the phone,
    the parent can switch it off from the dashboard. Data flows only if both are true."""
    __tablename__ = "monitoring_permissions"
    __table_args__ = (UniqueConstraint("device_id", "feature", name="uq_device_feature"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    feature: Mapped[str] = mapped_column(String(30))
    enabled_by_device: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled_by_parent: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AppUsage(Base):
    __tablename__ = "app_usage"
    __table_args__ = (UniqueConstraint("device_id", "package_name", "usage_date", name="uq_app_usage_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    package_name: Mapped[str] = mapped_column(String(200))
    app_name: Mapped[str] = mapped_column(String(120))
    usage_date: Mapped[date] = mapped_column(Date, index=True)
    foreground_seconds: Mapped[int] = mapped_column(Integer, default=0)
    launch_count: Mapped[int] = mapped_column(Integer, default=0)


class CallRecord(Base):
    __tablename__ = "call_activity"
    __table_args__ = (
        CheckConstraint("direction in ('incoming','outgoing','missed')", name="ck_call_direction"),
        UniqueConstraint("device_id", "number", "occurred_at", "direction", name="uq_call_event"),
        Index("ix_call_device_time", "device_id", "occurred_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    number: Mapped[str] = mapped_column(String(40))
    contact_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    direction: Mapped[str] = mapped_column(String(10))
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    occurred_at: Mapped[datetime] = mapped_column(DateTime)


class SmsRecord(Base):
    __tablename__ = "sms_activity"
    __table_args__ = (
        CheckConstraint("direction in ('received','sent')", name="ck_sms_direction"),
        UniqueConstraint("device_id", "address", "occurred_at", "direction", name="uq_sms_event"),
        Index("ix_sms_device_time", "device_id", "occurred_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    address: Mapped[str] = mapped_column(String(40))
    contact_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    direction: Mapped[str] = mapped_column(String(10))
    body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime)


class NotificationEvent(Base):
    __tablename__ = "notification_events"
    __table_args__ = (
        UniqueConstraint("device_id", "package_name", "posted_at", "title", name="uq_notification_event"),
        Index("ix_notif_device_time", "device_id", "posted_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    package_name: Mapped[str] = mapped_column(String(200))
    app_name: Mapped[str] = mapped_column(String(120))
    title: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    posted_at: Mapped[datetime] = mapped_column(DateTime)


class LocationRecord(Base):
    __tablename__ = "location_records"
    __table_args__ = (
        CheckConstraint("latitude between -90 and 90 and longitude between -180 and 180", name="ck_location_range"),
        Index("ix_location_device_time", "device_id", "recorded_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    accuracy_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime)


class AccessCredential(Base):
    """One-time pairing codes used to attach a new phone to a parent account."""
    __tablename__ = "access_credentials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    code_hint: Mapped[str] = mapped_column(String(8))
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    label: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_by_type: Mapped[str] = mapped_column(String(10), default="user")
    created_by_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    used_device_id: Mapped[Optional[int]] = mapped_column(ForeignKey("devices.id", ondelete="SET NULL"), nullable=True)


class ScreenSession(Base):
    __tablename__ = "screen_sessions"
    __table_args__ = (CheckConstraint(
        "status in ('requested','active','declined','ended','expired')", name="ck_screen_status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(12), default="requested")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint("severity in ('info','warning','danger')", name="ck_alert_severity"),
        Index("ix_alerts_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    device_id: Mapped[Optional[int]] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), nullable=True)
    severity: Mapped[str] = mapped_column(String(10), default="info")
    kind: Mapped[str] = mapped_column(String(30))
    message: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_category_time", "category", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category: Mapped[str] = mapped_column(String(10), default="activity")  # activity | security
    actor_type: Mapped[str] = mapped_column(String(10))  # user | admin | device | system
    actor_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    actor_label: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    action: Mapped[str] = mapped_column(String(60))
    target_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    target_id: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class PlatformSetting(Base):
    __tablename__ = "platform_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(String(255))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PolicyVersion(Base):
    """Published Terms of Service / Privacy Policy versions. Rows are never edited after publishing."""
    __tablename__ = "policy_versions"
    __table_args__ = (
        UniqueConstraint("doc_type", "version", name="uq_policy_doc_version"),
        CheckConstraint("doc_type in ('terms','privacy')", name="ck_policy_doc_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    doc_type: Mapped[str] = mapped_column(String(10), index=True)
    version: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(150))
    body: Mapped[str] = mapped_column(Text)
    change_summary: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    material: Mapped[bool] = mapped_column(Boolean, default=True)  # material changes force re-acceptance
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)
    published_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    published_by: Mapped[Optional[int]] = mapped_column(ForeignKey("administrators.id", ondelete="SET NULL"), nullable=True)


class PolicyAcceptance(Base):
    """Append-only record of a user accepting a Terms version and a Privacy Policy version."""
    __tablename__ = "policy_acceptances"
    __table_args__ = (
        CheckConstraint("status in ('accepted')", name="ck_acceptance_status"),
        Index("ix_acceptance_user_time", "user_id", "accepted_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    terms_policy_id: Mapped[int] = mapped_column(ForeignKey("policy_versions.id"))
    privacy_policy_id: Mapped[int] = mapped_column(ForeignKey("policy_versions.id"))
    terms_version: Mapped[str] = mapped_column(String(20))
    privacy_version: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(10), default="accepted")
    accepted_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
