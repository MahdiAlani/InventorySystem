from fastapi import FastAPI, Depends
from contextlib import asynccontextmanager
from app.db.sqlite import init_db
from app.routers import public_routers, protected_routers
from app.core.security import get_current_user
import app.models


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()  # sync
    yield


app = FastAPI(
    title="Lab Inventory System",
    description="API for managing laboratory inventory",
    lifespan=lifespan,
)

# Add public routes (no auth required)
for router in public_routers:
    app.include_router(router)

# Add protected routes (auth required)
for router in protected_routers:
    app.include_router(router, dependencies=[Depends(get_current_user)])