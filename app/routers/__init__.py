from .auth import router as auth_router
from .lots import router as lots_router

all_routers = [
    auth_router,
    lots_router,
]

__all__ = ["all_routers"]
