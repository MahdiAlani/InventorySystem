"""Tests for per_unit_threshold feature on Product model."""
import pytest
from datetime import date, timedelta
from app.models import Product, Lot, Package, Department
from app.models.enums import PackageStatus
from app.services.inventory import get_stock_level_for_product
from app.services.notifications import notify_daily_low_stock


def test_per_unit_threshold_counts_units(db, seed_test_data):
    """When per_unit_threshold=True, stock level should count total units, not packages."""
    # Create a product with per_unit_threshold=True, threshold=50, 10 units per package
    product = Product(
        name="Unit Threshold Product",
        ref="UTP001",
        category_id=seed_test_data["category_id"],
        supplier="TestSupplier",
        reorder_threshold=50,
        units_per_package=10,
        uom_id=seed_test_data["uom_id"],
        storage_temp="RT",
        description="Test product",
        per_unit_threshold=True,
        allow_expiration=True
    )
    db.add(product)
    db.commit()

    # Create a lot
    lot = Lot(
        product_id=product.id,
        serial="LOT001",
        storage_location_id=seed_test_data["location_id"],
        expiration_date=date.today() + timedelta(days=365)
    )
    db.add(lot)
    db.commit()

    # Add 3 unopened packages (3 * 10 = 30 units total)
    for i in range(3):
        pkg = Package(
            barcode=f"PKG00{i+1}",
            lot_id=lot.id,
            storage_location_id=seed_test_data["location_id"],
            units_remaining=10,
            status=PackageStatus.stock,
            expiration_date=date.today() + timedelta(days=365)
        )
        db.add(pkg)
    db.commit()

    # Stock level should be 30 units (not 3 packages)
    stock_level = get_stock_level_for_product(product, db)
    assert stock_level == 30, f"Expected 30 units, got {stock_level}"


def test_package_threshold_counts_packages(db, seed_test_data):
    """When per_unit_threshold=False (default), stock level should count packages, not units."""
    # Create a product with per_unit_threshold=False, threshold=5, 10 units per package
    product = Product(
        name="Package Threshold Product",
        ref="PTP001",
        category_id=seed_test_data["category_id"],
        supplier="TestSupplier",
        reorder_threshold=5,
        units_per_package=10,
        uom_id=seed_test_data["uom_id"],
        storage_temp="RT",
        description="Test product",
        per_unit_threshold=False,
        allow_expiration=True
    )
    db.add(product)
    db.commit()

    # Create a lot
    lot = Lot(
        product_id=product.id,
        serial="LOT002",
        storage_location_id=seed_test_data["location_id"],
        expiration_date=date.today() + timedelta(days=365)
    )
    db.add(lot)
    db.commit()

    # Add 3 unopened packages
    for i in range(3):
        pkg = Package(
            barcode=f"PKG10{i+1}",
            lot_id=lot.id,
            storage_location_id=seed_test_data["location_id"],
            units_remaining=10,
            status=PackageStatus.stock,
            expiration_date=date.today() + timedelta(days=365)
        )
        db.add(pkg)
    db.commit()

    # Stock level should be 3 packages (not 30 units)
    stock_level = get_stock_level_for_product(product, db)
    assert stock_level == 3, f"Expected 3 packages, got {stock_level}"


def test_expired_packages_excluded_from_unit_count(db, seed_test_data):
    """Expired packages should not be counted in unit-based threshold."""
    product = Product(
        name="Unit Threshold with Expiry",
        ref="UTE001",
        category_id=seed_test_data["category_id"],
        supplier="TestSupplier",
        reorder_threshold=50,
        units_per_package=10,
        uom_id=seed_test_data["uom_id"],
        storage_temp="RT",
        description="Test product",
        per_unit_threshold=True,
        allow_expiration=True
    )
    db.add(product)
    db.commit()

    lot = Lot(
        product_id=product.id,
        serial="LOT003",
        storage_location_id=seed_test_data["location_id"],
        expiration_date=date.today() + timedelta(days=365)
    )
    db.add(lot)
    db.commit()

    # Add 2 unexpired packages (20 units)
    for i in range(2):
        pkg = Package(
            barcode=f"PKG20{i+1}",
            lot_id=lot.id,
            storage_location_id=seed_test_data["location_id"],
            units_remaining=10,
            status=PackageStatus.stock,
            expiration_date=date.today() + timedelta(days=30)
        )
        db.add(pkg)

    # Add 2 expired packages (should not count)
    for i in range(2):
        pkg = Package(
            barcode=f"PKG21{i+1}",
            lot_id=lot.id,
            storage_location_id=seed_test_data["location_id"],
            units_remaining=10,
            status=PackageStatus.stock,
            expiration_date=date.today() - timedelta(days=1)
        )
        db.add(pkg)
    db.commit()

    # Stock level should be 20 units (only unexpired packages)
    stock_level = get_stock_level_for_product(product, db)
    assert stock_level == 20, f"Expected 20 units, got {stock_level}"


