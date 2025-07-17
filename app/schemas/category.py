from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class CategoryBase(BaseModel):
    """Base schema for Category with common attribute(s)."""
    name: str = Field(..., min_length=1, max_length=40)
    email_list: list[str] = Field(..., min_length=1)


class CategoryCreate(CategoryBase):
    """Schema for creating a Category."""
    pass


class CategoryUpdate(BaseModel):
    """Schema for updating a Category."""
    name: Optional[str] = Field(None, min_length=1, max_length=40)
    email_list: Optional[list[str]] = Field(None, min_length=1)

class CategoryRead(CategoryBase):
    """Schema for reading Category data."""
    id: int
    model_config = ConfigDict(from_attributes=True) 