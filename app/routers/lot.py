from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.sqlite import get_db
from app.models.lot import Lot
from app.schemas.lot import LotRead, LotUpdate, LotCreate
from app.core.security import require_admin
from app.services.lots import update_lot as update_lot_service, list_lots as list_lots_service, create_lot as create_lot_service

router = APIRouter(prefix="/lots", tags=["lots"])

# Create a lot
@router.post("", response_model=LotRead, status_code=status.HTTP_201_CREATED)
def create_lot_endpoint(data: LotCreate, db: Session = Depends(get_db)):
    return create_lot_service(data, db)

# List lots
@router.get("", response_model=list[LotRead])
def list_lots_endpoint(
    product_id: int | None = None,
    serial: str | None = None,
    db: Session = Depends(get_db),
):
    return list_lots_service(product_id, serial, db)

# Get a lot
@router.get("/{lot_id}", response_model=LotRead)
def get_lot(lot_id: int, db: Session = Depends(get_db)):
    lot = db.get(Lot, lot_id)
    if not lot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lot not found")
    return lot

# Update a lot
@router.put("/{lot_id}", response_model=LotRead, dependencies=[Depends(require_admin)])
def update_lot_endpoint(lot_id: int, data: LotUpdate, db: Session = Depends(get_db)):
    return update_lot_service(lot_id, data, db)