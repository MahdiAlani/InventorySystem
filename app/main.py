from fastapi import FastAPI, Depends, Request
from fastapi.responses import RedirectResponse, JSONResponse
from contextlib import asynccontextmanager
from app.db.sqlite import init_db
from app.routers import public_routers, protected_routers, web_router
from app.core.security import get_current_user
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from app.middleware.auth_guard import AuthGuard

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()  # sync
    yield


app = FastAPI(
    title="Lab Inventory System",
    description="API for managing laboratory inventory",
    lifespan=lifespan,
)

BASE_DIR = Path(__file__).resolve().parent
app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "web/static"),
    name="static",
)

app.add_middleware(AuthGuard)

# Add public routes (no auth required)
for router in public_routers:
    app.include_router(router, prefix="/api")


# Add protected routes (auth required)
for router in protected_routers:
    app.include_router(router, dependencies=[Depends(get_current_user)], prefix="/api")

@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    if "text/html" in request.headers.get("accept", ""):
        return RedirectResponse(url="/login", status_code=303)
    else:
        return JSONResponse({"detail": "Not Found"}, status_code=404)

# web router
app.include_router(web_router)