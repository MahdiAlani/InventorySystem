from .auth import router as users_router

all_routers = [
    users_router,
]

__all__ = ["all_routers"]
