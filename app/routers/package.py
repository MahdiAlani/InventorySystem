from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.sqlite import get_db
from app.schemas.package import PackageRead
from app.services.packages import list_packages

router = APIRouter(prefix="/packages", tags=["packages"])

# List packages
@router.get("", response_model=list[PackageRead])
def list_packages(
    barcode: str | None = None,
    status: str | None = None,
    lot_id: int | None = None,
    storage_location_id: int | None = None,
    db: Session = Depends(get_db),
):
    return list_packages(barcode, status, lot_id, storage_location_id, db)