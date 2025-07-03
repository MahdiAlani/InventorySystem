from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, ConfigDict, Field
"""
Base: Base model
Create: Client provides
Read: Client receives
"""

from app.models.enums import UserRole

class UserBase(BaseModel):
    """Base user schema with common attributes"""
    email: EmailStr
    first_name: str = Field(..., min_length=1, max_length=64)
    last_name: str = Field(..., min_length=1, max_length=64)

class UserCreate(UserBase):
    """Schema for creating a new user"""
    password: str = Field(..., min_length=8)
    role: UserRole = Field(default=UserRole.user)

class UserRead(UserBase):
    """Schema for reading user data"""
    id: int
    role: UserRole
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

class UserUpdate(BaseModel):
    """Schema for updating user data"""
    email: Optional[EmailStr] = None
    first_name: Optional[str] = Field(None, min_length=1, max_length=64)
    last_name: Optional[str] = Field(None, min_length=1, max_length=64)
    model_config = ConfigDict(from_attributes=True)

class UserRoleUpdate(BaseModel):
    """Schema for updating user role"""
    role: UserRole
    model_config = ConfigDict(from_attributes=True)

class UserPasswordUpdate(BaseModel):
    """Schema for updating user password"""
    password: str = Field(..., min_length=8)
    model_config = ConfigDict(from_attributes=True)

class Token(BaseModel):
    """Schema for token response"""
    access_token: str
    token_type: str

class TokenData(BaseModel):
    """Schema for token payload"""
    user_id: int