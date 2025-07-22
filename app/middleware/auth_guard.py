# app/middleware/auth_guard.py
from fastapi import Request
from fastapi.responses import RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.security import get_user_id_from_cookies

EXEMPT = {"/auth/login", "/login", "/static", "/api/auth/signup", "/auth/signup", "/auth/logout", "/logout", "/docs", "/openapi.json"}

class AuthGuard(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        print("AuthGuard")
        p = request.url.path
        # Check if path starts with any exempt path
        if any(p.startswith(exempt) for exempt in EXEMPT):
            return await call_next(request)

        # Resolve user ID from cookies, silently refreshing if needed
        user_id, new_access = get_user_id_from_cookies(request)
        print("--------------------------------")
        print(user_id)
        print("--------------------------------")
        print(new_access)
        print("--------------------------------")

        if user_id is None:
            # No valid tokens – redirect to login
            return RedirectResponse("/login")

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
