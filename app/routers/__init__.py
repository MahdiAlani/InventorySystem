from .auth import router as auth_router
from .lot import router as lot_router
from .product import router as product_router

all_routers = [
    auth_router,
    lot_router,
    product_router,
]

__all__ = ["all_routers"]
