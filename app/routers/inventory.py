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
    CheckoutScanRequest,
    CheckoutScanResponse,
)
from app.services.inventory import (
    receive_batch,
    prepare_checkout,
    finalize_checkout,
    apply_scan_to_checkout,
)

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
        packages_resp = []
        for pkg, units in picked:
            prod = pkg.lot.product
            units_to_pick = 1 if getattr(prod, "packages_only", False) else units
            # If product does not use expiration dates, do not show concrete barcode/lot to UI
            if getattr(prod, "allow_expiration", True) is False:
                packages_resp.append(
                    ReservedPackage(
                        package_id=pkg.id,
                        barcode=None,
                        lot_id=None,
                        units_to_pick=units_to_pick,
                    )
                )
            else:
                packages_resp.append(
                    ReservedPackage(
                        package_id=pkg.id,
                        barcode=pkg.barcode,
                        lot_id=pkg.lot_id,
                        units_to_pick=units_to_pick,
                    )
                )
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


# Scan a package into a pending checkout (allocates from scanned package first)
@router.post(
    "/checkout/scan",
    response_model=CheckoutScanResponse,
)
def checkout_scan(
    payload: CheckoutScanRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return apply_scan_to_checkout(db, user, payload)
    except NotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
