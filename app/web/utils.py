"""Shared utilities for web routes."""
from pathlib import Path
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from datetime import date, datetime

from app.models.user import User
from app.models.product import Product
from app.models.storage_location import StorageLocation


BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")
# Provide convenient globals for templates that may reference 'today' or 'now'
# 'today' is a date (evaluated at render time per request via a callable wrapper),
# and 'now' is a callable returning current UTC datetime for flexibility if used.
try:
    # If a template expects a plain value, expose today's date directly
    templates.env.globals.setdefault("today", date.today())
    # Also expose a callable for current utc time if any template uses it
    templates.env.globals.setdefault("now", datetime.utcnow)
except Exception:
    # Fail-safe: don't let template env setup break app import
    pass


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


def get_product_expiry_flags(db: Session) -> dict[int, bool]:
    """Return a mapping of product_id -> allow_expiration for quick lookups in templates/JS."""
    rows = db.query(Product.id, Product.allow_expiration).all()
    return {pid: bool(allow) for (pid, allow) in rows}