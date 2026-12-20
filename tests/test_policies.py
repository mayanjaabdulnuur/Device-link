"""Terms of Service / Privacy Policy: acceptance, versioning, enforcement."""
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app import models as m
from backend.app.database import SessionLocal
from backend.app.main import app
from backend.app.security import hash_password
from .conftest import ACC, H

PW = "Passw0rd99"


def email():
    return f"u{uuid.uuid4().hex[:8]}@example.com"


def reg(c, **over):
    body = {"full_name": "Policy Tester", "email": email(), "password": PW, "confirm_password": PW, **ACC}
    body.update(over)
    return c.post("/api/auth/register", headers=H, json=body), body


def publish(owner, doc, version, material=True, summary="Changed something."):
    return owner.post("/api/owner/policies", headers=H, json={
        "doc_type": doc, "version": version, "title": "Terms of Service" if doc == "terms" else "Privacy Policy",
        "body": "## 1. Test\n\n" + ("Updated legal text. " * 30), "change_summary": summary, "material": material})


def test_policy_pages_and_api_public(client):
    for path in ("/terms", "/privacy", "/accept-terms"):
        assert client.get(path).status_code == 200
    cur = client.get("/api/policies/current").json()
    assert cur["terms"]["version"] and cur["privacy"]["version"]
    for doc in ("terms", "privacy"):
        d = client.get(f"/api/policies/{doc}").json()
        assert d["is_current"] and len(d["body"]) > 2000 and "{{" not in d["body"]
    assert client.get("/api/policies/cookies").status_code == 404
    html = client.get("/").text
    assert 'href="/terms"' in html and 'href="/privacy"' in html


def test_register_requires_both_acceptances(client):
    c = TestClient(app)
    for flags in ({}, {"accept_terms": True}, {"accept_privacy": True}, {"accept_terms": True, "accept_privacy": False}):
        body = {"full_name": "No Accept", "email": email(), "password": PW, **flags}
        r = c.post("/api/auth/register", headers=H, json=body)
        assert r.status_code == 422, flags
        assert "Terms of Service" in r.json()["detail"]
    assert c.get("/api/auth/me").status_code == 401  # nothing was created / no session


def test_register_with_acceptance_records_versions(client):
    c = TestClient(app)
    r, body = reg(c)
    assert r.status_code == 200
    me = c.get("/api/auth/me").json()
    assert me["policy_accepted"] is True and me["acceptance"]["terms_version"] == "1.0"
    with SessionLocal() as db:
        uid = db.query(m.User).filter_by(email=body["email"]).one().id
        recs = db.query(m.PolicyAcceptance).filter_by(user_id=uid).all()
        assert len(recs) == 1 and recs[0].status == "accepted" and recs[0].accepted_at and recs[0].ip is not None
    assert c.get("/api/parent/overview").status_code == 200
    # stale version numbers are refused
    r2, _ = reg(TestClient(app), terms_version="0.1")
    assert r2.status_code == 409


def test_existing_user_without_acceptance_is_blocked_until_accepting(client):
    addr = email()
    with SessionLocal() as db:  # a legacy account created before policies existed
        db.add(m.User(full_name="Legacy User", email=addr, password_hash=hash_password(PW)))
        db.commit()
    c = TestClient(app)
    assert c.post("/api/auth/login", headers=H, json={"email": addr, "password": PW}).status_code == 200
    me = c.get("/api/auth/me").json()
    assert me["policy_accepted"] is False and me["acceptance"] is None
    for path in ("/api/parent/overview", "/api/parent/devices", "/api/parent/alerts", "/api/parent/pairing-codes"):
        r = c.get(path)
        assert r.status_code == 403 and r.json()["detail"] == "policy_acceptance_required", path
    assert c.get("/dashboard", follow_redirects=False).headers["location"].startswith("/accept-terms")
    assert c.get("/device/DL000001", follow_redirects=False).headers["location"].startswith("/accept-terms")
    # accepting only one document is not enough
    assert c.post("/api/auth/accept-policies", headers=H, json={"accept_terms": True}).status_code == 422
    r = c.post("/api/auth/accept-policies", headers=H, json=ACC)
    assert r.status_code == 200 and r.json()["already"] is False
    assert c.get("/api/parent/overview").status_code == 200
    assert c.get("/dashboard", follow_redirects=False).status_code == 200
    # accepting again does not create duplicate records ("do not ask repeatedly")
    assert c.post("/api/auth/accept-policies", headers=H, json=ACC).json()["already"] is True
    with SessionLocal() as db:
        uid = db.query(m.User).filter_by(email=addr).one().id
        assert db.query(m.PolicyAcceptance).filter_by(user_id=uid).count() == 1


def test_new_material_version_forces_reacceptance_and_keeps_history(client, owner):
    c = TestClient(app)
    r, body = reg(c)
    assert r.status_code == 200 and c.get("/api/parent/overview").status_code == 200
    assert publish(owner, "privacy", "1.%d" % (uuid.uuid4().int % 100000)).status_code == 200
    assert c.get("/api/parent/overview").status_code == 403
    cur = c.get("/api/policies/current").json()
    assert cur["privacy"]["change_summary"] == "Changed something."
    # a version number the user never saw is rejected
    assert c.post("/api/auth/accept-policies", headers=H, json={**ACC, "privacy_version": "0.0.1"}).status_code == 409
    assert c.post("/api/auth/accept-policies", headers=H, json={**ACC, "privacy_version": cur["privacy"]["version"]}).status_code == 200
    assert c.get("/api/parent/overview").status_code == 200
    with SessionLocal() as db:
        uid = db.query(m.User).filter_by(email=body["email"]).one().id
        versions = [a.privacy_version for a in db.query(m.PolicyAcceptance).filter_by(user_id=uid).order_by(m.PolicyAcceptance.id)]
        assert versions[0] == "1.0" and len(versions) == 2  # history preserved
    # new users accept the newest version at registration
    c2 = TestClient(app)
    assert reg(c2)[0].status_code == 200
    assert c2.get("/api/auth/me").json()["acceptance"]["privacy_version"] == cur["privacy"]["version"]


