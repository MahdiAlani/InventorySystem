"""Authentication routes"""
from fastapi import APIRouter, Depends, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from fastapi import Cookie

from app.db.sqlite import get_db
from app.schemas.user import UserCreate, UserRead, Token
from app.models.user import User
from app.core.security import (
    get_current_user,
    REFRESH_TOKEN_KEY,
)
from app.services.auth import login, signup, logout as logout_service, refresh_token

# Public routes (no auth required)
router_public = APIRouter(prefix="/auth", tags=["auth"])

# Protected routes (auth required)
router_auth = APIRouter(prefix="/auth", tags=["auth"])

@router_public.post("/signup", response_model=UserRead)
def signup(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register a new user."""
    return signup(user_data, db)

@router_public.post("/login", response_model=Token)
def login(response: Response, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Authenticate user and return access token."""
    return login(response, form_data, db)

@router_public.post("/logout")
def logout(response: Response):
    """Clear access and refresh tokens."""
    return logout_service(response)

# Protected routes below
@router_auth.get("/me", response_model=UserRead)
def get_me(current_user: User = Depends(get_current_user)):
    """Get current user information."""
    return current_user

@router_auth.post("/refresh", response_model=Token)
def refresh_token(response: Response, r_token: str = Cookie(None, alias=REFRESH_TOKEN_KEY), db: Session = Depends(get_db)):
    """Get a new access token using refresh token."""
    return refresh_token(response, r_token, db)