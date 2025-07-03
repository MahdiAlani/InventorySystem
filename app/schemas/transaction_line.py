from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
from app.schemas.package import PackageRead
from app.schemas.transaction import TransactionRead


class TransactionLineBase(BaseModel):
    """Base schema for TransactionLine with common attributes"""
    transaction_id:   int
    package_id:       int
    quantity_change:  int


class TransactionLineCreate(TransactionLineBase):
    """Schema for creating a new transaction line"""
    pass


class TransactionLineUpdate(BaseModel):
    """Schema for updating an existing transaction line"""
    transaction_id:   Optional[int] = None
    package_id:       Optional[int] = None
    quantity_change:  Optional[int] = None


class TransactionLineRead(TransactionLineBase):
    """Schema for reading transaction line data"""
    id: int
    model_config = ConfigDict(from_attributes=True)
