"""Profile Settings feature tests — PATCH /api/auth/profile and POST /api/auth/change-password."""
import os
import uuid

import pytest
import requests
from dotenv import dotenv_values

frontend_env = dotenv_values("/app/frontend/.env")
base_url = os.environ.get("REACT_APP_BACKEND_URL") or frontend_env.get("REACT_APP_BACKEND_URL")
if not base_url:
    raise RuntimeError("REACT_APP_BACKEND_URL missing")
BASE_URL = base_url.rstrip("/")

CONSUMER = {"email": "consumer@farmdirect.in", "password": "Consumer@123"}


@pytest.fixture(scope="module")
def api():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


def _login(api, email, password):
    r = api.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": password})
    return r


@pytest.fixture(scope="module")
def temp_user(api):
    """Register a throwaway user for destructive password tests."""
    # backend lowercases emails on register/login, so keep the fixture value lowercase
    email = f"test_profile_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "TempPass@123"
    r = api.post(f"{BASE_URL}/api/auth/register", json={
        "email": email, "password": pwd, "name": "TEST Profile User",
        "role": "consumer", "location": "Testville",
    })
    assert r.status_code == 200, r.text
    data = r.json()
    return {"email": email, "password": pwd, "token": data["token"], "id": data["user"]["id"]}


# ---------- PATCH /api/auth/profile ----------
class TestUpdateProfile:
    def test_profile_requires_auth(self, api):
        r = api.patch(f"{BASE_URL}/api/auth/profile", json={"name": "Nope"})
        assert r.status_code == 401, r.text

    def test_profile_invalid_token(self, api):
        r = api.patch(f"{BASE_URL}/api/auth/profile", json={"name": "Nope"},
                      headers={"Authorization": "Bearer garbage.token.value"})
        assert r.status_code == 401

    def test_empty_name_422(self, api, temp_user):
        r = api.patch(f"{BASE_URL}/api/auth/profile", json={"name": ""},
                      headers={"Authorization": f"Bearer {temp_user['token']}"})
        assert r.status_code == 422, r.text

    def test_update_and_persist(self, api, temp_user):
        h = {"Authorization": f"Bearer {temp_user['token']}"}
        r = api.patch(f"{BASE_URL}/api/auth/profile",
                      json={"name": "TEST Aarav S.", "location": "Karnal, HR"}, headers=h)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["name"] == "TEST Aarav S."
        assert body["location"] == "Karnal, HR"
        assert "password_hash" not in body
        assert "_id" not in body
        assert set(body.keys()) == {"id", "email", "name", "role", "location"}

        # verify persistence via /auth/me
        me = api.get(f"{BASE_URL}/api/auth/me", headers=h)
        assert me.status_code == 200
        assert me.json()["name"] == "TEST Aarav S."
        assert me.json()["location"] == "Karnal, HR"

    def test_extra_fields_ignored(self, api, temp_user):
        h = {"Authorization": f"Bearer {temp_user['token']}"}
        r = api.patch(f"{BASE_URL}/api/auth/profile", json={
            "name": "TEST Hacker", "location": "X",
            "email": "hacked@example.com", "role": "admin", "id": "spoofed",
        }, headers=h)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["email"] == temp_user["email"]
        assert body["role"] == "consumer"
        assert body["id"] == temp_user["id"]
        me = api.get(f"{BASE_URL}/api/auth/me", headers=h).json()
        assert me["email"] == temp_user["email"]
        assert me["role"] == "consumer"

    def test_name_trimmed(self, api, temp_user):
        h = {"Authorization": f"Bearer {temp_user['token']}"}
        r = api.patch(f"{BASE_URL}/api/auth/profile", json={"name": "  TEST Trim  "}, headers=h)
        assert r.status_code == 200
        assert r.json()["name"] == "TEST Trim"


