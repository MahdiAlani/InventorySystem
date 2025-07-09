import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timezone
from app.models.storage_location import StorageLocation
from app.models.unit_of_measure import UnitOfMeasure
from app.models.category import Category

# ---------------------------------------------------------------------------
# Environment & settings
# ---------------------------------------------------------------------------
# Use in-memory SQLite for speed and full isolation
os.environ.setdefault("app_name", "Test App")
os.environ.setdefault("sqlite_path", "sqlite:///:memory:")
os.environ.setdefault("jwt_secret_key", "test_secret_key")

# Import after env vars so settings pick them up
from app.main import app
from app.db.sqlite import get_db
from app.core.security import get_current_user
from app.models import *

# ---------------------------------------------------------------------------
# Database setup
# ---------------------------------------------------------------------------
TEST_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

# ---------------------------------------------------------------------------
# Dependency overrides
# ---------------------------------------------------------------------------

def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

def _override_get_current_user():
    """Return a dummy user so protected routes are accessible without auth."""
    return User(
        id=1,
        email="user@example.com",
        first_name="Test",
        last_name="User",
        password_hash="not_used",
    )

app.dependency_overrides[get_db] = _override_get_db
app.dependency_overrides[get_current_user] = _override_get_current_user

# ---------------------------------------------------------------------------
# Pytest fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def setup_database():
    """Create tables before each test and drop them after."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture()
def db():
    """Get a fresh database session."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

@pytest.fixture()
def seed_test_data(db):
    """Create minimal reference data needed for tests."""
    # Create test UOM
    uom = UnitOfMeasure(label="TEST_UOM")
    db.add(uom)
    db.flush()
    
    # Create test category
    category = Category(name="TEST_CAT")
    db.add(category)
    db.flush()
    
    # Create test storage location
    location = StorageLocation(
        name="TEST_LOC",
        temperature=20.0  # Room temperature in Celsius
    )
    db.add(location)
    db.flush()
    
    db.commit()
    return {
        "uom_id": uom.id,
        "category_id": category.id,
        "location_id": location.id
    }

@pytest.fixture()
def client(seed_test_data):
    """A TestClient that uses the overridden dependencies."""
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def test_user2():
    """A second test user for multi-user scenarios."""
    return User(
        id=2,
        email="user2@example.com",
        first_name="Test",
        last_name="User2",
        password_hash="not_used",
        token="test_token_2",  # Simulated token
    ) 