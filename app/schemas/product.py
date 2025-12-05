from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class ProductBase(BaseModel):
    """Base schema for Product with common attributes"""
    name:              str = Field(..., min_length=1)
    ref:               str = Field(..., min_length=1)
    category_id:       Optional[int] = None
    department_id:     Optional[int] = None
    supplier:          str = Field(..., min_length=1)
    reorder_threshold: int = 0
    units_per_package: int = 1
    uom_id:            int
    storage_temp:      str = Field(..., min_length=1)
    description:       Optional[str] = None
    price:             float = 0
    product_stability: Optional[int] = None
    packages_only:     bool = False
    allow_expiration:  bool = True
    per_unit_threshold: bool = False

class ProductCreate(ProductBase):
    """Schema for creating a new product"""
    pass


class ProductUpdate(BaseModel):
    """Schema for updating an existing product"""
    name:              Optional[str] = Field(None, min_length=1)
    ref:               Optional[str] = Field(None, min_length=1)
    category_id:       Optional[int] = None
    department_id:     Optional[int] = None
    supplier:          Optional[str] = None
    reorder_threshold: Optional[int] = None
    units_per_package: Optional[int] = None
    uom_id:            Optional[int] = None
    storage_temp:      Optional[str] = Field(None, min_length=1)
    description:       Optional[str] = None
    price:             Optional[float] = None
    product_stability: Optional[int] = None
    packages_only:     Optional[bool] = None
    allow_expiration:  Optional[bool] = None
    per_unit_threshold: Optional[bool] = None

class ProductRead(ProductBase):
    """Schema for reading product data"""
    id: int
    model_config = ConfigDict(from_attributes=True)
