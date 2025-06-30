# app/routers/lots.py
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user          # returns User model
from app.core.security import require_admin             # raises 403 if role != admin
from app.db.sqlite import get_db                               
from app.models.user import User
from app.schemas.lot import (
    LotCreate,
    LotRead,
    LotScanRequest,
    LotScanResponse,
)
from app.services.lot_service import LotService, ItemNotFound, DuplicateBarcode, LotNotFound, LotExpired, InsufficientStock

router = APIRouter(prefix="/lots", tags=["lots"])


# Helper function to get lot service
def get_lot_service(db: Session = Depends(get_db)) -> LotService:
    return LotService(db)


# CREATE / CHECK-IN
@router.post(
    "/check-in",
    response_model=LotRead,
    status_code=status.HTTP_201_CREATED,
)
def create_lot(
    payload: LotCreate,
    lot_service: LotService = Depends(get_lot_service),
    current_user: User = Depends(get_current_user),
):
    """
    Receive a shipment, create a Lot, generate barcode,
    and return the newly-created Lot.
    """
    try:
        lot = lot_service.create_lot(payload, current_user)
        return lot
    except ItemNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except DuplicateBarcode as exc:
        raise HTTPException(status_code=409, detail=str(exc))


# SCAN / CHECK-OUT
@router.post(
    "/scan",
    response_model=LotScanResponse,
    status_code=status.HTTP_200_OK,
)
def scan_lot(
    payload: LotScanRequest,
    lot_service: LotService = Depends(get_lot_service),
    current_user: User = Depends(get_current_user),
):
    """
    Decrement quantity via barcode scan (FIFO enforced
    inside lot_service). Returns remaining quantity.
    """
    try:
        result = lot_service.scan_lot(payload, current_user)
        return result
    except LotExpired as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except LotNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except InsufficientStock as exc:
        raise HTTPException(status_code=409, detail=str(exc))


# READ ONE
@router.get(
    "/{lot_id}",
    response_model=LotRead,
    status_code=status.HTTP_200_OK,
)
def get_lot(
    lot_id: int,
    lot_service: LotService = Depends(get_lot_service),
    current_user: User = Depends(get_current_user),
):
    """Return a single lot by primary key."""
    lot = lot_service.get_lot(lot_id)
    if not lot:
        raise HTTPException(status_code=404, detail="Lot not found")
    return lot


# LIST / FILTER
@router.get(
    "",
    response_model=List[LotRead],
    status_code=status.HTTP_200_OK,
)
def list_lots(
    status_filter: Optional[str] = None,        # e.g. stock / in_use / expired
    item_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 50,
    lot_service: LotService = Depends(get_lot_service),
    current_user: User = Depends(get_current_user),
):
    """List lots with optional status and item filters."""
    return lot_service.list_lots(
        status_filter=status_filter,
        item_id=item_id,
        skip=skip,
        limit=limit,
    )


# MANUAL ADJUST (admin only)
@router.patch(
    "/{lot_id}/adjust",
    response_model=LotRead,
    dependencies=[Depends(require_admin)],
)
def adjust_lot(
    lot_id: int,
    delta: int,
    note: str = "",
    lot_service: LotService = Depends(get_lot_service),
    current_user: User = Depends(get_current_user),
):
    """
    Admin-only quantity correction (e.g. damaged kit).
    `delta` may be positive or negative.
    """
    try:
        return lot_service.adjust_quantity(
            lot_id=lot_id,
            delta=delta,
            note=note,
            user=current_user
        )
    except LotNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
