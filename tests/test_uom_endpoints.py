import pytest


def _payload(label: str = "UOM"):
    return {"label": label}


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

def test_create_uom_success(client):
    resp = client.post("/uoms", json=_payload("pkg1"))
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["label"] == "pkg1"


def test_create_uom_duplicate(client):
    client.post("/uoms", json=_payload("dup1"))
    resp = client.post("/uoms", json=_payload("dup1"))
    assert resp.status_code == 400


def test_create_uom_validation_error(client):
    resp = client.post("/uoms", json={})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

def test_get_uoms_list(client):
    client.post("/uoms", json=_payload("piece"))
    client.post("/uoms", json=_payload("bottle"))

    resp = client.get("/uoms")
    assert resp.status_code == 200
    labels = [u["label"] for u in resp.json()]
    assert {"piece", "bottle"}.issubset(labels)


def test_get_uoms_list_filter(client):
    client.post("/uoms", json=_payload("FILTER_X"))
    client.post("/uoms", json=_payload("OTHER"))

    resp = client.get("/uoms", params={"label": "FILTER_X"})
    assert resp.status_code == 200
    body = resp.json()
    assert all("FILTER_X" in u["label"] for u in body)
    assert not any(u["label"] == "OTHER" for u in body)


# ---------------------------------------------------------------------------
# Retrieve / Update / Delete
# ---------------------------------------------------------------------------

def test_get_update_delete_uom_flow(client):
    uid = client.post("/uoms", json=_payload("FLOW")).json()["id"]

    # retrieve
    resp = client.get(f"/uoms/{uid}")
    assert resp.status_code == 200
    assert resp.json()["id"] == uid

    # update
    resp = client.put(f"/uoms/{uid}", json={"label": "FLOW_UP"})
    assert resp.status_code == 200
    assert resp.json()["label"] == "FLOW_UP"

    # delete
    resp = client.delete(f"/uoms/{uid}")
    assert resp.status_code == 204

    # now not found
    resp = client.get(f"/uoms/{uid}")
    assert resp.status_code == 404 