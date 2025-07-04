from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.sqlite import get_db
from app.services.lots import create_lot, list_lots
from app.models.lot import Lot
from app.models.product import Product
from app.schemas.lot import LotCreate
from app.models.user import User
from app.core.security import get_current_user
from app.services.transactions import create_transaction
from app.schemas.transaction import TransactionCreate
from app.schemas.check_in import CheckInBatch, CheckInResponse
from app.services.inventory import receive_batch

router = APIRouter(prefix="/inventory", tags=["inventory"])

"""
1. User logs in.
2. Check in system allows the user to search for an item, type in its lot number and quantity. If the lot already exists for that product, add to it, else create a new lot.
3. System generates serial numbers for new lots and a barcode label for each item that has been checked in.
4. Labels are printed and applied to each item that has been checked in by the user.
5. A "check‑in" transaction is stored in the database.
"""
@router.post(
    "/checkin",
    response_model=CheckInResponse,
    status_code=status.HTTP_201_CREATED,
)
def check_in(
    payload: CheckInBatch,
    db: Session = Depends(get_db),
    user: User   = Depends(get_current_user),
):
    try:
        batch = receive_batch(db, user, payload)
        return CheckInResponse(batch_id=batch.id)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))


# Check out
@router.post("/checkout")
def check_out(
    package_id: int,
    quantity: int,
    location_id: int,
    user_id: int,
    db: Session = Depends(get_db),
):
    pass
