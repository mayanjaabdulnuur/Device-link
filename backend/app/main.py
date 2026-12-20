"""DEVICE LINK - FastAPI application entry point."""
import asyncio
import logging
import re
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import models as m
from .bootstrap import provision_admin
from .config import FRONTEND_DIR, MIGRATIONS_DIR, settings
from .database import SessionLocal, get_db
from .deps import optional_user
from .migrate import run_migrations
from .routers import admin, auth, devices, legal, parent, realtime
from .policies import has_accepted_current, seed_policies
from .services import purge_old_data, seed_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("devicelink")


REQUIRED_FILES = [
    "pages/index.html", "pages/auth.html", "pages/404.html", "pages/dashboard.html", "pages/device.html",
    "pages/owner.html", "pages/legal.html", "static/css/base.css", "static/css/site.css", "static/img/logo.svg",
    "static/js/common.js", "static/js/auth.js", "static/js/dashboard.js", "static/js/device.js",
    "static/js/owner.js", "static/js/landing.js", "static/js/legal.js"]


def check_installation() -> None:
    """Fails at startup with a clear message when the repository layout is wrong."""
    missing = [f"frontend/{f}" for f in REQUIRED_FILES if not (FRONTEND_DIR / f).is_file()]
    if not (MIGRATIONS_DIR / "0001_initial.py").is_file():
        missing.append("migrations/0001_initial.py")
    if missing:
        raise RuntimeError("DEVICE LINK installation is incomplete. Missing: " + ", ".join(missing) +
                           ". Check that the repository root contains the folders backend/, frontend/ and migrations/.")


check_installation()


async def _maintenance() -> None:
    while True:
        await asyncio.sleep(6 * 3600)
        try:
            with SessionLocal() as db:
                await asyncio.get_running_loop().run_in_executor(None, purge_old_data, db)
        except Exception as exc:  # pragma: no cover
            log.error("Maintenance failed: %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    applied = run_migrations()
    if applied:
        log.info("Applied migrations: %s", ", ".join(applied))
    with SessionLocal() as db:
        seed_settings(db)
        seed_policies(db)
        provision_admin(db)
        purge_old_data(db)
    task = asyncio.create_task(_maintenance())
    yield
    task.cancel()


app = FastAPI(
    title="DEVICE LINK", version="1.0.0", lifespan=lifespan,
    docs_url=None if settings.is_production else "/api/docs",
    redoc_url=None, openapi_url=None if settings.is_production else "/api/openapi.json")

for r in (auth.router, legal.router, parent.router, admin.router, devices.router, realtime.router):
    app.include_router(r)

app.mount("/static", StaticFiles(directory=FRONTEND_DIR / "static"), name="static")

_CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "font-src 'self'; connect-src 'self' ws: wss:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    h = response.headers
    h["Content-Security-Policy"] = _CSP
    h["X-Content-Type-Options"] = "nosniff"
    h["X-Frame-Options"] = "DENY"
    h["Referrer-Policy"] = "same-origin"
    h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if settings.cookie_secure:
        h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith("/api/") or request.url.path in ("/owner-console",):
        h["Cache-Control"] = "no-store"
        h["X-Robots-Tag"] = "noindex"
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(_request: Request, exc: RequestValidationError):
    err = exc.errors()[0]
    msg = str(err.get("msg", "Invalid input")).removeprefix("Value error, ")
    field = ".".join(str(p) for p in err.get("loc", []) if p not in ("body", "query"))
    if field and not msg.lower().startswith(("password", "enter", "passwords", "choose", "direction")):
        msg = f"{field}: {msg}"
    return JSONResponse({"detail": msg}, status_code=422)


def _page(name: str, status: int = 200) -> FileResponse:
    return FileResponse(FRONTEND_DIR / "pages" / name, status_code=status, headers={"Cache-Control": "no-store"})


@app.exception_handler(StarletteHTTPException)
async def http_handler(request: Request, exc: StarletteHTTPException):
    if request.url.path.startswith(("/api/", "/ws/")) or exc.status_code != 404:
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=getattr(exc, "headers", None))
    return _page("404.html", 404)


# ------------------------------------------------------------------ health
@app.get("/health")
@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "version": app.version}


# ------------------------------------------------------------------- pages
@app.get("/", include_in_schema=False)
def home():
    return _page("index.html")


for _route in ("/login", "/register", "/forgot-password", "/reset-password", "/accept-terms"):
    app.add_api_route(_route, lambda: _page("auth.html"), methods=["GET"], include_in_schema=False)
for _route in ("/terms", "/privacy"):
    app.add_api_route(_route, lambda: _page("legal.html"), methods=["GET"], include_in_schema=False)


@app.get("/dashboard", include_in_schema=False)
def dashboard(request: Request, db: Session = Depends(get_db)):
    if not optional_user(request, db):
        return RedirectResponse("/login?next=/dashboard", status_code=303)
    if not has_accepted_current(db, user.id):
        return RedirectResponse("/accept-terms?next=/dashboard", status_code=303)
    return _page("dashboard.html")


@app.get("/owner-console", include_in_schema=False)
def owner_console():
    return _page("owner.html")


@app.get("/device/{code}", include_in_schema=False)
def device_page(code: str, request: Request, db: Session = Depends(get_db)):
    if not re.fullmatch(r"DL\d{6,}", code.upper()):
        return _page("404.html", 404)
    user = optional_user(request, db)
    if not user:
        return RedirectResponse(f"/login?next=/device/{code.upper()}", status_code=303)
    if not has_accepted_current(db, user.id):
        return RedirectResponse(f"/accept-terms?next=/device/{code.upper()}", status_code=303)
    owns = db.scalar(select(m.DeviceOwnership.id).join(m.Device, m.Device.id == m.DeviceOwnership.device_id).where(
        m.Device.device_code == code.upper(), m.DeviceOwnership.user_id == user.id))
    if not owns:
        return _page("404.html", 404)  # same answer whether the device exists or not
    return _page("device.html")
