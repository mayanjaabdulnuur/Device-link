import time

from fastapi.testclient import TestClient

from backend.app.main import app
from .conftest import ACC, H, register_device


def bearer(info):
    return {"Authorization": f"Bearer {info['device_token']}"}


def now_ms():
    return int(time.time() * 1000)


def test_health_and_public_pages(client):
    assert client.get("/health").json()["status"] == "ok"
    for path in ("/", "/login", "/register", "/forgot-password", "/owner-console"):
        assert client.get(path).status_code == 200
    assert client.get("/nope").status_code == 404
    assert client.get("/api/nope").json()["detail"]


def test_security_headers(client):
    r = client.get("/")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"


def test_register_login_logout(client):
    c = TestClient(app)
    body = {"full_name": "Jane Doe", "email": "Jane@Example.com", "password": "Passw0rd99", "confirm_password": "Passw0rd99", **ACC}
    assert c.post("/api/auth/register", headers=H, json=body).status_code == 200
    assert c.get("/api/auth/me").json()["user"]["email"] == "jane@example.com"
    assert c.post("/api/auth/register", headers=H, json=body).status_code == 409
    assert c.post("/api/auth/logout", headers=H).status_code == 200
    assert c.get("/api/auth/me").status_code == 401
    assert c.post("/api/auth/login", headers=H, json={"email": "jane@example.com", "password": "wrong"}).status_code == 401
    assert c.post("/api/auth/login", headers=H, json={"email": "jane@example.com", "password": "Passw0rd99"}).status_code == 200


def test_validation_and_csrf(client):
    c = TestClient(app)
    r = c.post("/api/auth/register", headers=H, json={"full_name": "X Y", "email": "bad", "password": "Passw0rd99", **ACC})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    r = c.post("/api/auth/register", headers=H, json={"full_name": "X Y", "email": "a@b.co", "password": "short", **ACC})
    assert r.status_code == 422
    # state-changing cookie request without the custom header is rejected
    c.post("/api/auth/register", headers=H, json={"full_name": "Csrf User", "email": "csrf@example.com", "password": "Passw0rd99", **ACC})
    assert c.post("/api/auth/logout").status_code == 403


def test_password_reset_flow(client):
    c = TestClient(app)
    c.post("/api/auth/register", headers=H, json={"full_name": "Reset Me", "email": "reset@example.com", "password": "Passw0rd99", **ACC})
    r = c.post("/api/auth/forgot-password", json={"email": "reset@example.com"}).json()
    token = r["dev_reset_link"].split("token=")[1]
    assert c.post("/api/auth/forgot-password", json={"email": "nobody@example.com"}).json()["message"] == r["message"]
    assert c.post("/api/auth/reset-password", json={"token": token, "password": "BrandNew123"}).status_code == 200
    assert c.post("/api/auth/reset-password", json={"token": token, "password": "BrandNew123"}).status_code == 400
    assert c.post("/api/auth/login", headers=H, json={"email": "reset@example.com", "password": "BrandNew123"}).status_code == 200


def test_admin_separation(client, parent, owner):
    assert parent.get("/api/owner/stats").status_code == 401           # parent cookie is useless for admin
    assert TestClient(app).get("/api/owner/stats").status_code == 401  # anonymous too
    assert owner.get("/api/parent/overview").status_code == 401         # admin cookie is useless for parents
    s = owner.get("/api/owner/stats").json()
    assert s["parents"] >= 1 and "chart" in s
    bad = TestClient(app).post("/api/owner/login", headers=H, json={"email": "owner@example.com", "password": "nope"})
    assert bad.status_code == 401


def test_device_lifecycle_and_approval(client, parent, owner):
    code, info = register_device(parent)
    assert info["status"] == "pending" and info["device_id"].startswith("DL")
    assert info["device_url"].endswith("/device/" + info["device_id"])
    # the pairing code works only once
    again = TestClient(app).post("/api/devices/register", json={"pairing_code": code, "device_name": "X", "consent_acknowledged": True})
    assert again.status_code == 400
    # pending device cannot upload
    r = TestClient(app).post("/api/devices/status", headers=bearer(info), json={"battery_level": 50})
    assert r.status_code == 403 and r.json()["detail"] == "device_pending_approval"
    # admin approves
    assert owner.post(f"/api/owner/devices/{info['device_id']}/approve", headers=H).json()["status"] == "active"
    d = TestClient(app)
    assert d.post("/api/devices/status", headers=bearer(info), json={"battery_level": 72, "charging": False,
                  "storage_total": 128 * 2**30, "storage_free": 40 * 2**30, "network_type": "wifi"}).status_code == 200
    detail = parent.get(f"/api/parent/devices/{info['device_id']}").json()
    assert detail["battery_level"] == 72 and detail["online"] is True
    # suspend blocks the device
    owner.post(f"/api/owner/devices/{info['device_id']}/suspend", headers=H)
    r = d.post("/api/devices/status", headers=bearer(info), json={"battery_level": 70})
    assert r.status_code == 403 and r.json()["detail"] == "device_suspended"


