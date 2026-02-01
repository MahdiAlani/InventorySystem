from fastapi import FastAPI, Depends, Request
from fastapi.responses import RedirectResponse, JSONResponse
from contextlib import asynccontextmanager
from app.db.sqlite import init_db
from app.core.scheduler import start_scheduler, shutdown_scheduler, run_initial_checks
from app.routers import public_routers, protected_routers, web_router
from app.core.security import get_current_user
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from app.middleware.auth_guard import AuthGuard
from app.middleware.logging import RequestLoggingMiddleware
from app.core.toast import toast_response
from fastapi import HTTPException
import logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Configure API logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('api.log'),
            logging.StreamHandler()
        ]
    )
    
    init_db()  # sync

    # Run one-off checks then start background scheduler
    run_initial_checks()
    start_scheduler()

    yield

    shutdown_scheduler()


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
app.add_middleware(RequestLoggingMiddleware)

# Add public routes (no auth required) – mounted at root to match API tests
for router in public_routers:
    app.include_router(router)


# Add protected routes (auth required) – tests override get_current_user
for router in protected_routers:
    app.include_router(router, dependencies=[Depends(get_current_user)])

@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    if "text/html" in request.headers.get("accept", ""):
        return RedirectResponse(url="/login", status_code=303)
    else:
        return JSONResponse({"detail": "Not Found"}, status_code=404)

# web router
app.include_router(web_router)

# ---------------------------------------------------------------------------
# Global error → toast handling for HTMX requests
# ---------------------------------------------------------------------------


def _is_hx(request: Request) -> bool:
    """Return True if the request originated from HTMX."""
    return request.headers.get("hx-request") == "true"


@app.exception_handler(HTTPException)
async def http_exc_to_toast(request: Request, exc: HTTPException):
    # Redirect non-admins attempting admin-only actions to home
    if exc.status_code == 403:
        # For HTMX partials, we still want to bounce the browser
        return RedirectResponse(url="/", status_code=303)
    if _is_hx(request):
        # Convert to toast for partial requests
        return toast_response(exc.detail or "Error", success=False, status_code=exc.status_code)
    # Fallback to default JSON for non-HTMX callers
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


@app.exception_handler(Exception)
async def unhandled_exc_to_toast(request: Request, exc: Exception):
    # Let FastAPI handle validation errors etc.
    from fastapi.exceptions import RequestValidationError
    if isinstance(exc, RequestValidationError):
        raise exc  # keep default behaviour

    if _is_hx(request):
        return toast_response(str(exc), success=False, status_code=500)

    # Non-HTMX fall-back
    return JSONResponse({"detail": str(exc)}, status_code=500)