import pytest
from datetime import date

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _create_product(client, category_id: int, uom_id: int, code: str = "PRD") -> int:
    payload = {
        "code": code,
        "name": f"{code} Name",
        "category_id": category_id,
        "supplier": "Supplier",
        "reorder_threshold": 1,
        "uses_per_package": 1,
        "uom_id": uom_id,
        "storage_temp": "Room",
        "description": None,
    }
    return client.post("/products", json=payload).json()["id"]


def _lot_payload(product_id: int, location_id: int, serial: str = "LOT1"):
    today = date.today()
    return {
        "serial": serial,
        "product_id": product_id,
        "location_id": location_id,
        "package_received": 5,
        "date_received": today.isoformat(),
        "expiration_date": today.replace(year=today.year + 1).isoformat(),
    }

# ---------------------------------------------------------------------------
# Create (POST /lots)
# ---------------------------------------------------------------------------

def test_create_lot_success(client, seed_basic_entities):
    pid = _create_product(
        client,
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="LP1",
    )
    payload = _lot_payload(pid, seed_basic_entities["location"].id, serial="S1")

    resp = client.post("/lots", json=payload)
    assert resp.status_code == 201
    body = resp.json()
    assert body["serial"] == payload["serial"]
    assert body["package_remaining"] == payload["package_received"]


def test_create_lot_duplicate_serial(client, seed_basic_entities):
    pid = _create_product(
        client,
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="LP2",
    )
    payload = _lot_payload(pid, seed_basic_entities["location"].id, serial="DUPL")
    client.post("/lots", json=payload)

    resp = client.post("/lots", json=payload)
    assert resp.status_code in (400, 409, 500)


def test_create_lot_validation_error(client, seed_basic_entities):
    pid = _create_product(
        client,
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="LP3",
    )
    payload = _lot_payload(pid, seed_basic_entities["location"].id)
    payload["package_received"] = 0  # invalid per schema

    resp = client.post("/lots", json=payload)
    assert resp.status_code == 422

# ---------------------------------------------------------------------------
# List (GET /lots)
# ---------------------------------------------------------------------------

def test_get_lots_list(client, seed_basic_entities):
    pid = _create_product(
        client,
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="LP4",
    )
    client.post("/lots", json=_lot_payload(pid, seed_basic_entities["location"].id, serial="LST"))

    resp = client.get("/lots")
    assert resp.status_code == 200
    assert any(lot["serial"] == "LST" for lot in resp.json())

# ---------------------------------------------------------------------------
# Retrieve (GET /lots/{id})
# ---------------------------------------------------------------------------

def test_get_lot_success(client, seed_basic_entities):
    pid = _create_product(
        client,
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="LP5",
    )
    lot_id = client.post(
        "/lots", json=_lot_payload(pid, seed_basic_entities["location"].id, serial="GET")
    ).json()["id"]

    resp = client.get(f"/lots/{lot_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == lot_id


def test_get_lot_not_found(client):
    resp = client.get("/lots/999999")
    assert resp.status_code == 404

# ---------------------------------------------------------------------------
# Update (PUT /lots/{id})
# ---------------------------------------------------------------------------

def test_update_lot_status(client, seed_basic_entities):
    pid = _create_product(
        client,
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="LP6",
    )
    lot_id = client.post(
        "/lots", json=_lot_payload(pid, seed_basic_entities["location"].id, serial="UP")
    ).json()["id"]

    resp = client.put(f"/lots/{lot_id}", json={"status": "expired"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "expired"


def test_update_lot_not_found(client):
    resp = client.put("/lots/999999", json={"status": "expired"})
    assert resp.status_code == 404

# ---------------------------------------------------------------------------
# Delete (DELETE /lots/{id})
# ---------------------------------------------------------------------------

def test_delete_lot_success(client, seed_basic_entities):
    pid = _create_product(
        client,
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="LP7",
    )
    lot_id = client.post(
        "/lots", json=_lot_payload(pid, seed_basic_entities["location"].id, serial="DEL")
    ).json()["id"]

    resp = client.delete(f"/lots/{lot_id}")
    assert resp.status_code == 204

    resp_check = client.get(f"/lots/{lot_id}")
    assert resp_check.status_code == 404


def test_delete_lot_not_found(client):
    resp = client.delete("/lots/999999")
    assert resp.status_code == 404 