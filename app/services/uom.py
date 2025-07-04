from fastapi import Depends
from sqlalchemy.orm import Session
from app.db.sqlite import get_db
from app.models.unit_of_measure import UnitOfMeasure

def list_uoms(
    label: str | None = None,
    db: Session = Depends(get_db),
):
    """List units of measure. Optional filter by partial *label*."""
    query = db.query(UnitOfMeasure)
    if label:
        query = query.filter(UnitOfMeasure.label.ilike(f"%{label}%"))
    return query.order_by(UnitOfMeasure.label).all()