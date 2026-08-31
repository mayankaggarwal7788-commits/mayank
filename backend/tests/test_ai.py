"""AI endpoint tests — /api/ai/chat (SSE), history, product-description, price-suggestion, recommendations."""
import json
import os
import time
import uuid

import pytest
import requests
from dotenv import dotenv_values

frontend_env = dotenv_values("/app/frontend/.env")
base_url = os.environ.get("REACT_APP_BACKEND_URL") or frontend_env.get("REACT_APP_BACKEND_URL")
if not base_url:
    raise RuntimeError("REACT_APP_BACKEND_URL missing")
BASE_URL = base_url.rstrip("/")

FARMER = {"email": "farmer@farmdirect.in", "password": "Farmer@123"}
CONSUMER = {"email": "consumer@farmdirect.in", "password": "Consumer@123"}


@pytest.fixture(scope="module")
def client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


def _token(client, creds):
    r = client.post(f"{BASE_URL}/api/auth/login", json=creds, timeout=30)
    if r.status_code != 200:
        pytest.fail(f"login failed {r.status_code}: {r.text[:300]}")
    return r.json()["token"]


@pytest.fixture(scope="module")
def farmer_token(client):
    return _token(client, FARMER)


@pytest.fixture(scope="module")
def consumer_token(client):
    return _token(client, CONSUMER)


def _stream_chat(session_id, message, timeout=90):
    """Returns (status_code, frames, time_to_first_delta)."""
    body = {"message": message}
    if session_id:
        body["session_id"] = session_id
    t0 = time.time()
    frames = []
    ttfd = None
    with requests.post(f"{BASE_URL}/api/ai/chat", json=body, stream=True, timeout=timeout) as r:
        if r.status_code != 200:
            return r.status_code, [], None, r.text[:400], None
        ctype = r.headers.get("content-type", "")
        buf = ""
        for chunk in r.iter_content(chunk_size=None, decode_unicode=True):
            if not chunk:
                continue
            buf += chunk
            while "\n\n" in buf:
                raw, buf = buf.split("\n\n", 1)
                raw = raw.strip()
                if not raw.startswith("data:"):
                    continue
                obj = json.loads(raw[5:].strip())
                frames.append(obj)
                if "delta" in obj and ttfd is None:
                    ttfd = time.time() - t0
        return r.status_code, frames, ttfd, ctype, r.headers


class TestAiChat:
    """POST /api/ai/chat — public streaming SSE"""

    session_id = f"TEST_sess_{uuid.uuid4()}"

    def test_chat_streams_deltas_and_done(self, client):
        status, frames, ttfd, ctype, headers = _stream_chat(
            self.__class__.session_id, "Recommend 2 monsoon vegetables"
        )
        assert status == 200, f"unexpected status: {ctype}"
        assert "text/event-stream" in ctype, f"content-type was {ctype}"
        deltas = [f for f in frames if "delta" in f]
        dones = [f for f in frames if f.get("done")]
        errors = [f for f in frames if "error" in f]
        assert not errors, f"stream returned error frames: {errors}"
        assert len(deltas) > 1, f"expected multiple delta frames, got {len(deltas)}"
        assert dones, "no terminal done frame"
        assert dones[-1].get("session_id") == self.__class__.session_id
        assert ttfd is not None and ttfd < 20, f"first delta took {ttfd}s"
        text = "".join(d["delta"] for d in deltas).strip()
        assert len(text) > 20, f"reply too short: {text!r}"
        print(f"TTFD={ttfd:.2f}s deltas={len(deltas)} reply={text[:120]!r}")

    def test_chat_persists_history(self, client):
        # history for the session created above
        r = client.get(f"{BASE_URL}/api/ai/chat/history/{self.__class__.session_id}", timeout=30)
        assert r.status_code == 200
        msgs = r.json()
        assert isinstance(msgs, list)
        assert len(msgs) >= 2, f"expected user+assistant msgs, got {msgs}"
        assert all("_id" not in m for m in msgs), "mongo _id leaked"
        roles = [m["role"] for m in msgs]
        assert roles[0] == "user"
        assert "assistant" in roles
        assert msgs[0]["content"] == "Recommend 2 monsoon vegetables"
        created = [m["created_at"] for m in msgs]
        assert created == sorted(created), "history not sorted ascending"

    def test_chat_no_session_id_generates_one(self, client):
        status, frames, ttfd, ctype, _ = _stream_chat(None, "Hi")
        assert status == 200
        dones = [f for f in frames if f.get("done")]
        assert dones and isinstance(dones[-1].get("session_id"), str)
        assert dones[-1]["session_id"].startswith("anon-")

    def test_chat_empty_message_422(self, client):
        r = client.post(f"{BASE_URL}/api/ai/chat", json={"message": ""}, timeout=30)
        assert r.status_code == 422, r.text[:300]

    def test_chat_too_long_message_422(self, client):
        r = client.post(f"{BASE_URL}/api/ai/chat", json={"message": "a" * 2001}, timeout=30)
        assert r.status_code == 422, r.text[:300]

    def test_history_unknown_session_returns_empty(self, client):
        r = client.get(f"{BASE_URL}/api/ai/chat/history/TEST_nope_{uuid.uuid4()}", timeout=30)
        assert r.status_code == 200
        assert r.json() == []


