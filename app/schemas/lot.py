from typing import Optional

from pydantic import BaseModel, Field, ConfigDict

class LotBase(BaseModel):
    """Base schema for Lot with common attributes"""
    serial:            str = Field(..., min_length=1)
    product_id:        int
    # Expiry now tracked per-package
    storage_location_id: int


class LotCreate(LotBase):
    """Schema for creating a new lot"""
    pass

class LotUpdate(BaseModel):
    """Schema for updating an existing lot"""
    serial:             Optional[str] = Field(None, min_length=1)
    product_id:         Optional[int] = None
    storage_location_id: Optional[int] = None


class LotRead(LotBase):
    """Schema for reading lot data"""
    id:                int
    storage_location_id: int
    model_config     = ConfigDict(from_attributes=True)
