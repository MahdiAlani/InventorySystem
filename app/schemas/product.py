from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class ProductBase(BaseModel):
    """Base schema for Product with common attributes"""
    code:              str = Field(..., min_length=1)
    name:              str = Field(..., min_length=1)
    category_id:       int
    supplier:          str = Field(..., min_length=1)
    reorder_threshold: int = 0
    uses_per_package:  int = 1
    uom_id:            int
    storage_temp:      str = Field(..., min_length=1)
    description:       Optional[str] = None


class ProductCreate(ProductBase):
    """Schema for creating a new product"""
    pass


class ProductUpdate(BaseModel):
    """Schema for updating an existing product"""
    code:              Optional[str] = Field(None, min_length=1)
    name:              Optional[str] = Field(None, min_length=1)
    category_id:       Optional[int] = None
    supplier:          Optional[str] = Field(None, min_length=1)
    reorder_threshold: Optional[int] = None
    uses_per_package:  Optional[int] = None
    uom_id:            Optional[int] = None
    storage_temp:      Optional[str] = Field(None, min_length=1)
    description:       Optional[str] = None


class ProductRead(ProductBase):
    """Schema for reading product data"""
    id:               int
    package_remaining: int
    model_config     = ConfigDict(from_attributes=True)
