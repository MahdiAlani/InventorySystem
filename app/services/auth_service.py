from datetime import datetime, timedelta
from typing import Optional
from passlib.context import CryptContext
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status

from app.models.user import User
from app.schemas.user import UserCreate
from app.core.config import settings

# Configure password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Configure JWT
SECRET_KEY = settings.jwt_secret_key
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7


# Custom exceptions
class AuthError(Exception):
    """Base exception for authentication errors"""
    pass

class InvalidCredentials(AuthError):
    """Raised when login credentials are invalid"""
    pass

class EmailAlreadyRegistered(AuthError):
    """Raised when trying to register with an existing email"""
    pass

class InvalidToken(AuthError):
    """Raised when token is invalid or expired"""
    pass


class AuthService:
    def __init__(self, db_session: AsyncSession):
        self.db = db_session

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        return pwd_context.verify(plain_password, hashed_password)

    def get_password_hash(self, password: str) -> str:
        return pwd_context.hash(password)

    async def authenticate_user(self, email: str, password: str) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        
        # User doesn't exist or incorrect password
        if not user or not self.verify_password(password, user.password_hash):
            raise InvalidCredentials("Incorrect email or password")
        return user

    def create_token(self, data: dict, expires_delta: Optional[timedelta] = None) -> str:
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=15)
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt

    def create_access_token(self, user_id: int) -> str:
        return self.create_token(
            {"sub": str(user_id), "type": "access"},
            timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        )

    def create_refresh_token(self, user_id: int) -> str:
        return self.create_token(
            {"sub": str(user_id), "type": "refresh"},
            timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
        )

    async def create_user(self, user_data: UserCreate) -> User:
        # Check if user already exists
        result = await self.db.execute(select(User).where(User.email == user_data.email))
        if result.scalar_one_or_none():
            raise EmailAlreadyRegistered("Email already registered")

        # Create user
        hashed_password = self.get_password_hash(user_data.password)
        db_user = User(
            email=user_data.email,
            first_name=user_data.first_name,
            last_name=user_data.last_name,
            password_hash=hashed_password,
        )
        
        self.db.add(db_user)
        await self.db.commit()
        await self.db.refresh(db_user)
        
        return db_user

    def verify_token(self, token: str, token_type: str) -> int:
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            if payload.get("type") != token_type:
                raise InvalidToken("Invalid token type")
            return int(payload.get("sub"))
        except (JWTError, ValueError):
            raise InvalidToken("Invalid token")
