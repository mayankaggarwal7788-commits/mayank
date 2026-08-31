"""Forgot-password / reset-password module tests for FarmDirect."""
import os
import subprocess
import uuid
from datetime import datetime, timezone, timedelta

import pytest
import requests
from dotenv import dotenv_values

frontend_env = dotenv_values("/app/frontend/.env")
base_url = os.environ.get("REACT_APP_BACKEND_URL") or frontend_env.get("REACT_APP_BACKEND_URL")
if not base_url:
    raise RuntimeError("REACT_APP_BACKEND_URL missing")
BASE_URL = base_url.rstrip("/")
DB_NAME = dotenv_values("/app/backend/.env").get("DB_NAME")


@pytest.fixture(scope="module")
def api():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="module")
def created_emails():
    return []


@pytest.fixture(scope="module", autouse=True)
def cleanup(created_emails):
    yield
    if created_emails:
        emails = ",".join(f'"{e}"' for e in created_emails)
        subprocess.run(
            ["mongosh", DB_NAME, "--quiet", "--eval",
             f'db.users.deleteMany({{email: {{$in: [{emails}]}}}}); '
             f'db.password_reset_tokens.deleteMany({{email: {{$in: [{emails}]}}}})'],
            capture_output=True,
        )


def _make_user(api, created_emails, password="InitPass123"):
    email = f"test_reset_{uuid.uuid4().hex[:8]}@example.com"
    created_emails.append(email)
    r = api.post(f"{BASE_URL}/api/auth/register", json={
        "email": email, "password": password, "name": "TEST Reset", "role": "consumer"})
    assert r.status_code == 200, r.text
    return email


# ---- forgot-password ----
def test_forgot_password_existing_email(api):
    r = api.post(f"{BASE_URL}/api/auth/forgot-password", json={"email": "admin@farmdirect.in"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ok"] is True
    assert isinstance(d["message"], str) and len(d["message"]) > 0
    assert isinstance(d["demo_reset_link"], str)
    assert d["demo_reset_link"].startswith("/reset-password?token=")
    assert len(d["demo_reset_link"].split("token=")[1]) > 20


def test_forgot_password_unknown_email_same_message(api):
    known = api.post(f"{BASE_URL}/api/auth/forgot-password", json={"email": "admin@farmdirect.in"}).json()
    r = api.post(f"{BASE_URL}/api/auth/forgot-password", json={"email": "ghost_nobody@example.com"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ok"] is True
    assert d["demo_reset_link"] is None
    assert d["message"] == known["message"]


def test_forgot_password_case_insensitive(api):
    r = api.post(f"{BASE_URL}/api/auth/forgot-password", json={"email": "ADMIN@FarmDirect.in"})
    assert r.status_code == 200
    assert r.json()["demo_reset_link"] is not None


def test_forgot_password_invalid_email_format(api):
    r = api.post(f"{BASE_URL}/api/auth/forgot-password", json={"email": "not-an-email"})
    assert r.status_code == 422, r.text


def test_forgot_password_missing_body(api):
    r = api.post(f"{BASE_URL}/api/auth/forgot-password", json={})
    assert r.status_code == 422


def test_reset_token_record_has_expiry_about_one_hour(api, created_emails):
    email = _make_user(api, created_emails)
    link = api.post(f"{BASE_URL}/api/auth/forgot-password", json={"email": email}).json()["demo_reset_link"]
    token = link.split("token=")[1]
    out = subprocess.run(
        ["mongosh", DB_NAME, "--quiet", "--eval",
         f'JSON.stringify(db.password_reset_tokens.findOne({{token:"{token}"}}))'],
        capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    import json as _json
    rec = _json.loads(out.stdout.strip())
    assert rec["used"] is False
    assert rec["email"] == email
    exp = datetime.fromisoformat(rec["expires_at"])
    delta = exp - datetime.now(timezone.utc)
    assert timedelta(minutes=50) < delta <= timedelta(minutes=61), f"expiry delta {delta}"


# ---- reset-password ----
def test_reset_password_full_flow(api, created_emails):
    old_pwd = "InitPass123"
    new_pwd = "BrandNewPass456"
    email = _make_user(api, created_emails, old_pwd)

    link = api.post(f"{BASE_URL}/api/auth/forgot-password", json={"email": email}).json()["demo_reset_link"]
    token = link.split("token=")[1]

    r = api.post(f"{BASE_URL}/api/auth/reset-password", json={"token": token, "password": new_pwd})
    assert r.status_code == 200, r.text
    assert r.json()["ok"] is True

    # old password no longer works
    old = api.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": old_pwd})
    assert old.status_code == 401, old.text

    # new password works and returns a usable token
    new = api.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": new_pwd})
    assert new.status_code == 200, new.text
    me = api.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {new.json()['token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == email


def test_reset_password_token_single_use(api, created_emails):
    email = _make_user(api, created_emails)
    token = api.post(f"{BASE_URL}/api/auth/forgot-password", json={"email": email}).json()["demo_reset_link"].split("token=")[1]
    first = api.post(f"{BASE_URL}/api/auth/reset-password", json={"token": token, "password": "FirstReset123"})
    assert first.status_code == 200
    second = api.post(f"{BASE_URL}/api/auth/reset-password", json={"token": token, "password": "SecondReset123"})
    assert second.status_code == 400, second.text
    assert second.json()["detail"] == "This reset link is invalid or already used."


def test_reset_password_invalid_token(api):
    r = api.post(f"{BASE_URL}/api/auth/reset-password", json={"token": "totally-bogus-token", "password": "SomePass123"})
    assert r.status_code == 400, r.text
    assert r.json()["detail"] == "This reset link is invalid or already used."


def test_reset_password_short_password_rejected(api, created_emails):
    email = _make_user(api, created_emails)
    token = api.post(f"{BASE_URL}/api/auth/forgot-password", json={"email": email}).json()["demo_reset_link"].split("token=")[1]
    r = api.post(f"{BASE_URL}/api/auth/reset-password", json={"token": token, "password": "abc"})
    assert r.status_code == 422, r.text
    # token must remain usable after a rejected attempt
    ok = api.post(f"{BASE_URL}/api/auth/reset-password", json={"token": token, "password": "ValidPass1234"})
    assert ok.status_code == 200, ok.text


def test_reset_password_expired_token(api, created_emails):
    email = _make_user(api, created_emails)
    token = api.post(f"{BASE_URL}/api/auth/forgot-password", json={"email": email}).json()["demo_reset_link"].split("token=")[1]
    past = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    out = subprocess.run(
        ["mongosh", DB_NAME, "--quiet", "--eval",
         f'db.password_reset_tokens.updateOne({{token:"{token}"}},{{$set:{{expires_at:"{past}"}}}})'],
        capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    r = api.post(f"{BASE_URL}/api/auth/reset-password", json={"token": token, "password": "AfterExpiry123"})
    assert r.status_code == 400, r.text
    assert "expired" in r.json()["detail"].lower()


def test_reset_password_missing_token_field(api):
    r = api.post(f"{BASE_URL}/api/auth/reset-password", json={"password": "SomePass123"})
    assert r.status_code == 422
