# app/schemas/lot.py
from datetime import date
from typing import Optional, Annotated

from pydantic import BaseModel, Field, ConfigDict
from app.schemas.item import ItemRead


# CREATE  (check-in payload)
class LotCreate(BaseModel):
    """
    JSON body for /lots/check-in.
    The service layer generates lot_serial, barcode_payload, status, etc.
    """
    item_id: int = Field(..., ge=1)
    quantity_received: Annotated[int, Field(ge=1)]     # must be ≥ 1
    expiration_date: date
    invoice_filename: Optional[str] = None
    date_received: Optional[date] = None


# READ   (full lot, returned by API)
class LotRead(BaseModel):
    id: int
    item: ItemRead
    lot_serial: int
    barcode_payload: str
    quantity_received: int
    quantity_remaining: int
    expiration_date: date
    date_received: date
    status: str
    invoice_file: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# SCAN / CHECK-OUT
class LotScanRequest(BaseModel):
    """
    Body for /lots/scan operator just scans the label.
    `qty` is optional; default 1 handles the common case of single-kit withdrawal.
    """
    barcode_payload: str
    qty: Annotated[int, Field(ge=1)] = 1


class LotScanResponse(BaseModel):
    """Returned by /lots/scan so the UI can show remaining stock."""
    lot_id: int
    barcode_payload: str
    quantity_withdrawn: int
    quantity_remaining: int
    total_item_remaining: int   # remaining across all lots of that item

    model_config = ConfigDict(from_attributes=True)
