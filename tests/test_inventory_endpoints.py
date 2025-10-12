import pytest
from datetime import date, timedelta

from app.models import (
    Category,
    UnitOfMeasure,
    StorageLocation,
    Product,
    Lot,
    Package,
    Transaction,
)
from app.models.enums import PackageStatus, TxType, TransactionStatus

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _bootstrap_stock(db, seed_test_data):
    """Get product from seed data."""
    prod = Product(
        name="Widget",
        ref="WGT1",
        category_id=seed_test_data["category_id"],
        supplier="Acme",
        reorder_threshold=0,
        units_per_package=10,
        uom_id=seed_test_data["uom_id"],
        storage_temp="RT",
        description="Simple widget",
    )
    db.add(prod)
    db.commit()
    return prod, db.get(StorageLocation, seed_test_data["location_id"])


def _noop_printer(monkeypatch):
    """Disable actual label printing during tests."""
    monkeypatch.setattr("app.core.utils.print_batch", lambda lines: None, raising=False)
    monkeypatch.setattr("app.services.inventory.print_batch", lambda lines: None, raising=False)

# ---------------------------------------------------------------------------
# Check-in endpoint
# ---------------------------------------------------------------------------

def test_checkin_success(client, db, monkeypatch, seed_test_data):
    _noop_printer(monkeypatch)
    product, location = _bootstrap_stock(db, seed_test_data)

    payload = {
        "note": "Initial stock",
        "lines": [
            {
                "product_id": product.id,
                "lot_number": "LOT123",
                "quantity": 3,
                "storage_location_id": location.id,
                "expiration": (date.today() + timedelta(days=365)).isoformat(),
            }
        ],
    }

    resp = client.post("/inventory/checkin", json=payload)
    assert resp.status_code == 201, resp.text
    batch_id = resp.json()["batch_id"]
    assert batch_id > 0

    # Validate database effects
    lot = db.query(Lot).filter_by(product_id=product.id, serial="LOT123").one()
    pkgs = db.query(Package).filter_by(lot_id=lot.id).all()
    assert len(pkgs) == 3  # 3 packages created
    assert all(p.units_remaining == product.units_per_package for p in pkgs)

    tx = db.get(Transaction, batch_id)
    assert tx.type == TxType.check_in
    assert tx.status == TransactionStatus.completed
    assert len(tx.transaction_lines) == 3


def test_checkin_existing_lot_upsert(monkeypatch, client, db, seed_test_data):
    _noop_printer(monkeypatch)
    product, location = _bootstrap_stock(db, seed_test_data)

    # Pre-create a lot with earlier expiry and 1 package
    earlier = date.today() + timedelta(days=180)
    lot = Lot(
        serial="LOTX",
        product_id=product.id,
        storage_location_id=location.id,
        expiration_date=earlier,
    )
    db.add(lot)
    db.flush()
    pkg = Package(
        lot_id=lot.id,
        seq=1,
        barcode=f"{product.id}-LOTX-01",
        units_remaining=product.units_per_package,
        storage_location_id=location.id,
        status=PackageStatus.stock,
    )
    db.add(pkg) 
    db.commit()

    # Check-in with same lot but later expiration + 2 new packages
    payload = {
        "note": "Restock",
        "lines": [
            {
                "product_id": product.id,
                "lot_number": "LOTX",
                "quantity": 2,
                "storage_location_id": location.id,
                "expiration": (date.today() + timedelta(days=365)).isoformat(),  # later
            }
        ],
    }

    resp = client.post("/inventory/checkin", json=payload)
    assert resp.status_code == 201

    # Lot expiry should remain the earlier one
    db.refresh(lot)
    assert lot.expiration_date == earlier

    pkgs = db.query(Package).filter_by(lot_id=lot.id).order_by(Package.seq).all()
    assert len(pkgs) == 3  # total packages = 1 existing + 2 new
    assert pkgs[-1].seq == 3  # sequence continued without overlap


def test_checkin_product_not_found(client, db, monkeypatch, seed_test_data):
    _noop_printer(monkeypatch)
    # Only use location from seed data
    _, location = _bootstrap_stock(db, seed_test_data)
    db.query(Product).delete()
    db.commit()

    payload = {
        "note": "Bad product",
        "lines": [
            {
                "product_id": 999,
                "lot_number": "X",
                "quantity": 1,
                "storage_location_id": location.id,
                "expiration": (date.today() + timedelta(days=100)).isoformat(),
            }
        ],
    }

    resp = client.post("/inventory/checkin", json=payload)
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


