from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.sqlite import get_db
from app.models.unit_of_measure import UnitOfMeasure
from app.schemas.unit_of_measure import UnitOfMeasureCreate, UnitOfMeasureUpdate

def list_uoms(
    label: str | None = None,
    db: Session = Depends(get_db),
):
    """List units of measure. Optional filter by partial *label*."""
    query = db.query(UnitOfMeasure)
    if label:
        query = query.filter(UnitOfMeasure.label.ilike(f"%{label}%"))
    return query.order_by(UnitOfMeasure.label).all()


def get_uom_by_id(uom_id: int, db: Session = Depends(get_db)) -> UnitOfMeasure | None:
    """Get a unit of measure by ID."""
    return db.query(UnitOfMeasure).filter(UnitOfMeasure.id == uom_id).first()

def create_uom(data: UnitOfMeasureCreate, db: Session):
    """Create a new unit of measure."""
    # Check if label already exists
    existing = db.query(UnitOfMeasure).filter(UnitOfMeasure.label == data.label).first()
    if existing:
        raise HTTPException(status_code=400, detail="Unit of measure with this label already exists")
    
    uom = UnitOfMeasure(**data.model_dump())
    db.add(uom)
    db.commit()
    db.refresh(uom)
    return uom

def update_uom(uom_id: int, data: UnitOfMeasureUpdate, db: Session):
    """Update an existing unit of measure."""
    uom = db.get(UnitOfMeasure, uom_id)
    if not uom:
        raise HTTPException(status_code=404, detail="Unit of measure not found")
    
    # Check if new label conflicts with existing
    if data.label and data.label != uom.label:
        existing = db.query(UnitOfMeasure).filter(UnitOfMeasure.label == data.label).first()
        if existing:
            raise HTTPException(status_code=400, detail="Unit of measure with this label already exists")
    
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(uom, field, value)
    
    db.commit()
    db.refresh(uom)
    return uom

def delete_uom(uom_id: int, db: Session):
    """Delete a unit of measure."""
    uom = db.get(UnitOfMeasure, uom_id)
    if not uom:
        raise HTTPException(status_code=404, detail="Unit of measure not found")
    
    # Check if UOM is being used by any products
    from app.models.product import Product
    product_count = db.query(Product).filter(Product.uom_id == uom_id).count()
    if product_count > 0:
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot delete unit of measure: {product_count} product(s) are using it"
        )
    
    db.delete(uom)
    db.commit()
    return {"message": "Unit of measure deleted successfully"}