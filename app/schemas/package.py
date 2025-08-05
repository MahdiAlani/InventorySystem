from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
from app.models.enums import PackageStatus
from datetime import datetime, date


class PackageBase(BaseModel):
    """Base schema for Package with common attributes"""
    barcode:           str = Field(..., min_length=1)
    seq:               int
    units_remaining:   int
    lot_id:            int
    storage_location_id: int
    temp_on_arrival:   Optional[str] = None
    status:            PackageStatus
    expiration_date:   Optional[date] = None
    reserved_by_id:    Optional[int] = None
    reserved_at:       Optional[datetime] = None
    received_by_id:    Optional[int] = None


class PackageCreate(BaseModel):
    """Schema for creating a new package - more flexible for check-in process"""
    barcode:             str = Field(..., min_length=1)
    seq:                 int
    units_remaining:     int = Field(..., gt=0)
    lot_id:              int
    storage_location_id: int = Field(..., gt=0)
    temp_on_arrival:     Optional[str] = None
    status:              Optional[PackageStatus] = PackageStatus.stock
    expiration_date:     Optional[date] = None
    reserved_by_id:      Optional[int] = None
    reserved_at:         Optional[datetime] = None


class PackageUpdate(BaseModel):
    """Schema for updating an existing package"""
    barcode:           Optional[str] = Field(None, min_length=1)
    seq:               Optional[int] = None
    units_remaining:   Optional[int] = None
    lot_id:            Optional[int] = None
    storage_location_id: Optional[int] = None
    temp_on_arrival:   Optional[str] = None
    status:            Optional[PackageStatus] = None
    reserved_by_id:    Optional[int] = None
    reserved_at:       Optional[datetime] = None
    expiration_date:   Optional[date] = None
    received_by_id:    Optional[int] = None


class PackageRead(PackageBase):
    """Schema for reading package data"""
    id: int
    model_config = ConfigDict(from_attributes=True)
