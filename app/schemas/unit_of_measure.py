from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class UnitOfMeasureBase(BaseModel):
    """Base schema for UnitOfMeasure with common attribute(s)."""
    label: str = Field(..., min_length=1, max_length=40)


class UnitOfMeasureCreate(UnitOfMeasureBase):
    """Schema for creating a UnitOfMeasure."""
    pass


class UnitOfMeasureUpdate(BaseModel):
    """Schema for updating a UnitOfMeasure."""
    label: Optional[str] = Field(None, min_length=1, max_length=40)


class UnitOfMeasureRead(UnitOfMeasureBase):
    """Schema for reading UnitOfMeasure data."""
    id: int
    model_config = ConfigDict(from_attributes=True) 