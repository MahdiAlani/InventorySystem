from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.sqlite import get_db
from app.schemas.storage_location import StorageLocationRead
from app.schemas.unit_of_measure import UnitOfMeasureRead
from app.schemas.department import DepartmentRead
from app.schemas.category import CategoryRead
from app.services.categories import list_categories as list_categories_service
from app.services.storage_locations import list_locations as list_locations_service
from app.services.uom import list_uoms as list_uoms_service
from app.services.departments import list_departments as list_departments_service

router = APIRouter(prefix="/references", tags=["references"])

# List storage locations
@router.get("/locations", response_model=list[StorageLocationRead])
def list_locations(
    name: str | None = None,
    db: Session = Depends(get_db),
):
    return list_locations_service(name, db)

# List units of measure
@router.get("/uoms", response_model=list[UnitOfMeasureRead])
def list_uoms(
    label: str | None = None,
    db: Session = Depends(get_db),
):
    return list_uoms_service(label, db)

# List categories
@router.get("/categories", response_model=list[CategoryRead])
def list_categories(
    db: Session = Depends(get_db),
):
    return list_categories_service(db)


# List departments
@router.get("/departments", response_model=list[DepartmentRead])
def list_departments(
    db: Session = Depends(get_db),
):
    return list_departments_service(db)
