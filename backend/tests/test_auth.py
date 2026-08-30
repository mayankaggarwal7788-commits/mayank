"""Auth module tests — register/login/me/logout for FarmDirect."""
import os
import re
import uuid
from pathlib import Path

import pytest
import requests
from dotenv import dotenv_values

frontend_env = dotenv_values("/app/frontend/.env")
base_url = os.environ.get("REACT_APP_BACKEND_URL") or frontend_env.get("REACT_APP_BACKEND_URL")
if not base_url:
    raise RuntimeError("REACT_APP_BACKEND_URL missing")
BASE_URL = base_url.rstrip("/")

SEEDED = {
    "admin": ("admin@farmdirect.in", "Admin@123"),
    "farmer": ("farmer@farmdirect.in", "Farmer@123"),
    "consumer": ("consumer@farmdirect.in", "Consumer@123"),
}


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
        import subprocess
        emails = ",".join(f'"{e}"' for e in created_emails)
        db_name = dotenv_values("/app/backend/.env").get("DB_NAME")
        subprocess.run(
            ["mongosh", db_name, "--quiet", "--eval",
             f'db.users.deleteMany({{email: {{$in: [{emails}]}}}})'],
            capture_output=True,
        )


# ---- credentials file sanity ----
def test_credentials_file_present():
    p = Path("/app/memory/test_credentials.md")
    assert p.exists()
    content = p.read_text()
    assert "admin@farmdirect.in" in content


# ---- login ----
@pytest.mark.parametrize("role", ["admin", "farmer", "consumer"])
def test_login_seeded_users(api, role):
    email, pwd = SEEDED[role]
    r = api.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pwd})
    assert r.status_code == 200, r.text
    data = r.json()
    assert isinstance(data.get("token"), str) and len(data["token"]) > 20
    assert data["user"]["email"] == email
    assert data["user"]["role"] == role
    assert "password_hash" not in data["user"]
    assert "_id" not in data["user"]


def test_login_case_insensitive_email(api):
    r = api.post(f"{BASE_URL}/api/auth/login", json={"email": "ADMIN@FarmDirect.in", "password": "Admin@123"})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["role"] == "admin"


def test_login_wrong_password(api):
    r = api.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@farmdirect.in", "password": "nope-wrong"})
    assert r.status_code == 401, r.text
    assert r.json()["detail"] == "Invalid email or password"


def test_login_unknown_email(api):
    r = api.post(f"{BASE_URL}/api/auth/login", json={"email": "ghost@farmdirect.in", "password": "Whatever@123"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Invalid email or password"


def test_login_invalid_email_format(api):
    r = api.post(f"{BASE_URL}/api/auth/login", json={"email": "not-an-email", "password": "Admin@123"})
    assert r.status_code == 422


# ---- me / logout ----
@pytest.fixture(scope="module")
def admin_token(api):
    email, pwd = SEEDED["admin"]
    r = api.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pwd})
    if r.status_code != 200:
        pytest.fail(f"admin login failed {r.status_code}: {r.text[:300]}")
    return r.json()["token"]


def test_me_with_token(api, admin_token):
    r = api.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {admin_token}"})
    assert r.status_code == 200, r.text
    u = r.json()
    assert u["email"] == "admin@farmdirect.in"
    assert u["role"] == "admin"
    assert "password_hash" not in u and "_id" not in u
    assert isinstance(u["id"], str)


def test_me_without_token(api):
    r = requests.get(f"{BASE_URL}/api/auth/me", timeout=15)
    assert r.status_code == 401, r.text


def test_me_with_garbage_token(api):
    r = api.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})
    assert r.status_code == 401
    assert "detail" in r.json()


def test_logout(api, admin_token):
    r = api.post(f"{BASE_URL}/api/auth/logout", headers={"Authorization": f"Bearer {admin_token}"})
    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True}


def test_logout_without_token(api):
    r = requests.post(f"{BASE_URL}/api/auth/logout", timeout=15)
    assert r.status_code == 401


