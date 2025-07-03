import pytest
from datetime import date

# helpers --------------------------------------------------------------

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


def _payload(cat_id: int, uom_id: int, name: str = "Reagent", ref: str = "REF1"):
    return {
        "name": name,
        "ref": ref,
        "category_id": cat_id,
        "supplier": "Acme",
        "reorder_threshold": 5,
        "units_per_package": 10,
        "uom_id": uom_id,
        "storage_temp": "4C",
        "description": "Test chemical",
    }

# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

def test_create_product_success(client):
    cat_id = _create_category(client, "CHEM")
    uom_id = _create_uom(client, "bottle")

    resp = client.post("/products", json=_payload(cat_id, uom_id))
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["name"] == "Reagent"
    assert body["category_id"] == cat_id

# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

def test_get_products_list_filter(client):
    cat_id = _create_category(client, "LIST")
    uom_id = _create_uom(client, "piece")
    client.post("/products", json=_payload(cat_id, uom_id, name="Alpha", ref="A1"))
    client.post("/products", json=_payload(cat_id, uom_id, name="Beta", ref="B1"))

    resp = client.get("/products", params={"name": "Alpha"})
    assert resp.status_code == 200
    body = resp.json()
    assert all("Alpha" in p["name"] for p in body)
    assert not any(p["name"] == "Beta" for p in body)

# ---------------------------------------------------------------------------
# Retrieve / Update / Delete
# ---------------------------------------------------------------------------

def test_product_retrieve_update_delete_flow(client):
    cat_id = _create_category(client, "FLOW_C")
    uom_id = _create_uom(client, "pkg")
    pid = client.post("/products", json=_payload(cat_id, uom_id, name="FlowProd", ref="F1")).json()["id"]

    # retrieve
    resp = client.get(f"/products/{pid}")
    assert resp.status_code == 200
    assert resp.json()["id"] == pid

    # update
    resp = client.put(f"/products/{pid}", json={"units_per_package": 20})
    assert resp.status_code == 200
    assert resp.json()["units_per_package"] == 20

    # delete
    resp = client.delete(f"/products/{pid}")
    assert resp.status_code == 204

    resp = client.get(f"/products/{pid}")
    assert resp.status_code == 404 