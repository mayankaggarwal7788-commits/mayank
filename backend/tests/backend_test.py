import os
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://farm-to-table-app-48.preview.emergentagent.com").rstrip("/")


def test_listings_seeded_and_private_fields_absent():
    response = requests.get(f"{BASE_URL}/api/listings", timeout=15)
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 6
    assert all("phone" not in item and "phone_number" not in item for item in data)


def test_demo_roles_validate_and_return_demo():
    for role in ("consumer", "farmer", "admin"):
        response = requests.post(f"{BASE_URL}/api/demo/session", params={"role": role}, timeout=15)
        assert response.status_code == 200
        assert response.json() == {"role": role, "demo": True}
    invalid = requests.post(f"{BASE_URL}/api/demo/session", params={"role": "unknown"}, timeout=15)
    assert invalid.status_code == 422


def test_demo_order_creation_and_validation():
    payload = {"items": [{"id": "tomatoes", "qty": 2}], "total": 90, "address": "12 Farm Road", "payment_method": "UPI"}
    response = requests.post(f"{BASE_URL}/api/orders", json=payload, timeout=15)
    assert response.status_code == 200
    data = response.json()
    assert data["demo"] is True
    assert data["total"] == 90
    assert data["payment_method"] == "UPI"
    assert data["id"].startswith("FD-")
