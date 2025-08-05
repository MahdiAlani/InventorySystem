from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.sqlite import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.package import PackageRead, PackageCreate, PackageUpdate
from app.services.packages import (
    list_packages as list_packages_service,
    create_package as create_package_service,
    update_package as update_package_service,
)
from app.models.package import Package

router = APIRouter(prefix="/packages", tags=["packages"])

# List packages
@router.get("", response_model=list[PackageRead])
def list_packages_endpoint(
    barcode: str | None = None,
    status: str | None = None,
    lot_id: int | None = None,
    storage_location_id: int | None = None,
    db: Session = Depends(get_db),
):
    return list_packages_service(barcode, status, lot_id, storage_location_id, db)

# Create a package (not used in tests but provided for completeness)
@router.post("", response_model=PackageRead, status_code=status.HTTP_201_CREATED)
def create_package_endpoint(
    data: PackageCreate, 
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return create_package_service(data, user, db)

# Get a single package
@router.get("/{package_id}", response_model=PackageRead)
def get_package_endpoint(package_id: int, db: Session = Depends(get_db)):
    pkg = db.get(Package, package_id)
    if not pkg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")
    return pkg

# Update a package
@router.put("/{package_id}", response_model=PackageRead)
def update_package_endpoint(package_id: int, data: PackageUpdate, db: Session = Depends(get_db)):
    return update_package_service(package_id, data, db)