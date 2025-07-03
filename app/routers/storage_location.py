from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.sqlite import get_db
from app.schemas.storage_location import (
    StorageLocationCreate,
    StorageLocationRead,
    StorageLocationUpdate,
)
from app.models.storage_location import StorageLocation

router = APIRouter(prefix="/locations", tags=["storage_locations"])


@router.get("", response_model=list[StorageLocationRead])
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


@router.post("", response_model=StorageLocationRead, status_code=status.HTTP_201_CREATED)
def create_location(data: StorageLocationCreate, db: Session = Depends(get_db)):
    """Create a new storage location."""

    # Check if the location already exists
    if db.get(StorageLocation, data.name):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Storage location already exists")

    location = StorageLocation(**data.model_dump())
    db.add(location)
    try:
        db.commit()
        db.refresh(location)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Storage location already exists",
        )
    return location


@router.get("/{location_id}", response_model=StorageLocationRead)
def get_location(location_id: int, db: Session = Depends(get_db)):
    """Retrieve a storage location by ID."""
    location = db.get(StorageLocation, location_id)
    if not location:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storage location not found")
    return location


@router.put("/{location_id}", response_model=StorageLocationRead)
def update_location(location_id: int, data: StorageLocationUpdate, db: Session = Depends(get_db)):
    """Update a storage location."""
    location = db.get(StorageLocation, location_id)
    if not location:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storage location not found")

    # Check if the location already exists
    if data.name:
        if db.get(StorageLocation, data.name):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Storage location already exists")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(location, field, value)

    try:
        db.commit()
        db.refresh(location)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Storage location already exists",
        )
    return location


@router.delete("/{location_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_location(location_id: int, db: Session = Depends(get_db)):
    """Delete a storage location."""
    location = db.get(StorageLocation, location_id)
    if not location:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storage location not found")

    db.delete(location)
    db.commit() 