class TestAiProductDescription:
    """POST /api/ai/product-description — farmer auth required"""

    def test_requires_auth(self, client):
        r = requests.post(
            f"{BASE_URL}/api/ai/product-description",
            json={"crop_name": "Fresh Okra"}, timeout=30,
        )
        assert r.status_code == 401, f"{r.status_code}: {r.text[:200]}"

    def test_generates_description(self, client, farmer_token):
        r = requests.post(
            f"{BASE_URL}/api/ai/product-description",
            json={"crop_name": "Fresh Okra", "category": "Vegetables",
                  "location": "Karnal, Haryana", "harvest_note": None},
            headers={"Authorization": f"Bearer {farmer_token}"}, timeout=90,
        )
        assert r.status_code == 200, f"{r.status_code}: {r.text[:300]}"
        data = r.json()
        assert isinstance(data.get("description"), str)
        assert len(data["description"]) > 30, data
        print("DESC:", data["description"])

    def test_empty_crop_name_422(self, client, farmer_token):
        r = requests.post(
            f"{BASE_URL}/api/ai/product-description",
            json={"crop_name": ""},
            headers={"Authorization": f"Bearer {farmer_token}"}, timeout=30,
        )
        assert r.status_code == 422


class TestAiPriceSuggestion:
    """POST /api/ai/price-suggestion — auth required"""

    def test_requires_auth(self, client):
        r = requests.post(
            f"{BASE_URL}/api/ai/price-suggestion",
            json={"crop_name": "Wheat", "proposed_price": 20}, timeout=30,
        )
        assert r.status_code == 401

    def test_wheat_with_msp(self, client, farmer_token):
        r = requests.post(
            f"{BASE_URL}/api/ai/price-suggestion",
            json={"crop_name": "Wheat", "proposed_price": 20, "location": "Meerut"},
            headers={"Authorization": f"Bearer {farmer_token}"}, timeout=90,
        )
        assert r.status_code == 200, f"{r.status_code}: {r.text[:300]}"
        d = r.json()
        assert d["band"] in {"below", "fair", "above"}, d
        assert isinstance(d["summary"], str) and len(d["summary"]) > 5
        assert isinstance(d["tip"], str)
        ref = d["reference"]
        assert ref["crop_name"] == "Wheat"
        assert ref["msp"] is not None, f"expected MSP for Wheat, got {ref}"
        assert ref["mandi"] is not None
        print("PRICE:", d)

    def test_tomato_has_null_msp(self, client, farmer_token):
        r = requests.post(
            f"{BASE_URL}/api/ai/price-suggestion",
            json={"crop_name": "Fresh Tomatoes", "proposed_price": 30, "location": "Nashik"},
            headers={"Authorization": f"Bearer {farmer_token}"}, timeout=90,
        )
        assert r.status_code == 200, f"{r.status_code}: {r.text[:300]}"
        d = r.json()
        assert d["band"] in {"below", "fair", "above"}
        assert d["reference"]["msp"] is None, f"expected null msp, got {d['reference']}"
        print("PRICE TOMATO:", d)

    def test_invalid_price_422(self, client, farmer_token):
        r = requests.post(
            f"{BASE_URL}/api/ai/price-suggestion",
            json={"crop_name": "Wheat", "proposed_price": 0},
            headers={"Authorization": f"Bearer {farmer_token}"}, timeout=30,
        )
        assert r.status_code == 422


class TestAiRecommendations:
    """POST /api/ai/recommendations — auth required"""

    def test_requires_auth(self, client):
        r = requests.post(
            f"{BASE_URL}/api/ai/recommendations",
            json={"interests": ["Vegetables"], "location": "Karnal"}, timeout=30,
        )
        assert r.status_code == 401

    def test_returns_paragraph_with_first_name(self, client, consumer_token):
        r = requests.post(
            f"{BASE_URL}/api/ai/recommendations",
            json={"interests": ["Vegetables", "Fruits"], "location": "Karnal"},
            headers={"Authorization": f"Bearer {consumer_token}"}, timeout=90,
        )
        assert r.status_code == 200, f"{r.status_code}: {r.text[:300]}"
        para = r.json().get("paragraph")
        assert isinstance(para, str) and len(para) > 40, r.json()
        words = len(para.split())
        assert 20 <= words <= 120, f"paragraph length {words} words: {para}"
        print("RECO:", para)

    def test_empty_body_ok(self, client, consumer_token):
        r = requests.post(
            f"{BASE_URL}/api/ai/recommendations", json={},
            headers={"Authorization": f"Bearer {consumer_token}"}, timeout=90,
        )
        assert r.status_code == 200, f"{r.status_code}: {r.text[:300]}"
        assert isinstance(r.json().get("paragraph"), str)


class TestAiAuthNegative:
    def test_bad_token_401(self, client):
        r = requests.post(
            f"{BASE_URL}/api/ai/recommendations", json={},
            headers={"Authorization": "Bearer not-a-real-token"}, timeout=30,
        )
        assert r.status_code == 401
