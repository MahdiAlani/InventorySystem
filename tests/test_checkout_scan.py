import pytest
from datetime import date, timedelta

from app.models import Product, Lot, Package, Transaction
from app.models.enums import PackageStatus, TxType, TransactionStatus


def _create_product(db, seed_test_data, *, name="NP", allow_expiration=False, packages_only=False, units_per_package=10):
    prod = Product(
        name=name,
        ref=name,
        category_id=seed_test_data["category_id"],
        supplier="Acme",
        reorder_threshold=0,
        units_per_package=units_per_package,
        uom_id=seed_test_data["uom_id"],
        storage_temp="RT",
        description="",
        allow_expiration=allow_expiration,
        packages_only=packages_only,
    )
    db.add(prod)
    db.commit()
    return prod


def _checkin(client, product_id: int, location_id: int, lot_serial: str, qty: int, exp: date | None):
    payload = {
        "note": "seed",
        "lines": [
            {
                "product_id": product_id,
                "lot_number": lot_serial,
                "quantity": qty,
                "storage_location_id": location_id,
                # For non-expiring products the service ignores expiration
                "expiration": (exp.isoformat() if exp else date.today().isoformat()),
            }
        ],
    }
    resp = client.post("/inventory/checkin", json=payload)
    assert resp.status_code == 201, resp.text


def _start_checkout(client, product_id: int, qty: int):
    resp = client.post(
        "/inventory/checkout/preview",
        json={"lines": [{"product_id": product_id, "quantity": qty}]},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["checkout_id"]


def test_nonexp_units_scan_allocation_flow(client, db, seed_test_data):
    """
    How it should work (non-expiring, units-based product):
    - Checkout creates a single flexible line per product for the total requested units.
    - Scanning a specific package allocates the requested units from that package first.
    - Multiple scans aggregate until the required total is satisfied.
    - Finalizing deducts precisely the allocated units from packages.
    """
    prod = _create_product(db, seed_test_data, name="NoExpUnits", allow_expiration=False, packages_only=False, units_per_package=10)
    location_id = seed_test_data["location_id"]

    # Two packages with 10 units each
    _checkin(client, prod.id, location_id, "NX1", 2, None)

    # Grab barcodes for assertions
    lot = db.query(Lot).filter_by(product_id=prod.id, serial="NX1").one()
    pkgs = db.query(Package).filter_by(lot_id=lot.id).order_by(Package.seq).all()
    b1, b2 = pkgs[0].barcode, pkgs[1].barcode

    checkout_id = _start_checkout(client, prod.id, qty=15)

    # Allocate 7 units from first package
    r1 = client.post("/inventory/checkout/scan", json={
        "checkout_id": checkout_id,
        "product_id": prod.id,
        "barcode": b1,
        "requested_units": 7,
    })
    assert r1.status_code == 200, r1.text
    assert r1.json()["total_units_for_product"] == 7

    # Duplicate scan on same package should now be rejected
    r2 = client.post("/inventory/checkout/scan", json={
        "checkout_id": checkout_id,
        "product_id": prod.id,
        "barcode": b1,
        "requested_units": 3,
    })
    assert r2.status_code == 400
    assert "already been allocated" in r2.json()["detail"].lower()

    # Allocate remaining 8 units from second package should cap to 8 (package has 10 units)
    r3 = client.post("/inventory/checkout/scan", json={
        "checkout_id": checkout_id,
        "product_id": prod.id,
        "barcode": b2,
        "requested_units": 8,
    })
    assert r3.status_code == 200, r3.text
    assert r3.json()["total_units_for_product"] == 15

    # Finalize
    fin = client.post("/inventory/checkout/confirm", json={"checkout_id": checkout_id})
    assert fin.status_code == 200

    # Validate package units remaining: first should be 3 (10-7), second should be 2 (10-8)
    db.refresh(pkgs[0]); db.refresh(pkgs[1])
    assert pkgs[0].units_remaining == 3
    assert pkgs[1].units_remaining == 2


def test_nonexp_packages_only_scan_allocation_flow(client, db, seed_test_data):
    """
    How it should work (non-expiring, packages-only product):
    - Checkout requests N packages; scans allocate whole packages one per scan.
    - Scanning the same package twice is rejected.
    - Finalization consumes scanned packages entirely.
    """
    prod = _create_product(db, seed_test_data, name="NoExpPkg", allow_expiration=False, packages_only=True, units_per_package=12)
    location_id = seed_test_data["location_id"]

    _checkin(client, prod.id, location_id, "NP1", 3, None)
    lot = db.query(Lot).filter_by(product_id=prod.id, serial="NP1").one()
    pkgs = db.query(Package).filter_by(lot_id=lot.id).order_by(Package.seq).all()
    b1, b2, b3 = pkgs[0].barcode, pkgs[1].barcode, pkgs[2].barcode

    checkout_id = _start_checkout(client, prod.id, qty=2)

    r1 = client.post("/inventory/checkout/scan", json={
        "checkout_id": checkout_id,
        "product_id": prod.id,
        "barcode": b1,
        "requested_units": 1,
    })
    assert r1.status_code == 200
    assert r1.json()["total_units_for_product"] == 1

    r2 = client.post("/inventory/checkout/scan", json={
        "checkout_id": checkout_id,
        "product_id": prod.id,
        "barcode": b2,
        "requested_units": 1,
    })
    assert r2.status_code == 200
    assert r2.json()["total_units_for_product"] == 2

    # Duplicate scan rejected
    r_dup = client.post("/inventory/checkout/scan", json={
        "checkout_id": checkout_id,
        "product_id": prod.id,
        "barcode": b2,
        "requested_units": 1,
    })
    assert r_dup.status_code == 400

    fin = client.post("/inventory/checkout/confirm", json={"checkout_id": checkout_id})
    assert fin.status_code == 200

    db.refresh(pkgs[0]); db.refresh(pkgs[1]); db.refresh(pkgs[2])
    assert pkgs[0].units_remaining == 0
    assert pkgs[1].units_remaining == 0
    assert pkgs[2].units_remaining == 1  # untouched package in packages_only mode


def test_scan_wrong_product_rejected(client, db, seed_test_data):
    """
    How it should work (guardrails):
    - Scanning a barcode from a different product than the checkout line is rejected.
    """
    a = _create_product(db, seed_test_data, name="A", allow_expiration=False, packages_only=False, units_per_package=5)
    b = _create_product(db, seed_test_data, name="B", allow_expiration=False, packages_only=False, units_per_package=5)
    location_id = seed_test_data["location_id"]

    _checkin(client, a.id, location_id, "LA", 1, None)
    _checkin(client, b.id, location_id, "LB", 1, None)

    # Get a barcode for product B
    lot_b = db.query(Lot).filter_by(product_id=b.id, serial="LB").one()
    pkg_b = db.query(Package).filter_by(lot_id=lot_b.id).first()

    checkout_id = _start_checkout(client, a.id, qty=1)

    # Try to scan product B barcode into product A checkout
    r = client.post("/inventory/checkout/scan", json={
        "checkout_id": checkout_id,
        "product_id": a.id,
        "barcode": pkg_b.barcode,
        "requested_units": 1,
    })
    assert r.status_code == 400
    assert "not for the requested product" in r.json()["detail"].lower()
