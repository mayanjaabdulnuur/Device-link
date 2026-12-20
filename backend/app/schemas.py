"""Request validation (Pydantic v2). Timestamps from devices are epoch milliseconds."""
import re
from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from .security import validate_password_strength

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
EPOCH_MS_MAX = 4_102_444_800_000  # year 2100


def _clean_email(v: str) -> str:
    v = v.strip().lower()
    if len(v) > 255 or not _EMAIL_RE.match(v):
        raise ValueError("Enter a valid email address")
    return v


class _Email(BaseModel):
    email: str

    @field_validator("email")
    @classmethod
    def _v_email(cls, v):
        return _clean_email(v)


class RegisterIn(_Email):
    full_name: str = Field(min_length=2, max_length=120)
    password: str
    confirm_password: Optional[str] = None
    account_type: str = "parent"
    accept_terms: bool = False
    accept_privacy: bool = False
    terms_version: Optional[str] = Field(default=None, max_length=20)
    privacy_version: Optional[str] = Field(default=None, max_length=20)

    @field_validator("full_name")
    @classmethod
    def _name(cls, v):
        return " ".join(v.split())

    @field_validator("password")
    @classmethod
    def _pw(cls, v):
        validate_password_strength(v)
        return v

    @field_validator("account_type")
    @classmethod
    def _type(cls, v):
        if v not in ("parent", "individual"):
            raise ValueError("Choose parent/guardian or individual user")
        return v

    @model_validator(mode="after")
    def _match(self):
        if self.confirm_password is not None and self.confirm_password != self.password:
            raise ValueError("Passwords do not match")
        if not (self.accept_terms and self.accept_privacy):
            raise ValueError("You must agree to both the Terms of Service and the Privacy Policy to create an account.")
        return self


class AcceptPoliciesIn(BaseModel):
    accept_terms: bool = False
    accept_privacy: bool = False
    terms_version: Optional[str] = Field(default=None, max_length=20)
    privacy_version: Optional[str] = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def _both(self):
        if not (self.accept_terms and self.accept_privacy):
            raise ValueError("You must agree to both the Terms of Service and the Privacy Policy to continue.")
        return self


class DeleteAccountIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class PolicyPublishIn(BaseModel):
    doc_type: str
    version: str = Field(min_length=1, max_length=20)
    title: str = Field(min_length=3, max_length=150)
    body: str = Field(min_length=200, max_length=60000)
    change_summary: Optional[str] = Field(default=None, max_length=500)
    material: bool = True


class LoginIn(_Email):
    password: str = Field(min_length=1, max_length=128)
    remember: bool = False


class ForgotIn(_Email):
    pass


class ResetIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str

    @field_validator("password")
    @classmethod
    def _pw(cls, v):
        validate_password_strength(v)
        return v


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _pw(cls, v):
        validate_password_strength(v)
        return v


class ProfileIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)


class PairingCodeIn(BaseModel):
    label: Optional[str] = Field(default=None, max_length=80)
    expires_hours: int = Field(default=24, ge=1, le=168)
    confirm_authorised: bool = False

    @model_validator(mode="after")
    def _authorised(self):
        if not self.confirm_authorised:
            raise ValueError("Confirm that you own this device or are its parent or legal guardian, and that the person who uses it knows about and agrees to the installation.")
        return self


class AdminCredentialIn(BaseModel):
    user_id: int
    label: Optional[str] = Field(default=None, max_length=80)
    expires_hours: int = Field(default=24, ge=1, le=720)


class DeviceUpdateIn(BaseModel):
    label: str = Field(min_length=1, max_length=80)


class MonitoringToggleIn(BaseModel):
    feature: str
    enabled: bool


class ParentUpdateIn(BaseModel):
    is_active: bool


class SettingsIn(BaseModel):
    settings: dict


# ---------------- device-facing ----------------

