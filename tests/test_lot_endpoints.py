def _create_product(client):
    return client.post(
        "/products",
        json={
            "name": "Prod1",
            "ref": "REF",
            "category_id": 1,
            "supplier": "Acme",
            "reorder_threshold": 1,
            "units_per_package": 2,
            "uom_id": 1,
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

def test_list_lots_filter_by_serial(client):
    pid = _create_product(client)
    client.post("/lots", json=_payload(pid, "FILTER_ME"))
    client.post("/lots", json=_payload(pid, "OTHER"))

    resp = client.get("/lots", params={"serial": "FILTER_ME"})
    assert resp.status_code == 200
    body = resp.json()
    assert all("FILTER_ME" in l["serial"] for l in body)
    assert not any(l["serial"] == "OTHER" for l in body)

def test_get_lot(client):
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