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
    """Represents how many units to pick from a concrete package.

    When a product doesn't use expiration dates (allow_expiration=False), the UI does not
    need to present a specific lot/barcode. In that case, barcode and lot_id may be None.
    """
    package_id: int
    barcode: Optional[str] = None
    lot_id: Optional[int] = None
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


class CheckoutScanRequest(BaseModel):
    """Scan a specific package to allocate units to an existing pending checkout."""
    checkout_id: int
    product_id: int
    barcode: str
    requested_units: int = Field(..., gt=0)


class CheckoutScanResponse(BaseModel):
    checkout_id: int
    product_id: int
    allocated: ReservedPackage
    # Optional progress indicator – total units allocated for this product in the checkout
    total_units_for_product: int
    model_config = ConfigDict(from_attributes=True)