class DeviceRegisterIn(BaseModel):
    pairing_code: str = Field(min_length=6, max_length=20)
    # The app sets this only after it has shown the person using the phone what DEVICE LINK collects.
    consent_acknowledged: bool = False
    device_name: str = Field(default="Android device", max_length=120)
    manufacturer: Optional[str] = Field(default=None, max_length=80)
    model: Optional[str] = Field(default=None, max_length=80)
    android_version: Optional[str] = Field(default=None, max_length=20)
    sdk_int: Optional[int] = Field(default=None, ge=1, le=100)
    app_version: Optional[str] = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def _consent(self):
        if not self.consent_acknowledged:
            raise ValueError("The person using the phone must be shown what DEVICE LINK collects and acknowledge it before the device can connect.")
        return self


class DeviceInfoIn(BaseModel):
    device_name: Optional[str] = Field(default=None, max_length=120)
    manufacturer: Optional[str] = Field(default=None, max_length=80)
    model: Optional[str] = Field(default=None, max_length=80)
    android_version: Optional[str] = Field(default=None, max_length=20)
    sdk_int: Optional[int] = Field(default=None, ge=1, le=100)
    app_version: Optional[str] = Field(default=None, max_length=20)


class StatusIn(BaseModel):
    battery_level: Optional[int] = Field(default=None, ge=0, le=100)
    charging: Optional[bool] = None
    storage_total: Optional[int] = Field(default=None, ge=0)
    storage_free: Optional[int] = Field(default=None, ge=0)
    network_type: Optional[str] = Field(default=None, max_length=20)
    network_name: Optional[str] = Field(default=None, max_length=80)


class UsageItem(BaseModel):
    package_name: str = Field(min_length=1, max_length=200)
    app_name: str = Field(min_length=1, max_length=120)
    usage_date: date
    foreground_seconds: int = Field(ge=0, le=86400)
    launch_count: int = Field(default=0, ge=0, le=100000)


class UsageIn(BaseModel):
    items: List[UsageItem] = Field(max_length=500)


class CallItem(BaseModel):
    number: str = Field(min_length=1, max_length=40)
    contact_name: Optional[str] = Field(default=None, max_length=120)
    direction: str
    duration_seconds: int = Field(default=0, ge=0, le=86400)
    occurred_at: int = Field(ge=0, le=EPOCH_MS_MAX)

    @field_validator("direction")
    @classmethod
    def _d(cls, v):
        if v not in ("incoming", "outgoing", "missed"):
            raise ValueError("direction must be incoming, outgoing or missed")
        return v


class CallsIn(BaseModel):
    items: List[CallItem] = Field(max_length=500)


class SmsItem(BaseModel):
    address: str = Field(min_length=1, max_length=40)
    contact_name: Optional[str] = Field(default=None, max_length=120)
    direction: str
    body: Optional[str] = Field(default=None, max_length=2000)
    occurred_at: int = Field(ge=0, le=EPOCH_MS_MAX)

    @field_validator("direction")
    @classmethod
    def _d(cls, v):
        if v not in ("received", "sent"):
            raise ValueError("direction must be received or sent")
        return v


class SmsIn(BaseModel):
    items: List[SmsItem] = Field(max_length=500)


class NotificationItem(BaseModel):
    package_name: str = Field(min_length=1, max_length=200)
    app_name: str = Field(min_length=1, max_length=120)
    title: Optional[str] = Field(default=None, max_length=200)
    text: Optional[str] = Field(default=None, max_length=1000)
    posted_at: int = Field(ge=0, le=EPOCH_MS_MAX)


class NotificationsIn(BaseModel):
    items: List[NotificationItem] = Field(max_length=500)


class LocationItem(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy_m: Optional[float] = Field(default=None, ge=0, le=100000)
    recorded_at: int = Field(ge=0, le=EPOCH_MS_MAX)


class LocationsIn(BaseModel):
    items: List[LocationItem] = Field(max_length=200)


class DevicePermissionsIn(BaseModel):
    """Which features the person using the phone has switched on (and Android allows)."""
    features: dict


class ScreenRespondIn(BaseModel):
    approve: bool
