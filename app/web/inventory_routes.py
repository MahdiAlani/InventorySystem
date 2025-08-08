"""Inventory management web routes (check-in/check-out)."""
from fastapi import APIRouter, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy.orm import Session
from datetime import date
from typing import List, Optional

from app.db.sqlite import get_db
from app.core.security import get_current_user
from app.core.toast import toast_response
from app.models.user import User
from app.models.transaction import Transaction
from app.schemas.check_in import CheckInBatch, CheckInLine
from app.schemas.check_out import CheckoutRequest, CheckoutLine, CheckoutConfirmRequest
from app.services.inventory import (
    receive_batch, prepare_checkout, finalize_checkout,
    list_user_pending_checkouts, cancel_pending_checkout
)
from app.web.utils import templates, get_base_template_context, get_products_for_form, get_locations_for_form
    

router = APIRouter()


# ---------------------------------------------------------------------------
# Check-In page (web)
# ---------------------------------------------------------------------------

@router.get("/check-in", response_class=HTMLResponse)
def check_in_form(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Render the check-in form."""
    products = get_products_for_form(db)
    locations = get_locations_for_form(db)

    return templates.TemplateResponse(
        "check_in.html",
        get_base_template_context(
            user,
            request=request,
            products=products,
            locations=locations
        ),
    )


@router.post("/check-in/confirm")
def check_in_confirm(
    request: Request,
    product_id: List[int] = Form(...),
    lot_number: List[str] | None = Form(None),
    quantity: List[int] = Form(...),
    storage_location_id: List[int] = Form(...),
    expiration: List[str] | None = Form(None),
    temp_on_arrival: List[str] | None = Form(None),
    note: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Persist the batch and print labels, then show success toast."""
    count = len(product_id)
    if not (
        count
        and len(quantity) == count
        and len(storage_location_id) == count
        and (lot_number is None or len(lot_number) == count)
        and (expiration is None or len(expiration) == count)
    ):
        raise HTTPException(status_code=400, detail="Malformed submission – mismatched field lengths")

    lines: list[CheckInLine] = []
    for i in range(count):
        exp_date = None
        if expiration and expiration[i]:
            try:
                exp_date = date.fromisoformat(expiration[i])
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid expiration date")

        lines.append(
            CheckInLine(
                product_id=product_id[i],
                lot_number=lot_number[i] if lot_number else None,
                quantity=quantity[i],
                storage_location_id=storage_location_id[i],
                temp_on_arrival=temp_on_arrival[i] + "°C" if temp_on_arrival else None,
                expiration_date=exp_date,
            )
        )

    batch = CheckInBatch(note=note, lines=lines)

    # Business logic – also prints barcodes
    receive_batch(db, user, batch)

    return toast_response("Check-in successful! Apply barcodes to packages.", redirect="/")

@router.post("/check-in/print")
def check_in_print(
    request: Request,
    # reprint key can be "", so take str and coerce
    batch_id: Optional[str] = Form(None),

    # first-print payload must be optional on reprints
    product_id: Optional[List[int]] = Form(None),
    lot_number: Optional[List[str]] = Form(None),
    quantity: Optional[List[int]] = Form(None),
    storage_location_id: Optional[List[int]] = Form(None),
    expiration: Optional[List[str]] = Form(None),
    temp_on_arrival: Optional[List[str]] = Form(None),
    note: Optional[str] = Form(None),

    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Create the batch on first print, or regenerate labels for reprints."""
    from app.core.label_pdf import generate_labels_pdf

    # coerce batch_id
    bid: Optional[int] = int(batch_id) if batch_id and batch_id.strip() else None

    # Reprint path
    if bid is not None:
        tx = db.query(Transaction).get(bid)
        if not tx:
            raise HTTPException(status_code=404, detail="Batch not found")
    else:
        # First print path
        if not product_id or not quantity or not storage_location_id:
            raise HTTPException(status_code=400, detail="Malformed submission")

        count = len(product_id)
        if not (
            count
            and len(quantity) == count
            and len(storage_location_id) == count
            and (lot_number is None or len(lot_number) == count)
            and (expiration is None or len(expiration) == count)
        ):
            raise HTTPException(status_code=400, detail="Malformed submission – mismatched field lengths")

        lines: list[CheckInLine] = []
        for i in range(count):
            exp_date = None
            if expiration and expiration[i]:
                try:
                    exp_date = date.fromisoformat(expiration[i])
                except ValueError:
                    raise HTTPException(status_code=400, detail="Invalid expiration date")

            lines.append(
                CheckInLine(
                    product_id=product_id[i],
                    lot_number=lot_number[i] if lot_number else None,
                    quantity=quantity[i],
                    storage_location_id=storage_location_id[i],
                    temp_on_arrival=temp_on_arrival[i] + "°C" if temp_on_arrival else None,
                    expiration_date=exp_date,
                )
            )

        batch = CheckInBatch(note=note, lines=lines)
        tx = receive_batch(db, user, batch)

    # Generate PDF from the existing transaction lines
    packages = [l.package for l in tx.transaction_lines]
    pdf_bytes = generate_labels_pdf(packages)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"X-Batch-Id": str(tx.id)},
    )

# ---------------------------------------------------------------------------
# Check-Out page (web)
# ---------------------------------------------------------------------------

@router.get("/check-out", response_class=HTMLResponse)
def check_out_form(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Render the check-out form."""
    products = get_products_for_form(db)

    return templates.TemplateResponse(
        "check_out.html",
        get_base_template_context(
            user,
            request=request,
            products=products
        ),
    )


@router.post("/check-out/preview")
def check_out_preview(
    request: Request,
    product_id: List[int] = Form(...),
    quantity: List[int] = Form(...),
    note: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Reserve stock and display the list of packages to pick."""
    count = len(product_id)
    if not (count and len(quantity) == count):
        raise HTTPException(status_code=400, detail="Malformed submission – mismatched field lengths")

    # Build CheckoutRequest model
    lines = [
        CheckoutLine(product_id=product_id[i], quantity=quantity[i])
        for i in range(count)
    ]
    payload = CheckoutRequest(note=note, lines=lines)

    try:
        tx, picked = prepare_checkout(db, user, payload)
    except ValueError as e:
        return toast_response(str(e), success=False, status_code=400)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Redirect to the check_out_pick page
    return RedirectResponse(
        url=f"/check-out/pick?checkout_id={tx.id}",
        status_code=303
    )


@router.get("/check-out/pick")
def check_out_pick(
    request: Request,
    checkout_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Display the package scanning interface."""
    # Get transaction and packages
    tx = db.query(Transaction).get(checkout_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Checkout not found")

    packages = []
    for line in tx.transaction_lines:
        pkg = line.package
        packages.append({
            "barcode": pkg.barcode,
            "product_name": pkg.lot.product.name,
            "lot_code": pkg.lot.serial,
            "units": abs(line.quantity_change),
        })

    return templates.TemplateResponse(
        "check_out_pick.html",
        get_base_template_context(
            user,
            request=request,
            checkout_id=checkout_id,
            packages=packages
        ),
    )


@router.post("/check-out/confirm")
def check_out_confirm(
    request: Request,
    checkout_id: int = Form(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Finalize checkout and show success toast."""
    payload = CheckoutConfirmRequest(checkout_id=checkout_id)
    try:
        finalize_checkout(db, user, payload)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    return toast_response("Check-out successful!", redirect="/") 


@router.get("/check-out/cancel")
def check_out_cancel(
    request: Request,
    checkout_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Cancel a pending checkout and redirect to dashboard with toast."""
    try:
        tx = cancel_pending_checkout(db, user, checkout_id)
    except ValueError as e:
        return toast_response(str(e), success=False, status_code=400)

    # Render a cancelled banner snippet for HTMX swap
    return templates.TemplateResponse(
        "components/pending_banner.html",
        {
            "request": request,
            "tx": {
                "id": tx.id,
                "created_at": tx.created_at,
                "minutes_left": 0,
            },
            "state": "cancelled",
            "is_authenticated": True,
        },
    )