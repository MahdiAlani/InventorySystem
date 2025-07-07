from datetime import date, timedelta
import pytest
from sqlalchemy import select

from app.models import Product, Lot, Package, Transaction, TransactionLine
from app.models.enums import PackageStatus, TxType


def _setup_product(db) -> Product:
    """Create a test product with 10 units per package."""
    product = Product(
        name="Test Tips",
        ref="TT100",
        category_id=1,  # Assuming category 1 exists from fixtures
        supplier="TestCo",
        units_per_package=10,
        uom_id=1,  # Assuming UOM 1 exists from fixtures
        storage_temp="Room temp",
        description="Test product",
    )
    db.add(product)
    db.flush()
    return product


def _setup_lot_with_packages(db, product: Product, serial: str, num_packages: int = 3) -> Lot:
    """Create a lot with N full packages."""
    lot = Lot(
        serial=serial,
        product_id=product.id,
        quantity_remaining=num_packages * product.units_per_package,
        storage_location_id=1,  # Assuming location 1 exists from fixtures
        expiration_date=date.today() + timedelta(days=90),
    )
    db.add(lot)
    db.flush()

    # Create packages, all full
    for seq in range(1, num_packages + 1):
        pkg = Package(
            lot_id=lot.id,
            seq=seq,
            barcode=f"{serial}-{seq:02}",
            units_remaining=product.units_per_package,
            storage_location_id=1,
            status=PackageStatus.stock,
        )
        db.add(pkg)

    db.flush()
    return lot


@pytest.fixture
def checkout_fixtures(db):
    """Setup products and lots for checkout tests."""
    product = _setup_product(db)
    
    # Create two lots with different dates
    older_lot = _setup_lot_with_packages(db, product, "OLD-001", num_packages=2)  # 20 units
    newer_lot = _setup_lot_with_packages(db, product, "NEW-001", num_packages=1)  # 10 units

    # Open one package in the older lot (remove 3 units)
    first_pkg = db.query(Package).filter_by(lot_id=older_lot.id, seq=1).one()
    first_pkg.units_remaining = 7
    older_lot.quantity_remaining -= 3

    db.commit()
    return {"product": product, "older_lot": older_lot, "newer_lot": newer_lot}


def test_checkout_preview_opened_first(client, checkout_fixtures):
    """Verify that opened packages are suggested first."""
    payload = {
        "lines": [
            {"product_id": checkout_fixtures["product"].id, "quantity": 5}  # Request fewer than in opened package
        ]
    }

    resp = client.post("/inventory/checkout/preview", json=payload)
    assert resp.status_code == 201, resp.text

    packages = resp.json()["packages"]
    assert len(packages) == 1  # Should only need one package
    
    # Should be the opened package from older lot
    pkg = packages[0]
    assert "OLD-001-01" in pkg["barcode"]  # First package of older lot
    assert pkg["units_to_pick"] == 5


def test_checkout_preview_fifo_order(client, checkout_fixtures):
    """Verify FIFO order when requesting multiple packages."""
    payload = {
        "lines": [
            {"product_id": checkout_fixtures["product"].id, "quantity": 25}  # Need multiple packages
        ]
    }

    resp = client.post("/inventory/checkout/preview", json=payload)
    assert resp.status_code == 201

    packages = resp.json()["packages"]
    assert len(packages) == 3  # Should need all three packages
    
    # Should get opened package first
    assert "OLD-001-01" in packages[0]["barcode"]
    assert packages[0]["units_to_pick"] == 7  # All remaining in opened package
    
    # Then the full package from same (older) lot
    assert "OLD-001-02" in packages[1]["barcode"]
    assert packages[1]["units_to_pick"] == 10  # Full package
    
    # Finally from newer lot
    assert "NEW-001-01" in packages[2]["barcode"]
    assert packages[2]["units_to_pick"] == 8  # Remainder needed


