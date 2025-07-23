"""Router initialization"""
from app.routers.auth import router_public as auth_public_router
from app.routers.auth import router_auth as auth_protected_router
from app.routers.inventory import router as inventory_router
from app.routers.reference import router as reference_router
from app.routers.product import router as product_router
from app.routers.lot import router as lot_router
from app.routers.package import router as package_router
from app.routers.transactions import router as transactions_router
from app.routers.admin import router as admin_router
from app.web.routers import router as web_router

# Public routes (no auth required)
public_routers = [
    auth_public_router,
]

# Protected routes (require auth)
protected_routers = [
    auth_protected_router,
    inventory_router,
    reference_router,
    product_router,
    lot_router,
    package_router,
    transactions_router,
    admin_router,
]

__all__ = ["public_routers", "protected_routers", "web_router"]
