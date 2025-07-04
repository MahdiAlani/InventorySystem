from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.sqlite import get_db
from app.models.lot import Lot
from app.schemas.lot import LotRead, LotUpdate
from app.core.security import require_admin
from app.services.lots import update_lot, list_lots

router = APIRouter(prefix="/lots", tags=["lots"])

# List lots
@router.get("", response_model=list[LotRead])
def list_lots(
    product_id: int | None = None,
    serial: str | None = None,
    db: Session = Depends(get_db),
):
    return list_lots(product_id, serial, db)

# Get a lot
@router.get("/{lot_id}", response_model=LotRead)
def get_lot(lot_id: int, db: Session = Depends(get_db)):
    lot = db.get(Lot, lot_id)
    if not lot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lot not found")
    return lot

# Update a lot
@router.put("/{lot_id}", response_model=LotRead, dependencies=[Depends(require_admin)])
def update_lot(lot_id: int, data: LotUpdate, db: Session = Depends(get_db)):
    return update_lot(lot_id, data, db)