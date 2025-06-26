from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.db.sqlite import init_db as sqlite_init
from app.routers import all_routers
import app.models  

@asynccontextmanager
async def lifespan(app: FastAPI):
    await sqlite_init()
    yield

def create_app() -> FastAPI:
    app = FastAPI(title="Lab Inventory API", lifespan=lifespan)

    # plug in every router
    for router in all_routers:
        app.include_router(router)

    return app


app = create_app()