"""Authentication routes"""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from fastapi import Cookie
from fastapi.security import OAuth2PasswordRequestForm
from app.db.sqlite import get_db
from app.schemas.user import UserCreate, UserRead, Token
from app.models.user import User
from app.core.security import (
    get_current_user,
    REFRESH_TOKEN_KEY,
)
from app.services.auth import login as login_service, signup as signup_service, logout as logout_service, refresh_token as refresh_token_service
from fastapi.responses import RedirectResponse

# Public routes (no auth required)
router_public = APIRouter(prefix="/auth", tags=["auth"])

# Protected routes (auth required)
router_auth = APIRouter(prefix="/auth", tags=["auth"])

@router_public.post("/signup", response_model=UserRead)
def signup(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register a new user."""
    return signup_service(user_data, db)

@router_public.post("/login", response_model=Token)
def login(response: Response, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Authenticate user and return access token."""
    return login_service(response, form_data, db)

@router_public.post("/logout")
def logout(response: Response):
    """Clear access and refresh tokens."""
    return logout_service(response)

# HTMX-safe / browser GET logout that redirects to login page
@router_public.get("/logout", include_in_schema=False)
def logout_get():
    """Clear cookies and redirect to login via standard GET for full page reload."""
    response = RedirectResponse("/login", status_code=302)
    logout_service(response)
    return response

# Protected routes below
@router_auth.get("/me", response_model=UserRead)
def get_me(current_user: User = Depends(get_current_user)):
    """Get current user information."""
    return current_user

@router_auth.post("/refresh", response_model=Token)
def refresh_token(response: Response, r_token: str = Cookie(None, alias=REFRESH_TOKEN_KEY), db: Session = Depends(get_db)):
    """Get a new access token using refresh token."""
    return refresh_token_service(response, r_token, db)