def test_checkout_preview_insufficient_stock(client, checkout_fixtures):
    """Verify proper error when requesting more than available."""
    payload = {
        "lines": [
            {"product_id": checkout_fixtures["product"].id, "quantity": 50}  # More than 30 available
        ]
    }

    resp = client.post("/inventory/checkout/preview", json=payload)
    assert resp.status_code == 409  # Conflict
    assert "Insufficient stock" in resp.json()["detail"]


def test_checkout_confirm_success(client, checkout_fixtures):
    """Test a successful end-to-end checkout flow."""
    # First preview
    preview_payload = {
        "lines": [
            {"product_id": checkout_fixtures["product"].id, "quantity": 12}  # Need 2 packages
        ]
    }

    preview_resp = client.post("/inventory/checkout/preview", json=preview_payload)
    assert preview_resp.status_code == 201
    
    checkout_id = preview_resp.json()["checkout_id"]
    packages = preview_resp.json()["packages"]
    assert len(packages) == 2

    # Then confirm
    confirm_payload = {
        "checkout_id": checkout_id,
        "packages": [
            {"barcode": p["barcode"], "units": p["units_to_pick"]}
            for p in packages
        ]
    }

    confirm_resp = client.post("/inventory/checkout/confirm", json=confirm_payload)
    assert confirm_resp.status_code == 200

    # Verify database state
    db = next(client.app.dependency_overrides[get_db]())
    
    # Check packages
    pkg1 = db.query(Package).filter_by(barcode=packages[0]["barcode"]).one()
    pkg2 = db.query(Package).filter_by(barcode=packages[1]["barcode"]).one()
    
    assert pkg1.units_remaining == 0  # Used all 7 from opened package
    assert pkg2.units_remaining == 5  # Used 5 from second package
    assert pkg1.reserved_by_id is None  # Reservation cleared
    assert pkg2.reserved_by_id is None  # Reservation cleared

    # Check transaction
    tx = db.get(Transaction, checkout_id)
    assert tx.type == TxType.check_out
    
    # Should have one line per lot (both packages were from older lot)
    lines = db.query(TransactionLine).filter_by(transaction_id=checkout_id).all()
    assert len(lines) == 1
    assert lines[0].quantity_change == -12  # Negative for checkout


def test_checkout_confirm_wrong_user(client, checkout_fixtures, test_user2):
    """Verify can't confirm another user's checkout."""
    # Start checkout as first user
    preview_resp = client.post("/inventory/checkout/preview", json={
        "lines": [{"product_id": checkout_fixtures["product"].id, "quantity": 5}]
    })
    assert preview_resp.status_code == 201
    checkout_id = preview_resp.json()["checkout_id"]
    packages = preview_resp.json()["packages"]

    # Try to confirm as second user
    headers = {"Authorization": f"Bearer {test_user2.token}"}
    confirm_resp = client.post(
        "/inventory/checkout/confirm",
        json={
            "checkout_id": checkout_id,
            "packages": [{"barcode": p["barcode"], "units": p["units_to_pick"]} for p in packages]
        },
        headers=headers,
    )
    assert confirm_resp.status_code == 400
    assert "different user" in confirm_resp.json()["detail"].lower()


def test_checkout_confirm_partial_units(client, checkout_fixtures):
    """Verify can take fewer units than initially reserved."""
    # Preview full package
    preview_resp = client.post("/inventory/checkout/preview", json={
        "lines": [{"product_id": checkout_fixtures["product"].id, "quantity": 10}]
    })
    assert preview_resp.status_code == 201
    checkout_id = preview_resp.json()["checkout_id"]
    packages = preview_resp.json()["packages"]

    # Confirm only partial units
    confirm_resp = client.post("/inventory/checkout/confirm", json={
        "checkout_id": checkout_id,
        "packages": [{"barcode": packages[0]["barcode"], "units": 5}]  # Take only half
    })
    assert confirm_resp.status_code == 200

    # Verify package still has remaining units
    db = next(client.app.dependency_overrides[get_db]())
    pkg = db.query(Package).filter_by(barcode=packages[0]["barcode"]).one()
    assert pkg.units_remaining == 5  # Started with 10, took 5
    assert pkg.reserved_by_id is None  # Reservation cleared 