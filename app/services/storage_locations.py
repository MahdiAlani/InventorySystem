from fastapi import Depends
from sqlalchemy.orm import Session
from app.db.sqlite import get_db
from app.models.storage_location import StorageLocation

def list_locations(
    name: str | None = None,
    db: Session = Depends(get_db),
):
    """List storage locations with optional filters:

    - *name*: partial match (ILIKE)
    """
    query = db.query(StorageLocation)
    if name:
        query = query.filter(StorageLocation.name.ilike(f"%{name}%"))
    return query.order_by(StorageLocation.name).all()