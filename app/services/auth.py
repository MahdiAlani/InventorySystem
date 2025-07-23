from fastapi import Depends, HTTPException, status, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from fastapi import Cookie

from app.db.sqlite import get_db
from app.schemas.user import UserCreate, Token
from app.models.user import User
from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    create_refresh_token,
    verify_token,
    REFRESH_TOKEN_KEY,
    COOKIE_MAX_AGE,
)

def signup(
    user_data: UserCreate,
    db: Session = Depends(get_db)
):
    """Register a new user."""

    # clean email
    user_data.email = user_data.email.lower()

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

def login(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    """Authenticate user and return access token."""
    user = db.query(User).filter(User.email == form_data.username.lower()).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=False,  # TODO: Change to True in production
        samesite="strict",
        max_age=30 * 60,
        path="/",
    )
    
    response.set_cookie(
        key=REFRESH_TOKEN_KEY,
        value=refresh_token,
        httponly=True,
        secure=False, # TODO: Change to True in production
        samesite="strict",
        max_age=COOKIE_MAX_AGE,
        path="/"
    )
    
    return Token(access_token=access_token, token_type="bearer")

def refresh_token(
    response: Response,
    r_token: str = Cookie(None, alias=REFRESH_TOKEN_KEY),
    db: Session = Depends(get_db)
):
    """Get a new access token using refresh token."""
    if not r_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing",
        )

    try:
        user_id = verify_token(r_token, "refresh")
    except HTTPException:
        response.delete_cookie(REFRESH_TOKEN_KEY, path="/auth")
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
        path="/auth"
    )
    
    return Token(access_token=access_token, token_type="bearer")

def logout(response: Response):
    """Clear access and refresh tokens."""
    response.delete_cookie(
        key=REFRESH_TOKEN_KEY,
        path="/"
    )
    response.delete_cookie(
        key="access_token",
        path="/"
    )
    return {"message": "Successfully logged out"}