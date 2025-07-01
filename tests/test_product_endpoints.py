import pytest
from datetime import date


# ---------------------------------------------------------------------------
# Helper for creating a product payload
# ---------------------------------------------------------------------------

def _product_payload(category_id: int, uom_id: int, code: str = "PROD"):
    return {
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


# ---------------------------------------------------------------------------
# Create (POST /products)
# ---------------------------------------------------------------------------

def test_create_product_success(client, seed_basic_entities):
    payload = _product_payload(
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="P1",
    )

    resp = client.post("/products", json=payload)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["code"] == payload["code"]
    assert body["name"] == payload["name"]


def test_create_product_duplicate_code(client, seed_basic_entities):
    payload = _product_payload(
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="DUP",
    )
    # First creation succeeds
    resp1 = client.post("/products", json=payload)
    assert resp1.status_code == 201
    # Second creation fails due to unique constraint
    resp2 = client.post("/products", json=payload)
    assert resp2.status_code in (400, 409, 500)  # Depends on how error is surfaced


def test_create_product_validation_error(client, seed_basic_entities):
    # Missing required field 'code'
    payload = _product_payload(
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
    )
    payload.pop("code")

    resp = client.post("/products", json=payload)
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# List (GET /products)
# ---------------------------------------------------------------------------

def test_get_products_list(client, seed_basic_entities):
    # Ensure at least one product exists
    payload = _product_payload(
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="LIST1",
    )
    client.post("/products", json=payload)

    resp = client.get("/products")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
    assert any(p["code"] == "LIST1" for p in resp.json())


# ---------------------------------------------------------------------------
# Retrieve (GET /products/{id})
# ---------------------------------------------------------------------------

def test_get_product_success(client, seed_basic_entities):
    payload = _product_payload(
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="GET1",
    )
    created = client.post("/products", json=payload).json()
    pid = created["id"]

    resp = client.get(f"/products/{pid}")
    assert resp.status_code == 200
    assert resp.json()["id"] == pid


def test_get_product_not_found(client):
    resp = client.get("/products/999999")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Update (PUT /products/{id})
# ---------------------------------------------------------------------------

def test_update_product_success(client, seed_basic_entities):
    payload = _product_payload(
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="UPD1",
    )
    created = client.post("/products", json=payload).json()
    pid = created["id"]

    resp = client.put(f"/products/{pid}", json={"name": "Updated"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Updated"


def test_update_product_not_found(client):
    resp = client.put("/products/999999", json={"name": "Doesnt"})
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Delete (DELETE /products/{id})
# ---------------------------------------------------------------------------

def test_delete_product_success(client, seed_basic_entities):
    payload = _product_payload(
        seed_basic_entities["category"].id,
        seed_basic_entities["uom"].id,
        code="DEL1",
    )
    pid = client.post("/products", json=payload).json()["id"]

    resp = client.delete(f"/products/{pid}")
    assert resp.status_code == 204

    resp_check = client.get(f"/products/{pid}")
    assert resp_check.status_code == 404


def test_delete_product_not_found(client):
    resp = client.delete("/products/999999")
    assert resp.status_code == 404 