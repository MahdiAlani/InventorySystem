from fastapi import Depends
from sqlalchemy.orm import Session
from app.db.sqlite import get_db
from app.models.storage_location import StorageLocation

def list_locations(
    name: str | None = None,
    min_temp: float | None = None,
    max_temp: float | None = None,
    db: Session = Depends(get_db),
):
    """List storage locations with optional filters:

    - *name*: partial match (ILIKE)
    - *min_temp* / *max_temp*: temperature range (inclusive)
    """
    query = db.query(StorageLocation)
    if name:
        query = query.filter(StorageLocation.name.ilike(f"%{name}%"))
    if min_temp is not None:
        query = query.filter(StorageLocation.temperature >= min_temp)
    if max_temp is not None:
        query = query.filter(StorageLocation.temperature <= max_temp)
    return query.order_by(StorageLocation.name).all()