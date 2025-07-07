import pytest
from datetime import date
from app.models.enums import PackageStatus

def _create_product(client):
    return client.post(
        "/products",
        json={
            "name": "ProdP",
            "ref": "RP",
            "category_id": 1,
            "supplier": "Supplier",
            "reorder_threshold": 1,
            "units_per_package": 1,
            "uom_id": 1,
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

def test_list_packages_filter_by_code(client):
    lot_id = _create_lot(client)
    loc_id = 1
    client.post("/packages", json=_payload(lot_id, loc_id, "FILTER_ME"))
    client.post("/packages", json=_payload(lot_id, loc_id, "OTHER"))

    resp = client.get("/packages", params={"code": "FILTER_ME"})
    assert resp.status_code == 200
    body = resp.json()
    assert all("FILTER_ME" in p["code"] for p in body)
    assert not any(p["code"] == "OTHER" for p in body)