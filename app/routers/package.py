from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.sqlite import get_db
from app.models.package import Package
from app.schemas.package import PackageCreate, PackageRead, PackageUpdate

router = APIRouter(prefix="/packages", tags=["packages"])


@router.get("", response_model=list[PackageRead])
def list_packages(
    code: str | None = None,
    status: str | None = None,
    lot_id: int | None = None,
    storage_location_id: int | None = None,
    db: Session = Depends(get_db),
):
    """List packages with optional filters."""
    query = db.query(Package)
    if code:
        query = query.filter(Package.code.ilike(f"%{code}%"))
    if status:
        query = query.filter(Package.status == status)
    if lot_id:
        query = query.filter(Package.lot_id == lot_id)
    if storage_location_id:
        query = query.filter(Package.storage_location_id == storage_location_id)
    return query.order_by(Package.code).all()


@router.post("", response_model=PackageRead, status_code=status.HTTP_201_CREATED)
def create_package(data: PackageCreate, db: Session = Depends(get_db)):
    pkg = Package(**data.model_dump())
    db.add(pkg)
    try:
        db.commit()
        db.refresh(pkg)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Package already exists")
    return pkg


@router.get("/{package_id}", response_model=PackageRead)
def get_package(package_id: int, db: Session = Depends(get_db)):
    pkg = db.get(Package, package_id)
    if not pkg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")
    return pkg


@router.put("/{package_id}", response_model=PackageRead)
def update_package(package_id: int, data: PackageUpdate, db: Session = Depends(get_db)):
    pkg = db.get(Package, package_id)
    if not pkg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(pkg, field, value)

    try:
        db.commit()
        db.refresh(pkg)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Package update conflict")
    return pkg


@router.delete("/{package_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_package(package_id: int, db: Session = Depends(get_db)):
    pkg = db.get(Package, package_id)
    if not pkg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")
    db.delete(pkg)
    db.commit() 