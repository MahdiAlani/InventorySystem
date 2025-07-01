"""Router initialization"""
from fastapi import APIRouter

from app.routers.auth import router_public as auth_public_router
from app.routers.auth import router_auth as auth_protected_router
from app.routers.product import router as product_router
from app.routers.lot import router as lot_router

# Public routes (no auth required)
public_routers = [
    auth_public_router,
]

# Protected routes (require auth)
protected_routers = [
    auth_protected_router,
    product_router,
    lot_router,
]

__all__ = ["public_routers", "protected_routers"]
