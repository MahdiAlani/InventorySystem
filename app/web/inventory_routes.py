"""Inventory management web routes (check-in/check-out)."""
from fastapi import APIRouter, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from datetime import date
from typing import List, Optional

from app.db.sqlite import get_db
from app.core.security import get_current_user
from app.core.toast import toast_response
from app.models.user import User
from app.models.transaction import Transaction
from app.schemas.check_in import CheckInBatch, CheckInLine
from app.schemas.check_out import (
    CheckoutRequest, CheckoutLine, CheckoutConfirmRequest,
    CheckoutScanRequest,
)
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
    from app.web.utils import get_product_expiry_flags
    product_expiry_flags = get_product_expiry_flags(db)

    return templates.TemplateResponse(
        "check_in.html",
        get_base_template_context(
            user,
            request=request,
            products=products,
            locations=locations,
            product_expiry_flags=product_expiry_flags,
        ),
    )


@router.get("/api/products/{product_id}/in-use")
def product_in_use_status(
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Return whether a product has any opened packages currently in use (units_remaining < units_per_package).

    Only considers packages in stock and products with defined stability windows; ignores expired.
    """
    from app.models.package import Package as _Package
    from app.models.lot import Lot as _Lot
    from app.models.product import Product as _Product
    from app.models.enums import PackageStatus as _PackageStatus
    from datetime import date as _date

    prod = db.get(_Product, product_id)
    if not prod:
        return JSONResponse({"ok": False, "in_use": False, "count": 0})
    # Only consider in-use semantics for products with a stability window
    if getattr(prod, "product_stability", None) is None:
        return JSONResponse({"ok": True, "in_use": False, "count": 0})

    q = (
        db.query(_Package)
        .join(_Lot, _Package.lot_id == _Lot.id)
        .filter(_Lot.product_id == product_id)
        .filter(_Package.status == _PackageStatus.stock)
        .filter(_Package.units_remaining > 0)
        .filter(_Package.units_remaining < prod.units_per_package)
    )
    # Ignore expired
    q = q.filter((_Package.expiration_date.is_(None)) | (_Package.expiration_date >= _date.today()))

    opened = q.count()
    return JSONResponse({"ok": True, "in_use": opened > 0, "count": opened})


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
    from app.models.product import Product as _Product
    for i in range(count):
        # Look up product to determine if expiration is allowed
        prod = db.get(_Product, product_id[i])
        if not prod:
            raise HTTPException(status_code=400, detail=f"Product {product_id[i]} not found")

        exp_date = None
        if getattr(prod, 'allow_expiration', True):
            # If product requires expiration, a date must be provided
            if not expiration or not expiration[i]:
                raise HTTPException(status_code=400, detail="Expiration date required for selected product")
            try:
                exp_date = date.fromisoformat(expiration[i])
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid expiration date")
        else:
            # Optional: accept provided expiration if user entered one; otherwise None
            if expiration and expiration[i]:
                try:
                    exp_date = date.fromisoformat(expiration[i])
                except ValueError:
                    raise HTTPException(status_code=400, detail="Invalid expiration date")
            else:
                exp_date = None

        # Pass both field and alias for safety across Pydantic parsing paths
        lines.append(
            CheckInLine(
                product_id=product_id[i],
                lot_number=lot_number[i] if lot_number else None,
                quantity=quantity[i],
                storage_location_id=storage_location_id[i],
                temp_on_arrival=temp_on_arrival[i] if temp_on_arrival else None,
                expiration_date=exp_date,
                expiration=exp_date,  # alias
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
        from app.models.product import Product as _Product
        for i in range(count):
            # validate per product allow_expiration
            prod = db.get(_Product, product_id[i])
            if not prod:
                raise HTTPException(status_code=400, detail=f"Product {product_id[i]} not found")

            exp_date = None
            if getattr(prod, 'allow_expiration', True):
                if not expiration or not expiration[i]:
                    raise HTTPException(status_code=400, detail="Expiration date required for selected product")
                try:
                    exp_date = date.fromisoformat(expiration[i])
                except ValueError:
                    raise HTTPException(status_code=400, detail="Invalid expiration date")
            else:
                if expiration and expiration[i]:
                    try:
                        exp_date = date.fromisoformat(expiration[i])
                    except ValueError:
                        raise HTTPException(status_code=400, detail="Invalid expiration date")
                else:
                    exp_date = None

            lines.append(
                CheckInLine(
                    product_id=product_id[i],
                    lot_number=lot_number[i] if lot_number else None,
                    quantity=quantity[i],
                    storage_location_id=storage_location_id[i],
                    temp_on_arrival=temp_on_arrival[i] if temp_on_arrival else None,
                    expiration_date=exp_date,
                    expiration=exp_date,  # alias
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
    from app.models.package import Package as _Package
    from app.models.lot import Lot as _Lot
    from app.models.product import Product as _Product
    from app.models.enums import PackageStatus as _PackageStatus
    from datetime import date as _date
    for line in tx.transaction_lines:
        pkg = line.package
        prod = pkg.lot.product
        # Placeholder (flexible) definition for non-expiring products: unreserved line representing remaining requirement
        if getattr(prod, 'allow_expiration', True) is False:
            flexible = (pkg.reserved_by_id is None)
        else:
            flexible = False
        # Units to display: for flexible rows show the total required from request (line.quantity_change)
        # otherwise show 1 for packages_only or the concrete units allocated for that line
        if flexible:
            units_val = abs(line.quantity_change)
        else:
            units_val = 1 if getattr(prod, 'packages_only', False) else abs(line.quantity_change)
        packages.append({
            # Hide specific identifiers when flexible (user can scan any package for this product)
            "barcode": (None if flexible else pkg.barcode),
            "product_name": prod.name,
            "lot_code": (None if flexible else pkg.lot.serial),
            "units": units_val,
            "product_id": prod.id,
            "flexible": flexible,
            # Mark concrete non-expiring lines as scanned so resume shows correct state
            "scanned": (getattr(prod, 'allow_expiration', True) is False and not flexible),
        })

    # Build warnings: for each product in this checkout, if there exists an opened
    # (partially used) package in stock, surface it to the user.
    product_ids = {line.package.lot.product_id for line in tx.transaction_lines if line.package and line.package.lot}
    in_use_warnings: list[dict] = []
    if product_ids:
        q = (
            db.query(_Package)
            .join(_Lot, _Package.lot_id == _Lot.id)
            .join(_Product, _Lot.product_id == _Product.id)
            .filter(_Lot.product_id.in_(product_ids))
            .filter(_Package.status == _PackageStatus.stock)
            .filter(_Package.units_remaining > 0)
            .filter(_Package.units_remaining < _Product.units_per_package)
        )
        # Only consider in-use for products with a defined stability window
        q = q.filter(_Product.product_stability.isnot(None))
        # Optionally ignore expired
        q = q.filter((_Package.expiration_date.is_(None)) | (_Package.expiration_date >= _date.today()))

        opened_pkgs = q.all()
        for op in opened_pkgs:
            entry = {
                "product_name": op.lot.product.name,
                "barcode": op.barcode,
                "units_remaining": op.units_remaining,
                "units_per_package": op.lot.product.units_per_package,
                "lot_code": op.lot.serial,
                "expiration": op.expiration_date.isoformat() if op.expiration_date else None,
            }
            in_use_warnings.append(entry)

    return templates.TemplateResponse(
        "check_out_pick.html",
        get_base_template_context(
            user,
            request=request,
            checkout_id=checkout_id,
            packages=packages,
            in_use_warnings=in_use_warnings,
        ),
    )


@router.post("/check-out/scan")
def check_out_scan(
    request: Request,
    checkout_id: int = Form(...),
    barcode: str = Form(...),
    product_id: int | None = Form(None),
    units: int | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Scan handler bridges to service-level scan allocation for robust logic.

    On the web side, it returns { ok, message?, reserved_barcode? } to keep existing
    frontend behavior compatible, while supporting units entry for non-expiring products.
    """
    try:
        # Load checkout
        tx = db.query(Transaction).get(checkout_id)
        if not tx:
            return JSONResponse({"ok": False, "message": "Checkout not found"}, status_code=404)

        # Derive product and package from barcode
        from app.models.package import Package as _Package
        pkg = db.query(_Package).filter(_Package.barcode == barcode).one_or_none()
        if not pkg:
            return JSONResponse({"ok": False, "message": "Unknown barcode"}, status_code=400)

        from app.models.product import Product as _Product
        prod = db.query(_Product).get(pkg.lot.product_id)
        if not prod:
            return JSONResponse({"ok": False, "message": "Product not found for package"}, status_code=400)

        # If this product uses expiration dates, scanning should only acknowledge the pre-reserved line
        if getattr(prod, 'allow_expiration', True):
            # Ensure the scanned package is part of this checkout
            found = any((ln.package_id == pkg.id) for ln in tx.transaction_lines)
            if not found:
                return JSONResponse({"ok": False, "message": "This package is not part of the current checkout"}, status_code=400)
            return JSONResponse({"ok": True, "reserved_barcode": barcode})

        # Non-expiring products: perform allocation based on requested units
        pid = product_id or prod.id
        req = CheckoutScanRequest(
            checkout_id=checkout_id,
            product_id=pid,
            barcode=barcode,
            requested_units=(units or 1),
        )
        from app.services.inventory import apply_scan_to_checkout
        result = apply_scan_to_checkout(db, user, req)
        # Return enough info for UI to update progress when using flexible rows
        return JSONResponse({
            "ok": True,
            "reserved_barcode": result.allocated.barcode,
            "lot_serial": pkg.lot.serial if pkg and pkg.lot else None,
            "product_id": result.product_id,
            "allocated_units": result.allocated.units_to_pick,
            "total_units_for_product": result.total_units_for_product,
        })
    except HTTPException as he:
        raise he
    except Exception as e:
        return JSONResponse({"ok": False, "message": str(e)}, status_code=400)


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