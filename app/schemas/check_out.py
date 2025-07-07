from typing import List, Optional

from pydantic import BaseModel, Field, ConfigDict


class CheckoutLine(BaseModel):
    """Client wants to take this many *units* of a given product."""
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0)


class CheckoutRequest(BaseModel):
    """Payload for the preview endpoint."""
    note: Optional[str] = Field(None, max_length=200)
    lines: List[CheckoutLine]


class ReservedPackage(BaseModel):
    """Represents how many units to pick from a concrete package."""
    package_id: int
    barcode: str
    lot_id: int
    units_to_pick: int


class CheckoutPreviewResponse(BaseModel):
    checkout_id: int  # == Transaction.id (header-only at this point)
    packages: List[ReservedPackage]
    model_config = ConfigDict(from_attributes=True)

class CheckoutConfirmRequest(BaseModel):
    checkout_id: int


class CheckoutConfirmResponse(BaseModel):
    transaction_id: int
    model_config = ConfigDict(from_attributes=True) 