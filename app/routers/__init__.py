"""Router initialization"""
from fastapi import APIRouter

from app.routers.auth import router_public as auth_public_router
from app.routers.auth import router_auth as auth_protected_router
from app.routers.category import router as category_router
from app.routers.uom import router as uom_router
from app.routers.storage_location import router as location_router
from app.routers.product import router as product_router
from app.routers.lot import router as lot_router
from app.routers.package import router as package_router
from app.routers.transaction import router as transaction_router
from app.routers.transaction_line import router as transaction_line_router

# Public routes (no auth required)
public_routers = [
    auth_public_router,
]

# Protected routes (require auth)
protected_routers = [
    auth_protected_router,
    category_router,
    uom_router,
    location_router,
    product_router,
    lot_router,
    package_router,
    transaction_router,
    transaction_line_router,
]

__all__ = ["public_routers", "protected_routers"]
