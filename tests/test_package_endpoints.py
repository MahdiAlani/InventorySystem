import pytest
from datetime import date
from app.models.enums import PackageStatus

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


def _create_storage_location(client, name="LOC", temp=4.0):
    return client.post("/locations", json={"name": name, "temperature": temp}).json()["id"]


def _create_product(client):
    cat_id = _create_category(client, "PKG_CAT")
    uom_id = _create_uom(client, "piece")
    return client.post(
        "/products",
        json={
            "name": "ProdP",
            "ref": "RP",
            "category_id": cat_id,
            "supplier": "Supplier",
            "reorder_threshold": 1,
            "units_per_package": 1,
            "uom_id": uom_id,
            "storage_temp": "-20",
            "description": "desc",
        },
    ).json()["id"]


def _create_lot(client):
    product_id = _create_product(client)
    return client.post(
        "/lots",
        json={
            "serial": "LOT_P",
            "product_id": product_id,
            "expiration_date": "2031-01-01",
            "quantity_remaining": 10,
        },
    ).json()["id"]


def _payload(lot_id: int, loc_id: int, code: str = "PKG1"):
    return {
        "code": code,
        "units_remaining": 10,
        "lot_id": lot_id,
        "storage_location_id": loc_id,
        "status": "stock",
        "reserved_by_id": None,
        "reserved_at": None,
    }

# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

def test_create_package_success(client):
    lot_id = _create_lot(client)
    loc_id = _create_storage_location(client, "PACK_LOC", 22)

    resp = client.post("/packages", json=_payload(lot_id, loc_id, "CODE1"))
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["code"] == "CODE1"
    assert body["lot_id"] == lot_id


def test_create_package_duplicate(client):
    lot_id = _create_lot(client)
    loc_id = _create_storage_location(client, "DUP_LOC", 4)
    client.post("/packages", json=_payload(lot_id, loc_id, "DUP"))
    resp = client.post("/packages", json=_payload(lot_id, loc_id, "DUP"))
    assert resp.status_code == 400

# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

def test_get_packages_filter(client):
    lot_id = _create_lot(client)
    loc_id = _create_storage_location(client, "LIST_LOC", 10)
    client.post("/packages", json=_payload(lot_id, loc_id, "FILTER_ME"))
    client.post("/packages", json=_payload(lot_id, loc_id, "OTHER"))

    resp = client.get("/packages", params={"code": "FILTER_ME"})
    assert resp.status_code == 200
    body = resp.json()
    assert all("FILTER_ME" in p["code"] for p in body)
    assert not any(p["code"] == "OTHER" for p in body)

# ---------------------------------------------------------------------------
# Retrieve / Update / Delete
# ---------------------------------------------------------------------------

def test_package_retrieve_update_delete_flow(client):
    lot_id = _create_lot(client)
    loc_id = _create_storage_location(client, "FLOW_LOC", 15)
    pkid = client.post("/packages", json=_payload(lot_id, loc_id, "FLOW")).json()["id"]

    # retrieve
    resp = client.get(f"/packages/{pkid}")
    assert resp.status_code == 200
    assert resp.json()["id"] == pkid

    # update
    resp = client.put(f"/packages/{pkid}", json={"units_remaining": 5})
    assert resp.status_code == 200
    assert resp.json()["units_remaining"] == 5

    # delete
    resp = client.delete(f"/packages/{pkid}")
    assert resp.status_code == 204

    resp = client.get(f"/packages/{pkid}")
    assert resp.status_code == 404 