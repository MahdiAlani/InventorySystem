from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, ConfigDict
"""
Base: Base model
Create: Client provides
Read: Client receives
"""

from enum import Enum

class Role(str, Enum):
    admin = "admin"
    staff = "staff"

class UserBase(BaseModel):
    email: EmailStr
    first_name: str
    last_name: str
    role: Role

class UserCreate(UserBase):
    password: str

class UserRead(UserBase):
    id: int
    created_at: datetime
    updated_at: datetime

class UserUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    password: Optional[str] = None
    role: Optional[Role] = None

    model_config = ConfigDict(from_attributes=True)
