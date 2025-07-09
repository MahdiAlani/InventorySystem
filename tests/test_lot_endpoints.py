from datetime import date
from app.services.product import create_product
from app.services.lots import create_lot
from app.schemas.product import ProductCreate
from app.schemas.lot import LotCreate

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

def test_create_lot_success(client, db, seed_test_data):
    """Test successful lot creation using service."""
    product = _create_test_product(db, seed_test_data)
    lot = _create_test_lot(db, product.id, seed_test_data)
    
    assert lot.serial == "TEST-LOT"
    assert lot.product_id == product.id

def test_create_lot_duplicate(client, db, seed_test_data):
    """Test duplicate lot creation fails."""
    product = _create_test_product(db, seed_test_data)
    
    # Create first lot
    _create_test_lot(db, product.id, seed_test_data)
    
    # Try to create duplicate
    try:
        _create_test_lot(db, product.id, seed_test_data)
        assert False, "Should have raised an error"
    except Exception as e:
        assert "already exists" in str(e)

def test_list_lots_filter_by_serial(client, db, seed_test_data):
    """Test lot list filtering."""
    product = _create_test_product(db, seed_test_data)
    lot = _create_test_lot(db, product.id, seed_test_data)
    
    # Test filtering
    response = client.get("/lots", params={"serial": "TEST-LOT"})
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["serial"] == "TEST-LOT"

def test_get_lot(client, db, seed_test_data):
    """Test lot retrieval."""
    product = _create_test_product(db, seed_test_data)
    lot = _create_test_lot(db, product.id, seed_test_data)
    
    # Test retrieval
    response = client.get(f"/lots/{lot.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["serial"] == "TEST-LOT"
    assert data["product_id"] == product.id