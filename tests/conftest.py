import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.update({
    "DATABASE_URL": f"sqlite:///{_tmp}/test.db", "ENVIRONMENT": "development", "SECRET_KEY": "test-secret",
    "RATE_LIMIT_ENABLED": "false", "OWNER_EMAIL": "owner@example.com", "OWNER_PASSWORD": "OwnerPass12345",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.app.main import app  # noqa: E402

H = {"X-Requested-With": "DeviceLink"}
ACC = {"accept_terms": True, "accept_privacy": True}


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def new_session():
    return TestClient(app)


@pytest.fixture()
def parent(client):
    """A fresh logged-in parent with its own cookie jar."""
    import uuid
    c = TestClient(app)
    email = f"p{uuid.uuid4().hex[:8]}@example.com"
    r = c.post("/api/auth/register", headers=H, json={
        "full_name": "Test Parent", "email": email, "password": "Passw0rdTest", "confirm_password": "Passw0rdTest", **ACC})
    assert r.status_code == 200, r.text
    c.email = email
    return c


@pytest.fixture()
def owner(client):
    c = TestClient(app)
    r = c.post("/api/owner/login", headers=H, json={"email": "owner@example.com", "password": "OwnerPass12345"})
    assert r.status_code == 200, r.text
    return c


def register_device(parent, name="Galaxy A54"):
    code = parent.post("/api/parent/pairing-codes", headers=H, json={"label": "Amina", "expires_hours": 24, "confirm_authorised": True}).json()["code"]
    anon = TestClient(app)
    r = anon.post("/api/devices/register", json={"pairing_code": code, "consent_acknowledged": True, "device_name": name, "manufacturer": "Samsung",
                                                  "model": "A54", "android_version": "14", "sdk_int": 34, "app_version": "1.0"})
    assert r.status_code == 200, r.text
    return code, r.json()
