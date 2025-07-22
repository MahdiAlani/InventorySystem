"""Security and authentication utilities"""
from typing import Annotated, Optional, Dict, Any
from datetime import datetime, timedelta
from jose import jwt, JWTError
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status, Request, Response
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.db.sqlite import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.core.config import settings

# Configure password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Configure JWT
SECRET_KEY = settings.jwt_secret_key
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 1

# Cookie settings
REFRESH_TOKEN_KEY = "refresh_token"
COOKIE_MAX_AGE = 60 * 60 * 24 * 1  # 7 days

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login",
    auto_error=False,
)

class NotFoundError(Exception):
    """Raise a not found error"""
    pass

# Password utilities
def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against a hash"""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """Hash a password"""
    return pwd_context.hash(password)

# Token utilities
def create_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def create_access_token(user_id: int) -> str:
    """Create an access token for a user"""
    return create_token(
        {"sub": str(user_id), "type": "access"},
        timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )

def create_refresh_token(user_id: int) -> str:
    """Create a refresh token for a user"""
    return create_token(
        {"sub": str(user_id), "type": "refresh"},
        timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    )

def verify_token(token: str, token_type: str) -> int:
    """Verify a token and return the user ID"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") != token_type:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type",
                headers={"WWW-Authenticate": "Bearer"},
            )
        sub = payload.get("sub")
        if sub is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing user ID",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return int(sub)
    except (JWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )

# ---------------------------------------------------------------------------
# Helper – resolve user ID from cookies, silently refresh if needed
# ---------------------------------------------------------------------------

def get_user_id_from_cookies(request: Request) -> tuple[Optional[int], Optional[str]]:
    """Validate the *access_token* cookie, falling back to the *refresh_token*
    if necessary. Returns a tuple ``(user_id, new_access_token)`` where

    • *user_id* is ``None`` when authentication failed.
    • *new_access_token* is a freshly-minted token if the refresh flow was
      triggered, otherwise ``None``.
    """

    # First try the access token
    access_token = request.cookies.get("access_token")
    print("access_token")
    print(access_token)
    print("--------------------------------")
    if access_token:
        try:
            print("verify_token")
            user_id = verify_token(access_token, "access")
            print("user_id")
            print(user_id)
            print("--------------------------------")
            return user_id, None  # already valid
        except HTTPException:
            pass  # expired/invalid – attempt refresh below

    # Next attempt using refresh token
    refresh_token = request.cookies.get(REFRESH_TOKEN_KEY)
    print("refresh_token")
    print(refresh_token)
    print("--------------------------------")
    if refresh_token:
        try:
            print("verify_token")
            user_id = verify_token(refresh_token, "refresh")
            new_access_token = create_access_token(user_id)
            print("user_id")
            print(user_id)
            print("--------------------------------")
            print("new_access_token")
            print(new_access_token)
            print("--------------------------------")
            return user_id, new_access_token
        except HTTPException:
            pass  # refresh token also invalid

    # Authentication failed
    return None, None

# Authentication dependencies
def get_current_user(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """FastAPI dependency that returns the authenticated ``User`` instance.

    It relies on :pyfunc:`get_user_id_from_cookies` to validate and silently
    refresh tokens, guaranteeing a seamless experience for the user.
    """
    user_id, new_token = get_user_id_from_cookies(request)
    print(user_id)

    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # If a new access-token was issued, persist it on the response so the
    # client stores it for subsequent requests.
    if new_token:
        response.set_cookie(
            key="access_token",
            value=new_token,
            httponly=True,
            secure=False,  # TODO: True in production
            samesite="strict",
            max_age=30 * 60,
            path="/",
        )

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")

    return user

def require_admin(
    current_user: Annotated[User, Depends(get_current_user)]
) -> None:
    """Dependency to require admin privileges"""
    if current_user.role != UserRole.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )