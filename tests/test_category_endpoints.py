import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _payload(name: str = "CAT"):
    return {"name": name}


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

def test_create_category_success(client):
    resp = client.post("/categories", json=_payload("C1"))
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["name"] == "C1"


def test_create_category_duplicate(client):
    client.post("/categories", json=_payload("DUP"))
    resp = client.post("/categories", json=_payload("DUP"))
    assert resp.status_code == 400


def test_create_category_validation_error(client):
    resp = client.post("/categories", json={})  # missing name
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

def test_get_categories_list(client):
    client.post("/categories", json=_payload("LIST1"))
    client.post("/categories", json=_payload("LIST2"))

    resp = client.get("/categories")
    assert resp.status_code == 200
    names = [c["name"] for c in resp.json()]
    assert {"LIST1", "LIST2"}.issubset(names)


def test_get_categories_list_filter(client):
    client.post("/categories", json=_payload("FILTER_A"))
    client.post("/categories", json=_payload("FILTER_B"))

    resp = client.get("/categories", params={"name": "FILTER_A"})
    assert resp.status_code == 200
    body = resp.json()
    assert all("FILTER_A" in c["name"] for c in body)
    assert not any(c["name"] == "FILTER_B" for c in body)


# ---------------------------------------------------------------------------
# Retrieve
# ---------------------------------------------------------------------------

def test_get_category_success(client):
    cid = client.post("/categories", json=_payload("GET1")).json()["id"]
    resp = client.get(f"/categories/{cid}")
    assert resp.status_code == 200
    assert resp.json()["id"] == cid


def test_get_category_not_found(client):
    resp = client.get("/categories/9999")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

def test_update_category_success(client):
    cid = client.post("/categories", json=_payload("UPD1")).json()["id"]
    resp = client.put(f"/categories/{cid}", json={"name": "Updated"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Updated"


def test_update_category_not_found(client):
    resp = client.put("/categories/9999", json={"name": "Whatever"})
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

def test_delete_category_success(client):
    cid = client.post("/categories", json=_payload("DEL1")).json()["id"]
    resp = client.delete(f"/categories/{cid}")
    assert resp.status_code == 204
    # ensure gone
    resp_check = client.get(f"/categories/{cid}")
    assert resp_check.status_code == 404


def test_delete_category_not_found(client):
    resp = client.delete("/categories/9999")
    assert resp.status_code == 404 