from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class ProductBase(BaseModel):
    """Base schema for Product with common attributes"""
    code:              str
    name:              str
    category_id:       int
    supplier:          str
    reorder_threshold: int = 0
    uses_per_package:  int = 1
    uom_id:            int
    storage_temp:      str
    description:       Optional[str] = None


class ProductCreate(ProductBase):
    """Schema for creating a new product"""
    pass


class ProductUpdate(BaseModel):
    """Schema for updating an existing product"""
    code:              Optional[str] = None
    name:              Optional[str] = None
    category_id:       Optional[int] = None
    supplier:          Optional[str] = None
    reorder_threshold: Optional[int] = None
    uses_per_package:  Optional[int] = None
    uom_id:            Optional[int] = None
    storage_temp:      Optional[str] = None
    description:       Optional[str] = None


class ProductRead(ProductBase):
    """Schema for reading product data"""
    id: int
    model_config = ConfigDict(from_attributes=True)
