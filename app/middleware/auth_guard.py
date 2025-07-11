# app/middleware/auth_guard.py
from fastapi import Request, HTTPException
from fastapi.responses import RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.security import (
    verify_token, create_access_token, create_refresh_token,
)

EXEMPT = {"/auth/login", "/login", "/static", "/auth/signup", "/auth/logout", "/docs", "/openapi.json"}

class AuthGuard(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        p = request.url.path
        # Check if path starts with any exempt path
        if any(p.startswith(exempt) for exempt in EXEMPT):
            return await call_next(request)

        # Get access token
        access = request.cookies.get("access_token")
        if access:
            try:
                verify_token(access, "access")
                return await call_next(request) # Token is valid, continue
            except HTTPException:
                pass

        # There was no access token, or access token was invalid
        refresh = request.cookies.get("refresh_token")
        if refresh:
            try:
                user_id = verify_token(refresh, "refresh")
                # Get a new access token and continue
                new_access  = create_access_token(user_id)
                response    = await call_next(request)
                response.set_cookie("access_token", new_access,  httponly=True)
                return response
            except HTTPException:
                pass
        # No valid tokens, redirect to login
        return RedirectResponse("/login")
