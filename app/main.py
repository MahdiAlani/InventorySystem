from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.db.sqlite import init_db
from app.routers import all_routers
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

# Add routers
for router in all_routers:
    app.include_router(router)