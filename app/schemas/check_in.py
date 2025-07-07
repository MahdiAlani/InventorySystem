from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field, ConfigDict


class CheckInLine(BaseModel):
    product_id:    int   = Field(..., gt=0)
    lot_number:    str   = Field(..., min_length=1, max_length=50)
    quantity:      int   = Field(..., gt=0)
    storage_location_id: int = Field(..., gt=0)
    expiration:    date

class CheckInBatch(BaseModel):
    note: Optional[str] = Field(None, max_length=200)
    lines: List[CheckInLine]


class CheckInResponse(BaseModel):
    batch_id: int
    model_config = ConfigDict(from_attributes=True)
