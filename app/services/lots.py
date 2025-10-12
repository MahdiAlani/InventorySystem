from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.sqlite import get_db
from app.models.lot import Lot
from app.schemas.lot import LotCreate, LotUpdate
from app.models.product import Product
from app.models.storage_location import StorageLocation
from sqlalchemy.exc import IntegrityError

def list_lots(
    product_id: int | None = None,
    serial: str | None = None,
    db: Session = Depends(get_db),
):
    """List lots with optional filters by *product_id* or partial *serial*."""
    query = db.query(Lot)
    if product_id:
        query = query.filter(Lot.product_id == product_id)
    if serial:
        query = query.filter(Lot.serial.ilike(f"%{serial}%"))
    return query.order_by(Lot.serial).all()

def create_lot(data: LotCreate, db: Session = Depends(get_db)):
    """Create a new lot."""

    # Check if the product exists
    product = db.get(Product, data.product_id)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    # Check if the storage location exists (required)
    storage_location = db.get(StorageLocation, data.storage_location_id)
    if not storage_location:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storage location not found")

    # Check if the lot already exists for the same product by (product_id, serial)
    exists = (
        db.query(Lot)
        .filter(Lot.product_id == data.product_id, Lot.serial == data.serial)
        .first()
    )
    if exists:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lot already exists")

    lot = Lot(**data.model_dump())
    db.add(lot)
    try:
        db.commit()
        db.refresh(lot)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Lot already exists",
        )
    return lot

def update_lot(lot_id: int, data: LotUpdate, db: Session = Depends(get_db)):
    lot = db.get(Lot, lot_id)
    if not lot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lot not found")

    # Check if the product exists
    if data.product_id:
        product = db.get(Product, data.product_id)
        if not product:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    # Check if the lot already exists
    if data.serial:
        if db.get(Lot, data.serial):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lot already exists")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(lot, field, value)

    try:
        db.commit()
        db.refresh(lot)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lot update conflict")
    return lot