import os
import pytest

# Set environment variables before importing application modules
os.environ.setdefault("app_name", "Test App")
os.environ.setdefault("sqlite_path", "sqlite:///:memory:")
os.environ.setdefault("jwt_secret_key", "test_secret_key")
os.environ.setdefault("access_token_expire_minutes", "30")
os.environ.setdefault("refresh_token_expire_days", "7")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.sqlite import get_db
from app.models.base import Base
from app.core.security import get_current_user
from app.models.user import User

# ---------------------------------------------------------------------------
# Test database setup
# ---------------------------------------------------------------------------
TEST_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create all tables in the test database
Base.metadata.create_all(bind=engine)

# ---------------------------------------------------------------------------
# Dependency overrides
# ---------------------------------------------------------------------------

def override_get_db():
    """Yield a database session bound to the test engine."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def override_get_current_user():
    """Return a dummy user object to bypass authentication in tests."""
    return User(
        id=1,
        email="test@example.com",
        hashed_password="not_used",
        first_name="Test",
        last_name="User",
    )

# Apply overrides
app.dependency_overrides[get_db] = override_get_db
app.dependency_overrides[get_current_user] = override_get_current_user

# ---------------------------------------------------------------------------
# Pytest fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def db_engine():
    """Provide the test database engine."""
    return engine


@pytest.fixture(scope="function")
def db_session(db_engine):
    """Provide a new database session for a test function and rollback afterwards."""
    connection = db_engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture(scope="function")
def client(db_session):
    """Provide a TestClient that uses the overridden dependencies."""
    # Ensure overrides use the current session in this transaction
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="function")
def seed_basic_entities(db_session):
    """Insert minimal related entities required for CRUD operations."""
    from app.models.category import Category
    from app.models.unit_of_measure import UnitOfMeasure
    from app.models.storage_location import StorageLocation

    category = Category(name="Chemicals")
    uom = UnitOfMeasure(code="pkg", label="Package")
    location = StorageLocation(code="LOC1", description="Main Storage")

    db_session.add_all([category, uom, location])
    db_session.commit()

    return {
        "category": category,
        "uom": uom,
        "location": location,
    } 