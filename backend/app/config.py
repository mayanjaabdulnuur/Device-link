"""Runtime configuration. Everything secret comes from environment variables."""
import logging
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = BASE_DIR / "frontend"
MIGRATIONS_DIR = BASE_DIR / "migrations"

log = logging.getLogger("devicelink")


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip() or "sqlite:///./devicelink.db"
    # Render (and Heroku-style) URLs start with postgres:// ; SQLAlchemy wants a driver name.
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


class Settings:
    def __init__(self) -> None:
        self.environment = os.getenv("ENVIRONMENT", "development").strip().lower()
        self.is_production = self.environment == "production"
        self.database_url = _database_url()
        self.public_base_url = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")

        secret = os.getenv("SECRET_KEY", "").strip()
        if not secret:
            if self.is_production:
                raise RuntimeError("SECRET_KEY must be set when ENVIRONMENT=production")
            secret = "dev-only-secret-change-me"
            log.warning("SECRET_KEY not set - using an insecure development key.")
        if self.is_production and (secret.startswith("change-me") or len(secret) < 24):
            raise RuntimeError("SECRET_KEY is a placeholder or too short. Use a random value of at least 24 characters.")
        self.secret_key = secret

        self.cookie_secure = _bool("COOKIE_SECURE", self.is_production)
        self.session_hours = int(os.getenv("SESSION_HOURS", "168"))
        self.short_session_hours = int(os.getenv("SHORT_SESSION_HOURS", "12"))
        self.admin_session_hours = int(os.getenv("ADMIN_SESSION_HOURS", "8"))
        self.device_online_seconds = int(os.getenv("DEVICE_ONLINE_SECONDS", "120"))
        self.rate_limit_enabled = _bool("RATE_LIMIT_ENABLED", True)

        # Initial administrator provisioning (never stored in frontend files).
        self.owner_email = os.getenv("OWNER_EMAIL", "").strip().lower()
        self.owner_password = os.getenv("OWNER_PASSWORD", "")
        self.owner_name = os.getenv("OWNER_NAME", "Owner").strip() or "Owner"

        # Optional SMTP for password recovery e-mails.
        # Shown inside the Terms and Privacy Policy. Set CONTACT_EMAIL before going public.
        self.contact_email = os.getenv("CONTACT_EMAIL", "").strip()
        self.operator_name = os.getenv("OPERATOR_NAME", "").strip() or "the operator of DEVICE LINK"

        self.smtp_host = os.getenv("SMTP_HOST", "").strip()
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user = os.getenv("SMTP_USER", "").strip()
        self.smtp_password = os.getenv("SMTP_PASSWORD", "")
        self.smtp_from = os.getenv("SMTP_FROM", "").strip()


settings = Settings()
