import pytest
from datetime import date

# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

def test_create_product_success(client, seed_test_data):
    """Test successful product creation."""
    response = client.post(
        "/products",
        json={
            "name": "Test Product",
            "ref": "TEST-001",
            "category_id": seed_test_data["category_id"],
            "supplier": "Test Supplier",
            "reorder_threshold": 10,
            "units_per_package": 1,
            "uom_id": seed_test_data["uom_id"],
            "storage_temp": "Room Temperature",
            "description": "Test Description"
        }
    )
    assert response.status_code == 201  # Changed from 200 to 201 for resource creation
    data = response.json()
    assert data["name"] == "Test Product"
    assert data["ref"] == "TEST-001"
    assert data["category_id"] == seed_test_data["category_id"]

# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

def test_get_products_list_filter(client, seed_test_data):
    """Test product list filtering."""
    # Create a test product first
    client.post(
        "/products",
        json={
            "name": "Test Product Filter",
            "ref": "TEST-002",
            "category_id": seed_test_data["category_id"],
            "supplier": "Test Supplier",
            "reorder_threshold": 10,
            "units_per_package": 1,
            "uom_id": seed_test_data["uom_id"],
            "storage_temp": "Room Temperature",
            "description": "Test Description"
        }
    )
    
    # Test filtering
    response = client.get("/products", params={"ref": "TEST-002"})
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["ref"] == "TEST-002"

# ---------------------------------------------------------------------------
# Retrieve / Update / Delete
# ---------------------------------------------------------------------------

def test_product_retrieve_update_delete_flow(client, seed_test_data):
    """Test the full CRUD flow for a product."""
    # Create
    create_response = client.post(
        "/products",
        json={
            "name": "Test Product Flow",
            "ref": "TEST-003",
            "category_id": seed_test_data["category_id"],
            "supplier": "Test Supplier",
            "reorder_threshold": 10,
            "units_per_package": 1,
            "uom_id": seed_test_data["uom_id"],
            "storage_temp": "Room Temperature",
            "description": "Test Description"
        }
    )
    assert create_response.status_code == 201  # Changed from 200 to 201 for resource creation
    product_id = create_response.json()["id"]
    
    # Retrieve
    get_response = client.get(f"/products/{product_id}")
    assert get_response.status_code == 200
    assert get_response.json()["name"] == "Test Product Flow"
    
    # Update
    update_response = client.put(
        f"/products/{product_id}",
        json={
            "name": "Updated Product",
            "ref": "TEST-003",
            "category_id": seed_test_data["category_id"],
            "supplier": "Updated Supplier",
            "reorder_threshold": 20,
            "units_per_package": 1,
            "uom_id": seed_test_data["uom_id"],
            "storage_temp": "Room Temperature",
            "description": "Updated Description"
        }
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Updated Product"
    
    # Delete
    delete_response = client.delete(f"/products/{product_id}")
    assert delete_response.status_code == 200 