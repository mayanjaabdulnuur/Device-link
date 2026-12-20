"""WebSocket endpoints: /ws/parent (dashboards) and /ws/device (Android app)."""
import asyncio
import json
from urllib.parse import urlparse

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from .. import models as m
from ..database import SessionLocal
from ..deps import USER_COOKIE, device_from_token
from ..policies import has_accepted_current
from ..security import hash_token
from ..services import config_for_device, end_sessions, feature_allowed, owner_ids, touch_session
from ..ws import manager

router = APIRouter()
MAX_FRAME_CHARS = 600_000


def _origin_ok(ws: WebSocket) -> bool:
    """Blocks cross-site WebSocket hijacking for browser clients."""
    origin = ws.headers.get("origin")
    if not origin:
        return True  # non-browser client (Android app)
    host = ws.headers.get("x-forwarded-host") or ws.headers.get("host", "")
    return urlparse(origin).netloc == host


def _parent_for_cookie(token: str):
    with SessionLocal() as db:
        s = db.scalar(select(m.AuthSession).where(
            m.AuthSession.token_hash == hash_token(token), m.AuthSession.subject_type == "user"))
        if not s or s.revoked or s.expires_at <= m.utcnow():
            return None
        user = db.get(m.User, s.subject_id)
        if not user or not user.is_active or not has_accepted_current(db, user.id):
            return None
        return user.id


@router.websocket("/ws/parent")
async def parent_socket(ws: WebSocket):
    if not _origin_ok(ws):
        await ws.close(code=4403)
        return
    token = ws.cookies.get(USER_COOKIE)
    user_id = await run_in_threadpool(_parent_for_cookie, token) if token else None
    if not user_id:
        await ws.close(code=4401)
        return
    await ws.accept()
    manager.add_parent(user_id, ws)
    try:
        await ws.send_json({"type": "ready"})
        while True:
            msg = await ws.receive_text()
            if msg == "ping":
                await ws.send_text("pong")
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        manager.remove_parent(user_id, ws)


# ------------------------------------------------------------------ device
def _device_connect(token: str, ip: str):
    with SessionLocal() as db:
        try:
            device = device_from_token(db, token)
        except Exception:
            return None, "invalid_token"
        if device.status != "active":
            return None, f"device_{device.status}"
        touch_session(db, device, ip, "ws")
        db.commit()
        return (device.id, device.device_code, device.name, owner_ids(db, device.id), config_for_device(db, device.id)), None


def _device_disconnect(device_id: int):
    with SessionLocal() as db:
        end_sessions(db, device_id)
        device = db.get(m.Device, device_id)
        if device:
            device.last_seen_at = m.utcnow()
        db.commit()
        return owner_ids(db, device_id)


def _device_ping(device_id: int):
    with SessionLocal() as db:
        device = db.get(m.Device, device_id)
        if device and device.status == "active":
            touch_session(db, device, device.last_ip, "ws")
            db.commit()


def _screen_lookup(device_id: int, session_id):
    """Returns the requesting parent's id if the session is active for this device."""
    with SessionLocal() as db:
        s = db.get(m.ScreenSession, session_id) if isinstance(session_id, int) else None
        if s and s.device_id == device_id and s.status == "active" and feature_allowed(db, device_id, "screen_share"):
            return s.requested_by
    return None


def _screen_end(device_id: int, session_id):
    with SessionLocal() as db:
        s = db.get(m.ScreenSession, session_id) if isinstance(session_id, int) else None
        if s and s.device_id == device_id and s.status in ("active", "requested"):
            s.status, s.ended_at = "ended", m.utcnow()
            db.commit()
            return s.requested_by
    return None


@router.websocket("/ws/device")
async def device_socket(ws: WebSocket):
    await ws.accept()
    device_id = None
    try:
        first = json.loads(await asyncio.wait_for(ws.receive_text(), timeout=10))
        if first.get("type") != "auth" or not isinstance(first.get("token"), str):
            await ws.close(code=4401)
            return
        ip = ws.client.host if ws.client else None
        info, error = await run_in_threadpool(_device_connect, first["token"], ip)
        if error:
            await ws.send_json({"type": "error", "reason": error})
            await ws.close(code=4403)
            return
        device_id, code, name, owners, config = info
        manager.add_device(device_id, ws)
        await ws.send_json({"type": "ready", "device_id": code, "config": config})
        await manager.publish(owners, {"type": "device_status", "device": code, "online": True})

        while True:
            data = json.loads(await ws.receive_text())
            kind = data.get("type")
            if kind == "ping":
                await run_in_threadpool(_device_ping, device_id)
                await ws.send_json({"type": "pong"})
            elif kind == "screen_frame":
                frame = data.get("data")
                if not isinstance(frame, str) or len(frame) > MAX_FRAME_CHARS:
                    continue
                parent_id = await run_in_threadpool(_screen_lookup, device_id, data.get("session_id"))
                if parent_id:
                    await manager.publish([parent_id], {"type": "screen_frame", "device": code,
                                                        "session_id": data["session_id"], "data": frame})
            elif kind == "screen_end":
                parent_id = await run_in_threadpool(_screen_end, device_id, data.get("session_id"))
                if parent_id:
                    await manager.publish([parent_id], {"type": "screen_status", "device": code,
                                                        "session_id": data.get("session_id"), "status": "ended"})
    except (WebSocketDisconnect, asyncio.TimeoutError, json.JSONDecodeError):
        pass
    except Exception:
        pass
    finally:
        if device_id is not None:
            manager.remove_device(device_id, ws)
            if not manager.is_connected(device_id):
                owners = await run_in_threadpool(_device_disconnect, device_id)
                await manager.publish(owners, {"type": "device_status", "device": code, "online": False})
