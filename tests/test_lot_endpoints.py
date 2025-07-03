import pytest
from datetime import date

# helper creators ----------------------------------------------------

def _create_category(client, name="CAT"):
    resp = client.post("/categories", json={"name": name})
    if resp.status_code == 201:
        return resp.json()["id"]
    elif resp.status_code == 400:
        # Already exists, fetch it
        resp = client.get("/categories", params={"name": name})
        return resp.json()[0]["id"]
    else:
        raise Exception(f"Failed to create or fetch category: {resp.text}")


def _create_uom(client, label="unit"):
    resp = client.post("/uoms", json={"label": label})
    if resp.status_code == 201:
        return resp.json()["id"]
    elif resp.status_code == 400:
        # Already exists, fetch it
        resp = client.get("/uoms", params={"label": label})
        return resp.json()[0]["id"]
    else:
        raise Exception(f"Failed to create or fetch uom: {resp.text}")


def _create_product(client):
    cat_id = _create_category(client, "CHEM")
    uom_id = _create_uom(client, "bottle")
    return client.post(
        "/products",
        json={
            "name": "Prod1",
            "ref": "REF",
            "category_id": cat_id,
            "supplier": "Acme",
            "reorder_threshold": 1,
            "units_per_package": 2,
            "uom_id": uom_id,
            "storage_temp": "RT",
            "description": "desc",
        },
    ).json()["id"]


def _payload(prod_id: int, serial: str = "LOT1"):
    return {
        "serial": serial,
        "product_id": prod_id,
        "expiration_date": "2030-01-01",
        "quantity_remaining": 5,
    }

# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

def test_create_lot_success(client):
    pid = _create_product(client)
    resp = client.post("/lots", json=_payload(pid, "SER1"))
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["serial"] == "SER1"
    assert body["product_id"] == pid


def test_create_lot_duplicate(client):
    pid = _create_product(client)
    client.post("/lots", json=_payload(pid, "DUP"))
    resp = client.post("/lots", json=_payload(pid, "DUP"))
    assert resp.status_code == 400

# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

def test_get_lots_filter(client):
    pid = _create_product(client)
    client.post("/lots", json=_payload(pid, "FILTER_ME"))
    client.post("/lots", json=_payload(pid, "OTHER"))

    resp = client.get("/lots", params={"serial": "FILTER_ME"})
    assert resp.status_code == 200
    body = resp.json()
    assert all("FILTER_ME" in l["serial"] for l in body)
    assert not any(l["serial"] == "OTHER" for l in body)

# ---------------------------------------------------------------------------
# Retrieve / Update / Delete
# ---------------------------------------------------------------------------

def test_lot_retrieve_update_delete_flow(client):
    pid = _create_product(client)
    lid = client.post("/lots", json=_payload(pid, "FLOW")).json()["id"]

    # retrieve
    resp = client.get(f"/lots/{lid}")
    assert resp.status_code == 200
    assert resp.json()["id"] == lid

    # update
    resp = client.put(f"/lots/{lid}", json={"quantity_remaining": 8})
    assert resp.status_code == 200
    assert resp.json()["quantity_remaining"] == 8

    # delete
    resp = client.delete(f"/lots/{lid}")
    assert resp.status_code == 204

    resp = client.get(f"/lots/{lid}")
    assert resp.status_code == 404 