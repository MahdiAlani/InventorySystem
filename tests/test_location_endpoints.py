import pytest


def _payload(name: str = "LOC", temp: float = 4.0):
    return {
        "name": name,
        "temperature": temp,
    }


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

def test_create_location_success(client):
    resp = client.post("/locations", json=_payload("MAIN", 20.0))
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["name"] == "MAIN"
    assert body["temperature"] == 20.0


def test_create_location_duplicate(client):
    client.post("/locations", json=_payload("DUP", 5.0))
    resp = client.post("/locations", json=_payload("DUP", 2.0))
    assert resp.status_code == 400


def test_create_location_validation_error(client):
    resp = client.post("/locations", json={"name": "X"})  # missing temperature
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

def test_get_locations_list(client):
    client.post("/locations", json=_payload("FREEZER", -20))
    client.post("/locations", json=_payload("ROOM", 22))

    resp = client.get("/locations")
    assert resp.status_code == 200
    names = [l["name"] for l in resp.json()]
    assert {"FREEZER", "ROOM"}.issubset(names)


def test_get_locations_filter_by_name(client):
    client.post("/locations", json=_payload("FILTER_ME", 10))
    client.post("/locations", json=_payload("OTHER", 10))

    resp = client.get("/locations", params={"name": "FILTER_ME"})
    assert resp.status_code == 200
    body = resp.json()
    assert all("FILTER_ME" in l["name"] for l in body)
    assert not any(l["name"] == "OTHER" for l in body)


def test_get_locations_filter_by_temp_range(client):
    client.post("/locations", json=_payload("COLD", 2))
    client.post("/locations", json=_payload("HOT", 30))

    resp = client.get("/locations", params={"min_temp": 25})
    assert resp.status_code == 200
    body = resp.json()
    assert any(l["name"] == "HOT" for l in body)
    assert all(l["temperature"] >= 25 for l in body)

    resp = client.get("/locations", params={"max_temp": 5})
    assert resp.status_code == 200
    body = resp.json()
    assert any(l["name"] == "COLD" for l in body)
    assert all(l["temperature"] <= 5 for l in body)


# ---------------------------------------------------------------------------
# Retrieve / Update / Delete
# ---------------------------------------------------------------------------

def test_location_retrieve_update_delete_flow(client):
    lid = client.post("/locations", json=_payload("FLOW_LOC", 15)).json()["id"]

    # retrieve
    resp = client.get(f"/locations/{lid}")
    assert resp.status_code == 200
    assert resp.json()["id"] == lid

    # update
    resp = client.put(f"/locations/{lid}", json={"temperature": 18})
    assert resp.status_code == 200
    assert resp.json()["temperature"] == 18

    # delete
    resp = client.delete(f"/locations/{lid}")
    assert resp.status_code == 204

    resp = client.get(f"/locations/{lid}")
    assert resp.status_code == 404 