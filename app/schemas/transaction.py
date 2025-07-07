from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
from app.models.enums import TxType, TransactionStatus


class TransactionBase(BaseModel):
    """Base schema for Transaction with common attributes"""
    type:              TxType
    user_id:           int
    note:              Optional[str] = None
    status:            TransactionStatus


class TransactionCreate(TransactionBase):
    """Schema for creating a new transaction"""
    pass


class TransactionUpdate(BaseModel):
    """Schema for updating an existing transaction"""
    type:              Optional[TxType] = None
    user_id:           Optional[int] = None
    note:              Optional[str] = None
    status:            Optional[TransactionStatus] = TransactionStatus.pending

class TransactionRead(TransactionBase):
    """Schema for reading transaction data"""
    id: int
    model_config = ConfigDict(from_attributes=True)
