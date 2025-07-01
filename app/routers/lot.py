from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.db.sqlite import get_db
from app.models.lot import Lot, LotStatus
from app.schemas.lot import LotCreate, LotRead, LotUpdate

router = APIRouter(prefix="/lots", tags=["lots"])


# endpoints
@router.post(
    "",
    response_model=LotRead,
    status_code=status.HTTP_201_CREATED,
)
def create_lot(lot: LotCreate, db: Session = Depends(get_db)):
    """
    Create a new lot.
    """
    # Check if lot already exists
    existing_lot = _lot_by_product_serial(db, lot.product_id, lot.serial)

    if existing_lot is not None:
        raise HTTPException(status_code=400, detail="Lot with this product and serial already exists")
    
    # Create new lot with package_remaining equal to package_received
    lot_data = lot.model_dump()
    lot_data["package_remaining"] = lot_data["package_received"]
    lot = Lot(**lot_data)
    db.add(lot)

    db.commit()
    db.refresh(lot)
    return lot


@router.get("", response_model=list[LotRead])
def get_lots(
    product_id: int | None = None,
    serial: str | None = None,
    status: LotStatus | None = None,
    location_id: int | None = None,
    skip: int = Query(default=0, ge=0, le=1000000),
    limit: int = Query(default=100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    """
    Get lots with optional filters.
    """
    query = db.query(Lot)
    
    if product_id:
        query = query.filter_by(product_id=product_id)
    if serial:
        query = query.filter_by(serial=serial)
    if status:
        query = query.filter_by(status=status)
    if location_id:
        query = query.filter_by(location_id=location_id)
        
    return query.order_by(Lot.id).offset(skip).limit(limit).all()

@router.get("/{lot_id}", response_model=LotRead)
def get_lot(lot_id: int, db: Session = Depends(get_db)):
    """Get a lot by ID"""
    return _get_or_404(db, lot_id)

@router.put("/{lot_id}", response_model=LotRead)
def update_lot(lot_id: int, payload: LotUpdate, db: Session = Depends(get_db)):
    """Update a lot"""
    lot = _get_or_404(db, lot_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(lot, field, value)
    db.commit()
    db.refresh(lot)
    return lot

@router.delete("/{lot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lot(lot_id: int, db: Session = Depends(get_db)):
    """Delete a lot"""
    lot = _get_or_404(db, lot_id)
    db.delete(lot)
    db.commit()

# helpers
def _lot_by_product_serial(
    db: Session,
    product_id: int,
    serial: str,
) -> Lot | None:
    return (
        db.query(Lot)
        .filter(and_(Lot.product_id == product_id, Lot.serial == serial))
        .one_or_none()
    )


def _get_or_404(db: Session, lot_id: int) -> Lot:
    lot = db.get(Lot, lot_id)
    if lot is None:
        raise HTTPException(status_code=404, detail="Lot not found")
    return lot