def test_checkin_location_not_found(client, db, monkeypatch, seed_test_data):
    _noop_printer(monkeypatch)
    product, _ = _bootstrap_stock(db, seed_test_data)

    payload = {
        "note": "Bad location",
        "lines": [
            {
                "product_id": product.id,
                "lot_number": "L1",
                "quantity": 1,
                "storage_location_id": 888,  # invalid
                "expiration": (date.today() + timedelta(days=100)).isoformat(),
            }
        ],
    }

    resp = client.post("/inventory/checkin", json=payload)
    assert resp.status_code == 404

# ---------------------------------------------------------------------------
# Additional Checkout edge cases
# ---------------------------------------------------------------------------

def _start_checkout(client, product_id, qty):
    resp = client.post(
        "/inventory/checkout/preview",
        json={"lines": [{"product_id": product_id, "quantity": qty}]},
    )
    assert resp.status_code == 201
    return resp.json()


def test_checkout_preview_bad_product(client):
    resp = client.post(
        "/inventory/checkout/preview",
        json={"lines": [{"product_id": 12345, "quantity": 1}]},
    )
    assert resp.status_code == 404


def test_checkout_confirm_twice(client, db, monkeypatch, seed_test_data):
    _noop_printer(monkeypatch)
    product, location = _bootstrap_stock(db, seed_test_data)

    # First check-in some stock so checkout has something to pick
    payload_ci = {
        "lines": [
            {
                "product_id": product.id,
                "lot_number": "CHK",
                "quantity": 1,
                "storage_location_id": location.id,
                "expiration": (date.today() + timedelta(days=365)).isoformat(),
            }
        ]
    }
    client.post("/inventory/checkin", json=payload_ci)

    preview = _start_checkout(client, product.id, 5)
    checkout_id = preview["checkout_id"]

    # First confirm – should succeed
    resp1 = client.post("/inventory/checkout/confirm", json={"checkout_id": checkout_id})
    assert resp1.status_code == 200

    # Second confirm – should fail as status is now completed
    resp2 = client.post("/inventory/checkout/confirm", json={"checkout_id": checkout_id})
    assert resp2.status_code == 400
    assert "not pending" in resp2.json()["detail"].lower() 


def test_expired_packages_excluded_from_checkout(client, db, monkeypatch, seed_test_data):
    _noop_printer(monkeypatch)
    # Create product that uses expiration
    prod = Product(
        name="Expiring",
        ref="EXP1",
        category_id=seed_test_data["category_id"],
        supplier="Acme",
        reorder_threshold=0,
        units_per_package=10,
        uom_id=seed_test_data["uom_id"],
        storage_temp="RT",
        description="",
        allow_expiration=True,
    )
    db.add(prod)
    db.commit()
    location = db.get(StorageLocation, seed_test_data["location_id"])

    # Check-in one expired package (yesterday)
    from datetime import date, timedelta
    payload_ci = {
        "lines": [
            {
                "product_id": prod.id,
                "lot_number": "E1",
                "quantity": 1,
                "storage_location_id": location.id,
                "expiration": (date.today() - timedelta(days=1)).isoformat(),
            }
        ]
    }
    client.post("/inventory/checkin", json=payload_ci)

    # Attempt checkout preview – should fail with insufficient stock (expired excluded)
    resp = client.post(
        "/inventory/checkout/preview",
        json={"lines": [{"product_id": prod.id, "quantity": 1}]},
    )
    assert resp.status_code == 409
    assert "insufficient" in resp.json()["detail"].lower()


def test_non_expiring_product_allows_checkout_even_with_expiration_date(client, db, monkeypatch, seed_test_data):
    _noop_printer(monkeypatch)
    # Product that does not use expiration
    prod = Product(
        name="NoExpire",
        ref="NOEXP",
        category_id=seed_test_data["category_id"],
        supplier="Acme",
        reorder_threshold=0,
        units_per_package=5,
        uom_id=seed_test_data["uom_id"],
        storage_temp="RT",
        description="",
        allow_expiration=False,
    )
    db.add(prod)
    db.commit()
    location = db.get(StorageLocation, seed_test_data["location_id"])

    # Check-in a package with a past 'expiration_date' value; it should be ignored for this product
    from datetime import date, timedelta
    payload_ci = {
        "lines": [
            {
                "product_id": prod.id,
                "lot_number": "N1",
                "quantity": 1,
                "storage_location_id": location.id,
                "expiration": (date.today() - timedelta(days=365)).isoformat(),
            }
        ]
    }
    client.post("/inventory/checkin", json=payload_ci)

    # Can preview and then confirm checkout
    preview = client.post(
        "/inventory/checkout/preview",
        json={"lines": [{"product_id": prod.id, "quantity": 1}]},
    )
    assert preview.status_code == 201
    checkout_id = preview.json()["checkout_id"]

    confirm = client.post("/inventory/checkout/confirm", json={"checkout_id": checkout_id})
    assert confirm.status_code == 200