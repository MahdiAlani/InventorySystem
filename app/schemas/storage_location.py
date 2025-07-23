from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class StorageLocationBase(BaseModel):
    """Base schema for StorageLocation with common attributes."""
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, min_length=1, max_length=255)

class StorageLocationCreate(StorageLocationBase):
    """Schema for creating a StorageLocation."""
    pass


class StorageLocationUpdate(BaseModel):
    """Schema for updating a StorageLocation."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, min_length=1, max_length=255)

class StorageLocationRead(StorageLocationBase):
    """Schema for reading StorageLocation data."""
    id: int
    model_config = ConfigDict(from_attributes=True) 