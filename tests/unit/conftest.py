"""
Pytest configuration for unit tests

Provides isolated fixtures for unit testing service layer functions
without HTTP layer dependencies.
"""

import os
import pytest
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker
from datetime import datetime

# Set test environment
os.environ.setdefault("app_name", "Test App")
os.environ.setdefault("sqlite_path", "sqlite:///:memory:")
os.environ.setdefault("jwt_secret_key", "test_secret_key")

from app.models import Base
from app.models.storage_location import StorageLocation
from app.models.unit_of_measure import UnitOfMeasure
from app.models.category import Category
from app.models.user import User


# In-memory database for unit tests
TEST_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


@pytest.fixture(autouse=True)
def setup_database():
    """Create fresh database schema for each test"""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db():
    """Provide clean database session for each test"""
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def seed_test_data(db):
    """
    Create minimal reference data required for most tests.
    Returns dict with IDs of created entities.
    """
    # Unit of measure
    uom = UnitOfMeasure(label="TEST_UOM")
    db.add(uom)
    db.flush()
    
    # Category
    category = Category(name="TEST_CATEGORY")
    db.add(category)
    db.flush()
    
    # Storage location
    location = StorageLocation(name="TEST_LOCATION")
    db.add(location)
    db.flush()
    
    db.commit()
    
    return {
        "uom_id": uom.id,
        "category_id": category.id,
        "location_id": location.id,
    }


@pytest.fixture()
def test_user(db):
    """Create a test user"""
    user = User(
        email="testuser@example.com",
        first_name="Test",
        last_name="User",
        password_hash="dummy_hash",
    )
    db.add(user)
    db.commit()
    return user
