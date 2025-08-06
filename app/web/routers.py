"""Main web router combining all web route modules."""
from fastapi import APIRouter

from app.web.main_routes import router as main_router
from app.web.auth_routes import router as auth_router
from app.web.product_routes import router as product_router
from app.web.inventory_routes import router as inventory_router
from app.web.admin_routes import router as admin_router

router = APIRouter()

# Include all sub-routers
router.include_router(main_router)
router.include_router(auth_router)
router.include_router(product_router)
router.include_router(inventory_router)
router.include_router(admin_router) 