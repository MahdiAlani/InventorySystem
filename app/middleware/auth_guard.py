# app/middleware/auth_guard.py
from fastapi import Request
from fastapi.responses import RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.security import get_user_id_from_cookies, REFRESH_TOKEN_KEY
from app.db.sqlite import get_db
from app.models.user import User

EXEMPT = {"/auth/login", "/login", "/static", "/auth/signup", "/auth/logout", "/logout", "/docs", "/openapi.json"}

class AuthGuard(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        p = request.url.path
        # Skip protection for API endpoints and exempt paths
        if p.startswith("/auth") or p.startswith("/packages") or p.startswith("/products") or p.startswith("/lots") or p.startswith("/inventory") or p.startswith("/reference") or p.startswith("/transactions"):
            return await call_next(request)
        if any(p.startswith(exempt) for exempt in EXEMPT):
            return await call_next(request)

        # Resolve user ID from cookies, silently refreshing if needed
        user_id, new_access = get_user_id_from_cookies(request)

        if user_id is None:
            # No valid tokens – redirect to login
            return RedirectResponse("/login")

        # Additional check: verify user exists in database
        # This prevents the black screen issue when DB is reset but tokens remain
        db = next(get_db())
        try:
            user = db.get(User, user_id)
            if user is None:
                # User was deleted but tokens are still valid - clear them and redirect
                response = RedirectResponse("/login")
                response.delete_cookie(key="access_token", path="/")
                response.delete_cookie(key=REFRESH_TOKEN_KEY, path="/")
                return response
        finally:
            db.close()

        # Inject new token into request cookies (if created) *before* downstream handlers
        if new_access:
            if hasattr(request, "_cookies") and isinstance(request._cookies, dict):
                request._cookies["access_token"] = new_access

        # Proceed with the request
        response = await call_next(request)

        # Persist new token on response so browser saves it
        if new_access:
            response.set_cookie("access_token", new_access, httponly=True, path="/")

        # Prevent caching of authenticated pages
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response
