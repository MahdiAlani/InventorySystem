from datetime import date
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict

from app.models.enums import LotStatus


class LotBase(BaseModel):
    """Base schema for Lot with common attributes"""
    serial:            str = Field(..., min_length=1)
    product_id:        int
    location_id:       int
    date_received:     date
    expiration_date:   date
    status:            LotStatus        = LotStatus.stock
    invoice_file:      Optional[str]    = None


class LotCreate(LotBase):
    """Schema for creating a new lot"""
    package_received:  int = Field(..., ge=1)


class LotUpdate(BaseModel):
    """Schema for updating an existing lot"""
    serial:            Optional[str] = Field(None, min_length=1)
    product_id:        Optional[int] = None
    location_id:       Optional[int] = None
    package_received:  Optional[int] = Field(None, ge=1)
    package_remaining: Optional[int] = None
    date_received:     Optional[date] = None
    expiration_date:   Optional[date] = None
    status:            Optional[LotStatus] = None
    invoice_file:      Optional[str] = None


class LotRead(LotBase):
    """Schema for reading lot data"""
    id:                int
    package_remaining: int
    model_config     = ConfigDict(from_attributes=True)
