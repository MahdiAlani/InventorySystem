import pytest
from datetime import date
from app.services.product import create_product
from app.services.lots import create_lot
from app.services.packages import create_package
from app.schemas.product import ProductCreate
from app.schemas.lot import LotCreate
from app.schemas.package import PackageCreate
from app.models.enums import PackageStatus

def _create_test_product(db, seed_test_data):
    """Helper to create a test product using the service."""
    product_data = ProductCreate(
        name="Test Product",
        ref="TEST-001",
        category_id=seed_test_data["category_id"],
        supplier="Test Supplier",
        reorder_threshold=10,
        units_per_package=1,
        uom_id=seed_test_data["uom_id"],
        storage_temp="Room Temperature",
        description="Test Description"
    )
    return create_product(data=product_data, db=db)

def _create_test_lot(db, product_id, seed_test_data):
    """Helper to create a test lot using the service."""
    lot_data = LotCreate(
        serial="TEST-LOT",
        product_id=product_id,
        expiration_date=date(2031, 1, 1),
        storage_location_id=seed_test_data["location_id"]
    )
    return create_lot(data=lot_data, db=db)

def _create_test_package(db, lot_id, seed_test_data):
    """Helper to create a test package using the service."""
    # Create test user (same as in conftest.py)
    from app.models.user import User
    test_user = User(
        id=1,
        email="user@example.com",
        first_name="Test",
        last_name="User",
        password_hash="not_used",
    )
    
    package_data = PackageCreate(
        barcode=f"{lot_id}-TEST-PKG",
        seq=1,
        units_remaining=10,
        lot_id=lot_id,
        storage_location_id=seed_test_data["location_id"],
        status=PackageStatus.stock
    )
    return create_package(data=package_data, user=test_user, db=db)

def test_create_package_success(client, db, seed_test_data):
    """Test successful package creation using service."""
    product = _create_test_product(db, seed_test_data)
    lot = _create_test_lot(db, product.id, seed_test_data)
    package = _create_test_package(db, lot.id, seed_test_data)
    
    assert package.barcode == f"{lot.id}-TEST-PKG"
    assert package.lot_id == lot.id
    assert package.storage_location_id == seed_test_data["location_id"]

def test_create_package_duplicate(client, db, seed_test_data):
    """Test duplicate package creation fails."""
    product = _create_test_product(db, seed_test_data)
    lot = _create_test_lot(db, product.id, seed_test_data)
    
    # Create first package
    _create_test_package(db, lot.id, seed_test_data)
    
    # Try to create duplicate
    try:
        _create_test_package(db, lot.id, seed_test_data)
        assert False, "Should have raised an error"
    except Exception as e:
        assert "already exists" in str(e)

def test_list_packages_filter_by_code(client, db, seed_test_data):
    """Test package list filtering."""
    product = _create_test_product(db, seed_test_data)
    lot = _create_test_lot(db, product.id, seed_test_data)
    package = _create_test_package(db, lot.id, seed_test_data)
    
    # Test filtering
    response = client.get("/packages", params={"barcode": "TEST-PKG"})
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["barcode"] == f"{lot.id}-TEST-PKG"

def test_get_package(client, db, seed_test_data):
    """Test package retrieval."""
    product = _create_test_product(db, seed_test_data)
    lot = _create_test_lot(db, product.id, seed_test_data)
    package = _create_test_package(db, lot.id, seed_test_data)
    
    # Test retrieval
    response = client.get(f"/packages/{package.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["barcode"] == f"{lot.id}-TEST-PKG"
    assert data["lot_id"] == lot.id
    assert data["storage_location_id"] == seed_test_data["location_id"]