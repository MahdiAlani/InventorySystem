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


def get_location_by_id(location_id: int, db: Session = Depends(get_db)) -> StorageLocation | None:
    """Get a storage location by ID."""
    return db.query(StorageLocation).filter(StorageLocation.id == location_id).first()


# New: Create location
from fastapi import HTTPException, status
from app.schemas.storage_location import StorageLocationCreate, StorageLocationUpdate


def create_location(data: StorageLocationCreate, db: Session = Depends(get_db)):
    """Create a new storage location."""

    # Ensure name uniqueness
    existing = db.query(StorageLocation).filter(StorageLocation.name.ilike(data.name)).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Location name already exists")

    location = StorageLocation(**data.model_dump())
    db.add(location)
    db.commit()
    db.refresh(location)
    return location


def update_location(location_id: int, data: StorageLocationUpdate, db: Session = Depends(get_db)):
    """Update an existing storage location by ID."""
    location: StorageLocation | None = db.get(StorageLocation, location_id)
    if not location:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storage location not found")

    # If name changed, ensure uniqueness
    if data.name and data.name.lower() != location.name.lower():
        if db.query(StorageLocation).filter(StorageLocation.name.ilike(data.name)).first():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Location name already exists")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(location, field, value)
    db.add(location)
    db.commit()
    db.refresh(location)
    return location


def delete_location(location_id: int, db: Session = Depends(get_db)):
    """Delete a storage location."""
    location: StorageLocation | None = db.get(StorageLocation, location_id)
    if not location:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storage location not found")
    
    # Check if location is being used by any packages
    from app.models.package import Package
    package_count = db.query(Package).filter(Package.storage_location_id == location_id).count()
    if package_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete storage location: {package_count} package(s) are stored here"
        )
    
    db.delete(location)
    db.commit()
    return {"message": "Storage location deleted successfully"}