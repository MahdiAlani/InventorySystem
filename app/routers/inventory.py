from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.sqlite import get_db
from app.models.user import User
from app.core.security import get_current_user, NotFoundError
from app.schemas.check_in import CheckInBatch, CheckInResponse
from app.schemas.check_out import (
    CheckoutRequest,
    CheckoutPreviewResponse,
    CheckoutConfirmRequest,
    CheckoutConfirmResponse,
    ReservedPackage,
)
from app.services.inventory import receive_batch, prepare_checkout, finalize_checkout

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
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# Check out preview – reserve stock
@router.post(
    "/checkout/preview",
    response_model=CheckoutPreviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def checkout_preview(
    payload: CheckoutRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        tx, picked = prepare_checkout(db, user, payload)
        packages_resp = [
            (
                # For packages-only products, the UI should pick 1 per package
                ReservedPackage(
                    package_id=pkg.id,
                    barcode=pkg.barcode,
                    lot_id=pkg.lot_id,
                    units_to_pick=(1 if getattr(pkg.lot.product, "packages_only", False) else units),
                )
            )
            for pkg, units in picked
        ]
        return CheckoutPreviewResponse(checkout_id=tx.id, packages=packages_resp)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


# Check out confirm – finalize transaction
@router.post(
    "/checkout/confirm",
    response_model=CheckoutConfirmResponse,
)
def checkout_confirm(
    payload: CheckoutConfirmRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        tx = finalize_checkout(db, user, payload)
        return CheckoutConfirmResponse(transaction_id=tx.id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