# ---- register ----
def test_register_consumer_and_login(api, created_emails):
    email = f"test_consumer_{uuid.uuid4().hex[:8]}@example.com"
    created_emails.append(email)
    payload = {"email": email, "password": "StrongPass123", "name": "TEST Consumer", "role": "consumer", "location": "Karnal"}
    r = api.post(f"{BASE_URL}/api/auth/register", json=payload)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["user"]["email"] == email
    assert data["user"]["role"] == "consumer"
    assert data["user"]["name"] == "TEST Consumer"
    assert data["user"]["location"] == "Karnal"
    assert "password_hash" not in data["user"]

    # persistence check via /auth/me with returned token
    me = api.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {data['token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == email

    # login with same credentials
    li = api.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": "StrongPass123"})
    assert li.status_code == 200, li.text
    assert li.json()["user"]["id"] == data["user"]["id"]


def test_register_farmer(api, created_emails):
    email = f"test_farmer_{uuid.uuid4().hex[:8]}@example.com"
    created_emails.append(email)
    r = api.post(f"{BASE_URL}/api/auth/register", json={
        "email": email, "password": "FarmerPass123", "name": "TEST Farmer", "role": "farmer"})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["role"] == "farmer"


def test_register_duplicate_email(api):
    r = api.post(f"{BASE_URL}/api/auth/register", json={
        "email": "consumer@farmdirect.in", "password": "Consumer@123", "name": "Dup", "role": "consumer"})
    assert r.status_code == 409, r.text
    assert "already exists" in r.json()["detail"].lower()


def test_register_short_password(api):
    r = api.post(f"{BASE_URL}/api/auth/register", json={
        "email": f"test_short_{uuid.uuid4().hex[:6]}@example.com", "password": "abc", "name": "Short", "role": "consumer"})
    assert r.status_code == 422, r.text


def test_register_admin_role_rejected(api):
    r = api.post(f"{BASE_URL}/api/auth/register", json={
        "email": f"test_admin_{uuid.uuid4().hex[:6]}@example.com", "password": "AdminPass123", "name": "Hax", "role": "admin"})
    assert r.status_code == 422, r.text


def test_register_missing_name(api):
    r = api.post(f"{BASE_URL}/api/auth/register", json={
        "email": f"test_noname_{uuid.uuid4().hex[:6]}@example.com", "password": "AdminPass123", "role": "consumer"})
    assert r.status_code == 422


def test_register_email_uppercase_normalized(api, created_emails):
    raw = f"TEST_Upper_{uuid.uuid4().hex[:6]}@Example.com"
    created_emails.append(raw.lower())
    r = api.post(f"{BASE_URL}/api/auth/register", json={
        "email": raw, "password": "UpperPass123", "name": "TEST Upper", "role": "consumer"})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["email"] == raw.lower()
    dup = api.post(f"{BASE_URL}/api/auth/register", json={
        "email": raw.lower(), "password": "UpperPass123", "name": "TEST Upper", "role": "consumer"})
    assert dup.status_code == 409


# ---- bcrypt hash format + unique index (DB level) ----
def test_bcrypt_hash_format_and_unique_index():
    import subprocess
    db_name = dotenv_values("/app/backend/.env").get("DB_NAME")
    out = subprocess.run(
        ["mongosh", db_name, "--quiet", "--eval",
         'JSON.stringify({h: db.users.findOne({email:"admin@farmdirect.in"}).password_hash, idx: db.users.getIndexes()})'],
        capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    payload = out.stdout.strip()
    m = re.search(r'"h":"(\$2[aby]\$[^"]+)"', payload)
    assert m, f"bcrypt hash not found/invalid format: {payload[:300]}"
    assert m.group(1).startswith("$2b$"), f"expected $2b$ prefix, got {m.group(1)[:7]}"
    assert '"email"' in payload and '"unique":true' in payload, f"unique email index missing: {payload[:500]}"
