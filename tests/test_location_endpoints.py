import pytest


def _payload(name: str = "LOC", temp: float = 4.0):
    return {
        "name": name,
        "temperature": temp,
    }

def test_list_locations(client):
    client.post("/locations", json=_payload("FREEZER", -20))
    client.post("/locations", json=_payload("ROOM", 22))

    resp = client.get("/locations")
    assert resp.status_code == 200
    names = [l["name"] for l in resp.json()]
    assert {"FREEZER", "ROOM"}.issubset(names)


def test_list_locations_filter_by_name(client):
    client.post("/locations", json=_payload("FILTER_ME", 10))
    client.post("/locations", json=_payload("OTHER", 10))

    resp = client.get("/locations", params={"name": "FILTER_ME"})
    assert resp.status_code == 200
    body = resp.json()
    assert all("FILTER_ME" in l["name"] for l in body)
    assert not any(l["name"] == "OTHER" for l in body)


def test_list_locations_filter_by_temp_range(client):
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