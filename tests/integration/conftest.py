"""
Pytest configuration for integration tests

Provides fixtures that include HTTP client and full application context.
"""

import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker

# Set test environment
os.environ.setdefault("app_name", "Test App Integration")
os.environ.setdefault("sqlite_path", "sqlite:///:memory:")
os.environ.setdefault("jwt_secret_key", "test_secret_key_integration")

from app.main import app
from app.db.sqlite import get_db
from app.core.security import get_current_user
from app.models import Base, User
from app.models.storage_location import StorageLocation
from app.models.unit_of_measure import UnitOfMeasure
from app.models.category import Category


# In-memory database for integration tests
TEST_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _override_get_db():
    """Override database dependency"""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def _override_get_current_user():
    """Override auth dependency with test user"""
    return User(
        id=1,
        email="testuser@example.com",
        first_name="Test",
        last_name="User",
        password_hash="not_used",
    )


# Apply overrides
app.dependency_overrides[get_db] = _override_get_db
app.dependency_overrides[get_current_user] = _override_get_current_user


@pytest.fixture(autouse=True)
def setup_database():
    """Create fresh database for each test"""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db():
    """Provide database session"""
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client():
    """Provide test client for API requests"""
    return TestClient(app)


@pytest.fixture()
def seed_test_data(db):
    """Create reference data"""
    uom = UnitOfMeasure(label="TEST_UOM")
    db.add(uom)
    db.flush()
    
    category = Category(name="TEST_CATEGORY")
    db.add(category)
    db.flush()
    
    location = StorageLocation(name="TEST_LOCATION")
    db.add(location)
    db.flush()
    
    db.commit()
    
    return {
        "uom_id": uom.id,
        "category_id": category.id,
        "location_id": location.id,
    }
