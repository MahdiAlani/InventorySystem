"""Shared utilities for web routes."""
from pathlib import Path
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.product import Product
from app.models.storage_location import StorageLocation


BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")


def get_base_template_context(user: User, **kwargs) -> dict:
    """Get base template context with common variables."""
    # Derive a friendly display name for the current user
    first = getattr(user, "first_name", "") or ""
    last = getattr(user, "last_name", "") or ""
    full_name = f"{first} {last}".strip()

    context = {
        "is_admin": user.role.value == "admin",
        "is_authenticated": True,
        "current_user": user,
        "user_display_name": full_name if full_name else getattr(user, "email", ""),
        **kwargs
    }
    return context


def get_products_for_form(db: Session) -> list:
    """Get products for form dropdowns (id + name only)."""
    return db.query(Product.id, Product.name).order_by(Product.name.asc()).all()


def get_locations_for_form(db: Session) -> list:
    """Get storage locations for form dropdowns (id + name only)."""
    return (
        db.query(StorageLocation.id, StorageLocation.name)
        .order_by(StorageLocation.name.asc())
        .all()
    )