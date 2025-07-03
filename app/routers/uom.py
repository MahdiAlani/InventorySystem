from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.sqlite import get_db
from app.schemas.unit_of_measure import (
    UnitOfMeasureCreate,
    UnitOfMeasureRead,
    UnitOfMeasureUpdate,
)
from app.models.unit_of_measure import UnitOfMeasure

router = APIRouter(prefix="/uoms", tags=["unit_of_measure"])


@router.get("", response_model=list[UnitOfMeasureRead])
def list_uoms(
    label: str | None = None,
    db: Session = Depends(get_db),
):
    """List units of measure. Optional filter by partial *label*."""
    query = db.query(UnitOfMeasure)
    if label:
        query = query.filter(UnitOfMeasure.label.ilike(f"%{label}%"))
    return query.order_by(UnitOfMeasure.label).all()


@router.post("", response_model=UnitOfMeasureRead, status_code=status.HTTP_201_CREATED)
def create_uom(data: UnitOfMeasureCreate, db: Session = Depends(get_db)):
    """Create a new unit of measure."""
    uom = UnitOfMeasure(**data.model_dump())
    db.add(uom)
    try:
        db.commit()
        db.refresh(uom)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unit of measure already exists",
        )
    return uom


@router.get("/{uom_id}", response_model=UnitOfMeasureRead)
def get_uom(uom_id: int, db: Session = Depends(get_db)):
    """Retrieve a unit of measure by ID."""
    uom = db.get(UnitOfMeasure, uom_id)
    if not uom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unit of measure not found")
    return uom


@router.put("/{uom_id}", response_model=UnitOfMeasureRead)
def update_uom(uom_id: int, data: UnitOfMeasureUpdate, db: Session = Depends(get_db)):
    """Update a unit of measure."""
    uom = db.get(UnitOfMeasure, uom_id)
    if not uom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unit of measure not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(uom, field, value)

    try:
        db.commit()
        db.refresh(uom)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unit of measure already exists",
        )
    return uom


@router.delete("/{uom_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_uom(uom_id: int, db: Session = Depends(get_db)):
    """Delete a unit of measure."""
    uom = db.get(UnitOfMeasure, uom_id)
    if not uom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unit of measure not found")

    db.delete(uom)
    db.commit() 