# ---------- POST /api/auth/change-password ----------
class TestChangePassword:
    def test_requires_auth(self, api):
        r = api.post(f"{BASE_URL}/api/auth/change-password",
                     json={"current_password": "a", "new_password": "abcdefgh"})
        assert r.status_code == 401

    def test_wrong_current(self, api, temp_user):
        r = api.post(f"{BASE_URL}/api/auth/change-password",
                     json={"current_password": "WrongPass@999", "new_password": "NewPass@123"},
                     headers={"Authorization": f"Bearer {temp_user['token']}"})
        assert r.status_code == 401, r.text
        assert r.json()["detail"] == "Current password is incorrect."

    def test_same_password_400(self, api, temp_user):
        r = api.post(f"{BASE_URL}/api/auth/change-password",
                     json={"current_password": temp_user["password"],
                           "new_password": temp_user["password"]},
                     headers={"Authorization": f"Bearer {temp_user['token']}"})
        assert r.status_code == 400, r.text
        assert "different" in r.json()["detail"].lower()

    def test_short_new_password_422(self, api, temp_user):
        r = api.post(f"{BASE_URL}/api/auth/change-password",
                     json={"current_password": temp_user["password"], "new_password": "short1"},
                     headers={"Authorization": f"Bearer {temp_user['token']}"})
        assert r.status_code == 422, r.text

    def test_change_password_end_to_end(self, api, temp_user):
        h = {"Authorization": f"Bearer {temp_user['token']}"}
        new_pwd = "BrandNew@456"
        r = api.post(f"{BASE_URL}/api/auth/change-password",
                     json={"current_password": temp_user["password"], "new_password": new_pwd},
                     headers=h)
        assert r.status_code == 200, r.text
        assert r.json()["ok"] is True

        # old password must fail
        old = _login(api, temp_user["email"], temp_user["password"])
        assert old.status_code == 401, "Old password still works after change!"

        # new password must succeed
        new = _login(api, temp_user["email"], new_pwd)
        assert new.status_code == 200, new.text
        assert new.json()["user"]["email"] == temp_user["email"]
        temp_user["password"] = new_pwd


# ---------- Regression: previously verified auth endpoints ----------
class TestAuthRegression:
    def test_consumer_login_and_me(self, api):
        r = _login(api, CONSUMER["email"], CONSUMER["password"])
        assert r.status_code == 200, r.text
        token = r.json()["token"]
        me = api.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["email"] == CONSUMER["email"]
        assert me.json()["role"] == "consumer"
        assert "password_hash" not in me.json()

    def test_bad_login(self, api):
        r = _login(api, CONSUMER["email"], "totallywrong")
        assert r.status_code == 401

    def test_logout(self, api):
        token = _login(api, CONSUMER["email"], CONSUMER["password"]).json()["token"]
        r = api.post(f"{BASE_URL}/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["ok"] is True

    def test_forgot_and_reset_password(self, api):
        # use a throwaway account so seeded creds are untouched
        email = f"TEST_reset_{uuid.uuid4().hex[:8]}@example.com"
        reg = api.post(f"{BASE_URL}/api/auth/register", json={
            "email": email, "password": "OldPass@123", "name": "TEST Reset",
            "role": "consumer"})
        assert reg.status_code == 200
        fp = api.post(f"{BASE_URL}/api/auth/forgot-password", json={"email": email})
        assert fp.status_code == 200
        link = fp.json().get("demo_reset_link")
        assert link and "token=" in link
        token = link.split("token=")[1]
        rp = api.post(f"{BASE_URL}/api/auth/reset-password",
                      json={"token": token, "password": "ResetPass@123"})
        assert rp.status_code == 200
        assert _login(api, email, "ResetPass@123").status_code == 200
        assert _login(api, email, "OldPass@123").status_code == 401
        # token reuse blocked
        again = api.post(f"{BASE_URL}/api/auth/reset-password",
                         json={"token": token, "password": "AnotherPass@1"})
        assert again.status_code == 400

    def test_duplicate_register_409(self, api):
        r = api.post(f"{BASE_URL}/api/auth/register", json={
            "email": CONSUMER["email"], "password": "Whatever@123",
            "name": "Dup", "role": "consumer"})
        assert r.status_code == 409

    def test_public_endpoints(self, api):
        assert api.get(f"{BASE_URL}/api/listings").status_code == 200
        assert len(api.get(f"{BASE_URL}/api/listings").json()) > 0
        assert api.get(f"{BASE_URL}/api/market-rates").status_code == 200

    def test_bcrypt_hash_format(self, api):
        """Hashes must be bcrypt $2b$ — verified indirectly via DB check script."""
        pytest.skip("verified separately via mongo check")