def test_low_stock_notification_per_unit_threshold(db, monkeypatch, seed_test_data):
    """Test that low stock notifications use correct unit label based on threshold type."""
    sent_emails = []

    def mock_send(recipients, subject, body):
        sent_emails.append({"recipients": recipients, "subject": subject, "body": body})

    monkeypatch.setattr("app.services.notifications.send_email", mock_send)

    # Create department with email
    dept = Department(name="TestDept", email_list="test@example.com")
    db.add(dept)
    db.commit()

    # Create product with per_unit_threshold=True, threshold=25
    product = Product(
        name="Low Stock Unit Product",
        ref="LSU001",
        category_id=seed_test_data["category_id"],
        supplier="TestSupplier",
        reorder_threshold=25,
        units_per_package=10,
        uom_id=seed_test_data["uom_id"],
        storage_temp="RT",
        description="Test",
        department_id=dept.id,
        per_unit_threshold=True,
        allow_expiration=True
    )
    db.add(product)
    db.commit()

    lot = Lot(
        product_id=product.id,
        serial="LOT004",
        storage_location_id=seed_test_data["location_id"],
        expiration_date=date.today() + timedelta(days=365)
    )
    db.add(lot)
    db.commit()

    # Add 2 packages = 20 units (below threshold of 25)
    for i in range(2):
        pkg = Package(
            barcode=f"PKG30{i+1}",
            lot_id=lot.id,
            storage_location_id=seed_test_data["location_id"],
            units_remaining=10,
            status=PackageStatus.stock,
            expiration_date=date.today() + timedelta(days=365)
        )
        db.add(pkg)
    db.commit()

    # Send notifications
    notify_daily_low_stock(db)

    # Should have sent one email
    assert len(sent_emails) == 1
    email_body = sent_emails[0]["body"]
    
    # Verify it says "units" not "packages"
    assert "units" in email_body.lower()
    assert "20 units" in email_body
    assert "25 units" in email_body


def test_low_stock_notification_package_threshold(db, monkeypatch, seed_test_data):
    """Test that low stock notifications use package count when per_unit_threshold=False."""
    sent_emails = []

    def mock_send(recipients, subject, body):
        sent_emails.append({"recipients": recipients, "subject": subject, "body": body})

    monkeypatch.setattr("app.services.notifications.send_email", mock_send)

    # Create department with email
    dept = Department(name="TestDept2", email_list="test@example.com")
    db.add(dept)
    db.commit()

    # Create product with per_unit_threshold=False, threshold=3
    product = Product(
        name="Low Stock Package Product",
        ref="LSP001",
        category_id=seed_test_data["category_id"],
        supplier="TestSupplier",
        reorder_threshold=3,
        units_per_package=10,
        uom_id=seed_test_data["uom_id"],
        storage_temp="RT",
        description="Test",
        department_id=dept.id,
        per_unit_threshold=False,
        allow_expiration=True
    )
    db.add(product)
    db.commit()

    lot = Lot(
        product_id=product.id,
        serial="LOT005",
        storage_location_id=seed_test_data["location_id"],
        expiration_date=date.today() + timedelta(days=365)
    )
    db.add(lot)
    db.commit()

    # Add 2 packages (below threshold of 3)
    for i in range(2):
        pkg = Package(
            barcode=f"PKG40{i+1}",
            lot_id=lot.id,
            storage_location_id=seed_test_data["location_id"],
            units_remaining=10,
            status=PackageStatus.stock,
            expiration_date=date.today() + timedelta(days=365)
        )
        db.add(pkg)
    db.commit()

    # Send notifications
    notify_daily_low_stock(db)

    # Should have sent one email
    assert len(sent_emails) == 1
    email_body = sent_emails[0]["body"]
    
    # Verify it says "packages"
    assert "packages" in email_body.lower()
    assert "2 packages" in email_body
    assert "3 packages" in email_body


def test_opened_packages_not_counted(db, seed_test_data):
    """Partially used packages should not be counted in stock level."""
    product = Product(
        name="Opened Package Test",
        ref="OPT001",
        category_id=seed_test_data["category_id"],
        supplier="TestSupplier",
        reorder_threshold=20,
        units_per_package=10,
        uom_id=seed_test_data["uom_id"],
        storage_temp="RT",
        description="Test",
        per_unit_threshold=True,
        allow_expiration=True
    )
    db.add(product)
    db.commit()

    lot = Lot(
        product_id=product.id,
        serial="LOT006",
        storage_location_id=seed_test_data["location_id"],
        expiration_date=date.today() + timedelta(days=365)
    )
    db.add(lot)
    db.commit()

    # Add 2 unopened packages (20 units)
    for i in range(2):
        pkg = Package(
            barcode=f"PKG50{i+1}",
            lot_id=lot.id,
            storage_location_id=seed_test_data["location_id"],
            units_remaining=10,
            status=PackageStatus.stock,
            expiration_date=date.today() + timedelta(days=365)
        )
        db.add(pkg)

    # Add 1 opened package (only 5 units remaining, should not count)
    pkg = Package(
        barcode="PKG503",
        lot_id=lot.id,
        storage_location_id=seed_test_data["location_id"],
        units_remaining=5,
        status=PackageStatus.stock,
        expiration_date=date.today() + timedelta(days=365)
    )
    db.add(pkg)
    db.commit()

    # Stock level should be 20 units (only full packages)
    stock_level = get_stock_level_for_product(product, db)
    assert stock_level == 20, f"Expected 20 units (opened packages excluded), got {stock_level}"
