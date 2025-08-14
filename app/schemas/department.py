from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class DepartmentBase(BaseModel):
    """Base schema for Department with common attribute(s)."""
    name: str = Field(..., min_length=1, max_length=40)
    email_list: list[str] = Field(..., min_length=1)


class DepartmentCreate(DepartmentBase):
    """Schema for creating a Department."""
    pass


class DepartmentUpdate(BaseModel):
    """Schema for updating a Department."""
    name: Optional[str] = Field(None, min_length=1, max_length=40)
    email_list: Optional[list[str]] = Field(None, min_length=1)


class DepartmentRead(DepartmentBase):
    """Schema for reading Department data."""
    id: int
    model_config = ConfigDict(from_attributes=True)