def test_monitoring_consent_and_data(client, parent, owner):
    _, info = register_device(parent)
    owner.post(f"/api/owner/devices/{info['device_id']}/approve", headers=H)
    d, hdr, dev = TestClient(app), bearer(info), info["device_id"]
    calls = {"items": [{"number": "+256700000001", "direction": "incoming", "duration_seconds": 30, "occurred_at": now_ms()}]}
    # sensitive feature is off until the phone enables it
    assert d.post("/api/devices/calls", headers=hdr, json=calls).json()["skipped"] == "feature_disabled"
    d.post("/api/devices/permissions", headers=hdr, json={"features": {"calls": True, "sms": True, "location": True, "app_usage": True, "notifications": True}})
    assert d.post("/api/devices/calls", headers=hdr, json=calls).json()["accepted"] == 1
    assert d.post("/api/devices/calls", headers=hdr, json=calls).json()["accepted"] == 0  # de-duplicated
    d.post("/api/devices/sms", headers=hdr, json={"items": [{"address": "Mom", "direction": "received", "body": "Call me", "occurred_at": now_ms()}]})
    d.post("/api/devices/location", headers=hdr, json={"items": [{"latitude": 0.3476, "longitude": 32.5825, "accuracy_m": 12, "recorded_at": now_ms()}]})
    d.post("/api/devices/notifications", headers=hdr, json={"items": [{"package_name": "com.x", "app_name": "X", "title": "<b>Hi</b>", "posted_at": now_ms()}]})
    d.post("/api/devices/usage", headers=hdr, json={"items": [{"package_name": "com.whatsapp", "app_name": "WhatsApp", "usage_date": time.strftime("%Y-%m-%d", time.gmtime()), "foreground_seconds": 4800, "launch_count": 9}]})
    assert parent.get(f"/api/parent/devices/{dev}/calls").json()["items"][0]["direction"] == "incoming"
    assert parent.get(f"/api/parent/devices/{dev}/sms").json()["items"][0]["body"] == "Call me"
    assert parent.get(f"/api/parent/devices/{dev}/locations").json()["items"][0]["latitude"] == 0.3476
    assert parent.get(f"/api/parent/devices/{dev}/apps").json()["items"][0]["seconds"] == 4800
    assert parent.get("/api/parent/reports/usage?days=7").json()["total_seconds"] >= 4800
    # parent switches calls off -> no more data
    parent.put(f"/api/parent/devices/{dev}/monitoring", headers=H, json={"feature": "calls", "enabled": False})
    more = {"items": [{"number": "+256700000002", "direction": "missed", "occurred_at": now_ms()}]}
    assert d.post("/api/devices/calls", headers=hdr, json=more).json()["skipped"] == "feature_disabled"


def test_parent_isolation(client, parent):
    _, info = register_device(parent)
    other = TestClient(app)
    other.post("/api/auth/register", headers=H, json={"full_name": "Other Parent", "email": "other@example.com", "password": "Passw0rd99", **ACC})
    dev = info["device_id"]
    assert other.get(f"/api/parent/devices/{dev}").status_code == 404
    assert other.get(f"/api/parent/devices/{dev}/calls").status_code == 404
    assert other.delete(f"/api/parent/devices/{dev}", headers=H).status_code == 404
    assert other.get(f"/device/{dev}", follow_redirects=False).status_code == 404
    assert TestClient(app).get(f"/device/{dev}", follow_redirects=False).status_code == 303
    assert parent.get(f"/device/{dev}", follow_redirects=False).status_code == 200
    assert dev not in [x["device_id"] for x in other.get("/api/parent/devices").json()["devices"]]


def test_credentials_expiry_revoke(client, parent, owner):
    code = parent.post("/api/parent/pairing-codes", headers=H, json={"expires_hours": 1, "confirm_authorised": True}).json()
    cid = code["credential"]["id"]
    assert parent.delete(f"/api/parent/pairing-codes/{cid}", headers=H).status_code == 200
    r = TestClient(app).post("/api/devices/register", json={"pairing_code": code["code"], "device_name": "Late", "consent_acknowledged": True})
    assert r.status_code == 400
    # admin can issue codes too
    uid = [p for p in owner.get("/api/owner/parents").json()["items"] if p["email"] == parent.email][0]["id"]
    made = owner.post("/api/owner/credentials", headers=H, json={"user_id": uid, "expires_hours": 2}).json()
    assert made["credential"]["status"] == "active"
    assert owner.delete(f"/api/owner/credentials/{made['credential']['id']}", headers=H).status_code == 200


def test_admin_parent_suspension_and_logs(client, parent, owner):
    uid = [p for p in owner.get("/api/owner/parents").json()["items"] if p["email"] == parent.email][0]["id"]
    owner.patch(f"/api/owner/parents/{uid}", headers=H, json={"is_active": False})
    assert parent.get("/api/auth/me").status_code == 401
    owner.patch(f"/api/owner/parents/{uid}", headers=H, json={"is_active": True})
    logs = owner.get("/api/owner/logs?category=security").json()["items"]
    assert any(x["action"] == "parent.suspended" for x in logs)
    assert owner.put("/api/owner/settings", headers=H, json={"settings": {"low_battery_threshold": "20"}}).status_code == 200
    assert owner.put("/api/owner/settings", headers=H, json={"settings": {"bogus": "1"}}).status_code == 422


def test_websockets(client, parent, owner):
    _, info = register_device(parent)
    owner.post(f"/api/owner/devices/{info['device_id']}/approve", headers=H)
    cookie = "; ".join(f"{k}={v}" for k, v in parent.cookies.items())
    with TestClient(app).websocket_connect("/ws/parent", headers={"cookie": cookie}) as pws:
        assert pws.receive_json()["type"] == "ready"
        with TestClient(app).websocket_connect("/ws/device") as dws:
            dws.send_json({"type": "auth", "token": info["device_token"]})
            ready = dws.receive_json()
            assert ready["type"] == "ready" and ready["device_id"] == info["device_id"]
            assert pws.receive_json()["online"] is True
            dws.send_json({"type": "ping"})
            assert dws.receive_json()["type"] == "pong"
    # bad token and anonymous parent are refused
    with TestClient(app).websocket_connect("/ws/device") as bad:
        bad.send_json({"type": "auth", "token": "nope"})
        assert bad.receive_json()["type"] == "error"