def test_minor_change_does_not_force_reacceptance(client, owner):
    c = TestClient(app)
    assert reg(c)[0].status_code == 200
    assert publish(owner, "terms", "1.0.%d" % (uuid.uuid4().int % 100000), material=False, summary="Typo fix").status_code == 200
    assert c.get("/api/parent/overview").status_code == 200


def test_acceptance_records_cannot_be_changed_by_users(client):
    c = TestClient(app)
    reg(c)
    # profile endpoint ignores acceptance fields; there is no endpoint to edit or delete records
    r = c.patch("/api/auth/me", headers=H, json={"full_name": "New Name", "terms_version": "9.9", "accept_terms": False})
    assert r.status_code == 200
    me = c.get("/api/auth/me").json()
    assert me["acceptance"]["terms_version"] != "9.9" and me["policy_accepted"] is True
    for method in ("put", "patch", "delete"):
        assert getattr(c, method)("/api/auth/accept-policies", headers=H).status_code == 405
    # anonymous callers cannot accept for anyone
    assert TestClient(app).post("/api/auth/accept-policies", headers=H, json=ACC).status_code == 401
    # accepting needs the CSRF header like every other state change
    assert c.post("/api/auth/accept-policies", json=ACC).status_code == 403


def test_policy_admin_controls_are_protected(client, parent, owner):
    body = {"doc_type": "terms", "version": "7.7", "title": "Terms of Service", "body": "x" * 300, "material": True}
    assert parent.post("/api/owner/policies", headers=H, json=body).status_code == 401
    assert TestClient(app).get("/api/owner/policies").status_code == 401
    listing = owner.get("/api/owner/policies").json()
    assert listing["items"] and "users_pending" in listing["stats"]
    dup = owner.post("/api/owner/policies", headers=H, json={**body, "version": "1.0"})
    assert dup.status_code == 422 and "cannot be edited" in dup.json()["detail"]
    assert owner.post("/api/owner/policies", headers=H, json={**body, "version": "bad"}).status_code == 422
    assert owner.post("/api/owner/policies", headers=H, json={**body, "doc_type": "cookies"}).status_code == 422


def test_pairing_requires_authorisation_confirmation(client, parent):
    r = parent.post("/api/parent/pairing-codes", headers=H, json={"expires_hours": 1})
    assert r.status_code == 422 and "parent or legal guardian" in r.json()["detail"]
    r = parent.post("/api/parent/pairing-codes", headers=H, json={"expires_hours": 1, "confirm_authorised": False})
    assert r.status_code == 422
    ok = parent.post("/api/parent/pairing-codes", headers=H, json={"expires_hours": 1, "confirm_authorised": True})
    assert ok.status_code == 200


def test_device_requires_user_consent_acknowledgement(client, parent):
    code = parent.post("/api/parent/pairing-codes", headers=H, json={"confirm_authorised": True}).json()["code"]
    anon = TestClient(app)
    r = anon.post("/api/devices/register", json={"pairing_code": code, "device_name": "Phone"})
    assert r.status_code == 422 and "acknowledge" in r.json()["detail"]
    ok = anon.post("/api/devices/register", json={"pairing_code": code, "device_name": "Phone", "consent_acknowledged": True})
    assert ok.status_code == 200  # the code was not burnt by the rejected attempt


def test_account_deletion_removes_acceptances(client):
    c = TestClient(app)
    r, body = reg(c)
    assert c.post("/api/auth/delete-account", headers=H, json={"password": "wrong"}).status_code == 400
    assert c.post("/api/auth/delete-account", headers=H, json={"password": PW}).status_code == 200
    assert c.get("/api/auth/me").status_code == 401
    with SessionLocal() as db:
        assert db.query(m.User).filter_by(email=body["email"]).count() == 0
        assert db.query(m.PolicyAcceptance).filter(~m.PolicyAcceptance.user_id.in_(select(m.User.id))).count() == 0


def test_websocket_refused_without_acceptance(client):
    addr = email()
    with SessionLocal() as db:
        db.add(m.User(full_name="Legacy WS", email=addr, password_hash=hash_password(PW)))
        db.commit()
    c = TestClient(app)
    c.post("/api/auth/login", headers=H, json={"email": addr, "password": PW})
    cookie = "; ".join(f"{k}={v}" for k, v in c.cookies.items())
    try:
        with TestClient(app).websocket_connect("/ws/parent", headers={"cookie": cookie}) as ws:
            ws.receive_json()
        raise AssertionError("socket should have been refused")
    except Exception as exc:  # starlette raises WebSocketDisconnect on refusal
        assert "AssertionError" not in type(exc).__name__


def test_legal_pages_are_responsive_markup(client):
    html = client.get("/terms").text
    assert 'name="viewport"' in html and "legal.js" in html
    css = (Path(__file__).resolve().parents[1] / "frontend/static/css/site.css").read_text()
    assert "@media (max-width:860px)" in css and ".legal-wrap" in css
