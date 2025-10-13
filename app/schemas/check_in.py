from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field, ConfigDict


class CheckInLine(BaseModel):
    """Flexible check-in line - most fields optional to accommodate product variations"""
    product_id:          int = Field(..., gt=0)
    lot_number:          Optional[str] = None
    quantity:            int = Field(..., gt=0)
    storage_location_id: int = Field(..., gt=0)
    expiration_date:     Optional[date] = Field(default=None, alias="expiration")
    temp_on_arrival:     Optional[str] = None
    
    # Additional flexible fields for varying product requirements
    units_per_package:   Optional[int] = Field(None, gt=0)
    notes:               Optional[str] = Field(None, max_length=500)

    # Accept both the field name and alias when constructing
    model_config = ConfigDict(populate_by_name=True)

class CheckInBatch(BaseModel):
    note: Optional[str] = Field(None, max_length=200)
    lines: List[CheckInLine]
    model_config = ConfigDict(populate_by_name=True)


class CheckInResponse(BaseModel):
    batch_id: int
    model_config = ConfigDict(from_attributes=True)
