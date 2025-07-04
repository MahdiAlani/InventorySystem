from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.sqlite import get_db
from app.schemas.storage_location import StorageLocationRead
from app.schemas.unit_of_measure import UnitOfMeasureRead
from app.schemas.category import CategoryRead
from app.services.categories import list_categories
from app.services.storage_locations import list_locations
from app.services.uom import list_uoms

router = APIRouter(prefix="/references", tags=["references"])

# List storage locations
@router.get("/locations", response_model=list[StorageLocationRead])
def list_locations(db: Session = Depends(get_db)):
    return list_locations(db)

# List units of measure
@router.get("/uoms", response_model=list[UnitOfMeasureRead])
def list_uoms(db: Session = Depends(get_db)):
    return list_uoms(db)

# List categories
@router.get("/categories", response_model=list[CategoryRead])
def list_categories(db: Session = Depends(get_db)):
    return list_categories(db)
