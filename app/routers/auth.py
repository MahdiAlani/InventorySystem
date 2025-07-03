"""Authentication routes"""
from fastapi import APIRouter, Depends, HTTPException, status, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from fastapi.responses import JSONResponse
from fastapi import Cookie

from app.db.sqlite import get_db
from app.schemas.user import UserCreate, UserRead, Token
from app.models.user import User
from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    create_refresh_token,
    verify_token,
    get_current_user,
    REFRESH_TOKEN_KEY,
    COOKIE_MAX_AGE,
)

# Public routes (no auth required)
router_public = APIRouter(prefix="/auth", tags=["auth"])

# Protected routes (auth required)
router_auth = APIRouter(prefix="/auth", tags=["auth"])

@router_public.post("/signup", response_model=UserRead)
def signup(
    user_data: UserCreate,
    db: Session = Depends(get_db)
):
    """Register a new user."""

    # Check if the user already exists
    if db.query(User).filter(User.email == user_data.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Store hashed password and map fields correctly
    user_dict = user_data.model_dump()
    password_plain = user_dict.pop("password")  # Remove plain password

    user = User(
        email=user_dict["email"],
        first_name=user_dict["first_name"],
        last_name=user_dict["last_name"],
        role=user_dict.get("role"),
        password_hash=get_password_hash(password_plain),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return user

@router_public.post("/login", response_model=Token)
def login(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    """Authenticate user and return access token."""
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)
    
    response.set_cookie(
        key=REFRESH_TOKEN_KEY,
        value=refresh_token,
        httponly=True,
        secure=False, # TODO: Change to True in production
        samesite="strict",
        max_age=COOKIE_MAX_AGE,
        path="/auth/refresh"
    )
    
    return Token(access_token=access_token, token_type="bearer")

# Protected routes below
@router_auth.get("/me", response_model=UserRead)
def get_me(current_user: User = Depends(get_current_user)):
    """Get current user information."""
    return current_user

@router_auth.post("/refresh", response_model=Token)
def refresh_token(
    response: Response,
    refresh_token: str = Cookie(None, alias=REFRESH_TOKEN_KEY),
    db: Session = Depends(get_db)
):
    """Get a new access token using refresh token."""
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing",
        )

    try:
        user_id = verify_token(refresh_token, "refresh")
    except HTTPException:
        response.delete_cookie(REFRESH_TOKEN_KEY, path="/auth/refresh")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )
    
    access_token = create_access_token(user_id)
    new_refresh_token = create_refresh_token(user_id)
    
    response.set_cookie(
        key=REFRESH_TOKEN_KEY,
        value=new_refresh_token,
        httponly=True,
        secure=False, # TODO: Change to True in production
        samesite="strict",
        max_age=COOKIE_MAX_AGE,
        path="/auth/refresh"
    )
    
    return Token(access_token=access_token, token_type="bearer")

@router_auth.post("/logout")
def logout(response: Response):
    """Clear the refresh token cookie."""
    response.delete_cookie(
        key=REFRESH_TOKEN_KEY,
        path="/auth/refresh"
    )
    return {"message": "Successfully logged out"}
