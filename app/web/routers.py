from fastapi import APIRouter, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response, RedirectResponse
from fastapi import Cookie
from fastapi.templating import Jinja2Templates
from pathlib import Path
from app.services.auth import login, logout as logout_service
from app.db.sqlite import get_db
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.core.security import verify_token, create_access_token, REFRESH_TOKEN_KEY
from app.db.sqlite import get_db
from app.models.transaction_line import TransactionLine
from app.models.transaction import Transaction
from app.models.package import Package
from app.models.lot import Lot
from app.models.product import Product
from datetime import date, timezone
from zoneinfo import ZoneInfo
from fastapi import Form, HTTPException
from typing import List
from app.models.storage_location import StorageLocation
from app.services.inventory import receive_batch
from app.models.user import User
from app.core.security import get_current_user
from app.services.inventory import prepare_checkout, finalize_checkout
from app.services.inventory import list_user_pending_checkouts, cancel_pending_checkout
from app.schemas.check_out import CheckoutRequest, CheckoutLine, CheckoutConfirmRequest
from app.core.toast import toast_response
from app.services.inventory import list_product_stock
from app.services.product import get_product, update_product, create_product

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")

router = APIRouter()

# Product detail (HTMX) & creation (admin only)
@router.get("/product/{product_id}/detail", response_class=HTMLResponse)
def product_detail(
    request: Request,
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    product = get_product(product_id, db)
    editable = user.role.value == "admin"
    return templates.TemplateResponse(
        "components/product_detail_row.html",
        {
            "request": request,
            "product": product,
            "editable": editable,
            "is_authenticated": True,
        },
    )


@router.api_route("/product/{product_id}/update", methods=["POST", "PUT"])
def product_update(
    request: Request,
    product_id: int,
    name: str = Form(...),
    ref: str = Form(...),
    supplier: str = Form(...),
    units_per_package: int = Form(...),
    reorder_threshold: int = Form(...),
    category_id: int = Form(...),
    uom_id: int = Form(...),
    storage_temp: str = Form(...),
    description: str | None = Form(None),
    email_list: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from app.models.enums import UserRole
    if user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Forbidden")

    from app.schemas.product import ProductUpdate

    update_product(
        product_id,
        data=ProductUpdate(
            name=name,
            category_id=category_id,
            reorder_threshold=reorder_threshold,
            uom_id=uom_id,
            storage_temp=storage_temp,
            description=description,
            email_list=email_list,
        ),
        db=db,
    )

    # Return refreshed detail row (form view) with fields disabled
    product = get_product(product_id, db)
    return templates.TemplateResponse(
        "components/product_detail_row.html",
        {
            "request": request,
            "product": product,
            "editable": False,
            "is_authenticated": True,
        },
    )


@router.get("/product/new", response_class=HTMLResponse)
def product_new_form(
    request: Request,
    user: User = Depends(get_current_user),
):
    from app.models.enums import UserRole
    if user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Forbidden")
    return templates.TemplateResponse("product_new.html", {"request": request, "is_admin": True, "is_authenticated": True})


@router.post("/product/new")
def product_new(
    request: Request,
    name: str = Form(...),
    ref: str = Form(...),
    units_per_package: int = Form(...),
    reorder_threshold: int = Form(...),
    supplier: str = Form(...),
    storage_temp: str = Form(...),
    description: str = Form(...),
    email_list: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from app.models.enums import UserRole
    if user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Forbidden")

    from app.schemas.product import ProductCreate
    from app.models.category import Category
    from app.models.unit_of_measure import UnitOfMeasure

    category = db.query(Category).order_by(Category.id).first()
    uom = db.query(UnitOfMeasure).order_by(UnitOfMeasure.id).first()
    if not category or not uom:
        raise HTTPException(status_code=400, detail="Missing reference data (categories/UOMs)")

    payload = ProductCreate(
        name=name,
        ref=ref,
        units_per_package=units_per_package,
        reorder_threshold=reorder_threshold,
        supplier=supplier,
        category_id=category.id,
        uom_id=uom.id,
        storage_temp=storage_temp,
        description=description,
        email_list=email_list,
    )

    create_product(payload, db)

    return toast_response("Product added successfully!", redirect="/stock")

# home

@router.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    db: Session = Depends(get_db),
    page: int = 1,
    sort: str | None = None,
    user: User = Depends(get_current_user),
):
    """Render dashboard with paginated + sortable transactions table."""

    LIMIT = 25  # rows per page
    page = max(page, 1)
    offset = (page - 1) * LIMIT

    # Sorting
    sort_field = "date"
    sort_dir = "desc"

    if sort:
        # Expected format: "field_dir", e.g. "product_asc"
        try:
            sf, sd = sort.split("_")
            if sf in {"product", "lot", "user", "qty", "date"}:
                sort_field = sf
            if sd in {"asc", "desc"}:
                sort_dir = sd
        except ValueError:
            pass  # ignore malformed values

    # Map field to SQLAlchemy column expression
    col_map = {
        "product": Product.name,
        "lot": Lot.serial,
        "user": Transaction.user_id,  # for now order by id; can join to user names
        "qty": TransactionLine.quantity_change,
        "date": Transaction.created_at,
    }

    order_col = col_map.get(sort_field, Transaction.created_at)
    if sort_dir == "desc":
        order_col = order_col.desc()
    else:
        order_col = order_col.asc()

    # Query transactions with their related data (user and lines → package → lot → product → uom).
    # We purposely eager-load everything so we can aggregate in Python without incurring
    # N + 1 queries.
    from sqlalchemy.orm import joinedload

    q = (
        db.query(Transaction)
        .options(
            joinedload(Transaction.user),
            joinedload(Transaction.transaction_lines)
            .joinedload(TransactionLine.package)
            .joinedload(Package.lot)
            .joinedload(Lot.product)
            .joinedload(Product.uom),
        )
    )

    # Build Python list so that each *transaction* becomes one row.
    # We aggregate the quantity across all its lines and, for display
    # purposes, take the first product/lot. If a transaction spans
    # multiple products/lots we label the field as “Multiple”.
    txs = q.all()

    rows: list[dict] = []
    for tx in txs:
        lines = tx.transaction_lines
        if not lines:
            continue  # should not happen, but guard anyway

        # Aggregate quantity as number of *packages* involved, not unit count
        total_packages = len(lines)

        # Derive representative product / lot (or mark as multiple)
        first_line = lines[0]
        first_product = first_line.package.lot.product
        first_lot = first_line.package.lot

        multi_products = any(l.package.lot.product.id != first_product.id for l in lines)
        multi_lots = any(l.package.lot.id != first_lot.id for l in lines)

        product_name = "Multiple" if multi_products else first_product.name
        lot_code = "Multiple" if multi_lots else first_lot.serial

        # Build line summaries for UI expansion
        line_summaries: list[dict] = []
        for l in lines:
            p = l.package.lot.product
            line_summaries.append(
                {
                    "product_name": p.name,
                    "lot_code": l.package.lot.serial,
                    "package_barcode": l.package.barcode,
                    "units": abs(l.quantity_change),
                    "uom": p.uom.label,
                }
            )
        
        # Convert to London time
        utc_aware = tx.created_at.replace(tzinfo=timezone.utc)
        london_dt = utc_aware.astimezone(ZoneInfo("Europe/London"))

        rows.append(
            {
                "id": tx.id,
                "type": tx.type.value,
                "created_at": london_dt,
                "product": {"name": product_name},
                "lot": {"code": lot_code},
                "user": {
                    "first_name": getattr(tx.user, "first_name", ""),
                    "last_name": getattr(tx.user, "last_name", ""),
                },
                "quantity": total_packages,
                "unit_of_measure": {"symbol": ""},
                "lines": line_summaries,
                "note": tx.note,
            }
        )

    # Sorting (performed in Python since we now have aggregated rows)
    def sort_key(r):
        match sort_field:
            case "product":
                return r["product"]["name"].lower()
            case "lot":
                return r["lot"]["code"].lower()
            case "user":
                return f"{r['user']['first_name']} {r['user']['last_name']}".lower()
            case "qty":
                return r["quantity"]
            case _:
                return r["created_at"]

    rows.sort(key=sort_key, reverse=(sort_dir == "desc"))

    total = len(rows)
    rows = rows[offset : offset + LIMIT]

    data = {
        "transactions": rows,
        "total": total,
        "offset": offset,
        "limit": LIMIT,
    }

    # Pending check-outs for banner display (per-user)
    pending_txs = list_user_pending_checkouts(db, user.id)
    import datetime as _dt
    banners: list[dict] = []
    for tx in pending_txs:
        created_aware = (
            tx.created_at.replace(tzinfo=_dt.timezone.utc)
            if tx.created_at.tzinfo is None
            else tx.created_at
        )
        elapsed = _dt.datetime.now(_dt.timezone.utc) - created_aware
        minutes_left = max(0, 10 - int(elapsed.total_seconds() // 60))
        banners.append(
            {
                "id": tx.id,
                "created_at": created_aware,
                "minutes_left": minutes_left,
            }
        )

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "data": data,
            "sort_field": sort_field,
            "sort_dir": sort_dir,
            "is_admin": user.role.value == "admin",
            "pending_tx": banners,
            "is_authenticated": True,
        },
    )

@router.get("/login", response_class=HTMLResponse)
def login_get(request: Request, access: str = Cookie(None, alias="access_token"), refresh: str = Cookie(None, alias="refresh_token"), db: Session = Depends(get_db)):
    if access:
        try:
            user_id = verify_token(access, "access")
            # Verify user still exists in database
            user = db.get(User, user_id)
            if user:
                return RedirectResponse("/")
        except HTTPException:
            pass

    if refresh:
        try:
            user_id = verify_token(refresh, "refresh")
            # Verify user still exists in database
            user = db.get(User, user_id)
            if user:
                resp = RedirectResponse("/")
                resp.set_cookie("access_token", create_access_token(user_id), httponly=True, path="/")
                return resp
        except HTTPException:
            pass

    # Clear any invalid cookies before showing login page
    response = templates.TemplateResponse("login.html", {"request": request, "is_authenticated": False})
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    
    # If we reached here, any existing tokens are invalid, so clear them
    if access or refresh:
        response.delete_cookie(key="access_token", path="/")
        response.delete_cookie(key=REFRESH_TOKEN_KEY, path="/")
    
    return response

@router.get("/stock", response_class=HTMLResponse)
def stock_page(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    prod_rows = list_product_stock(db)

    return templates.TemplateResponse(
        "stock.html",
        {
            "request": request,
            "products": prod_rows,
            "is_admin": user.role.value == "admin",
            "is_authenticated": True,
        },
    )

@router.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request, user: User = Depends(get_current_user)):
    """Placeholder admin page."""
    from app.models.enums import UserRole
    if user.role != UserRole.admin:
        # Non-admin users get a 403 Forbidden response
        raise HTTPException(status_code=403, detail="Forbidden")

    return templates.TemplateResponse("admin.html", {"request": request, "is_admin": True, "is_authenticated": True}) 

@router.post("/login")
async def login_submit(
    request: Request,
    db: Session = Depends(get_db),
    username: str = Form(...),
    password: str = Form(...)
):
    form_data = OAuth2PasswordRequestForm(
        username=username,
        password=password,
        scope="",
        grant_type="password",
        client_id=None,
        client_secret=None
    )
    
    resp = HTMLResponse(status_code=200)
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"

    try:
        login(
            response=resp,
            form_data=form_data,
            db=db,
        )
    except HTTPException:
        error_resp = HTMLResponse(
            """
            <div class="flex items-center gap-2 p-4 text-sm text-red-800 rounded-lg bg-red-50" role="alert">
                <svg class="flex-shrink-0 w-4 h-4" aria-hidden="true" xmlns="http://www.w3.org/2000/svg" fill="currentColor" viewBox="0 0 20 20">
                    <path d="M10 .5a9.5 9.5 0 1 0 9.5 9.5A9.51 9.51 0 0 0 10 .5ZM9.5 4a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3ZM12 15H8a1 1 0 0 1 0-2h1v-3H8a1 1 0 0 1 0-2h2a1 1 0 0 1 1 1v4h1a1 1 0 0 1 0 2Z"/>
                </svg>
                <span>Invalid email or password</span>
            </div>
            """,
            status_code=401,
        )
        error_resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        error_resp.headers["Pragma"] = "no-cache"
        error_resp.headers["Expires"] = "0"
        return error_resp

    resp.headers["HX-Redirect"] = "/"
    return resp

@router.post("/logout")
def logout(resp: Response):
    """Clear access and refresh tokens."""
    response = RedirectResponse("/login", status_code=303)
    logout_service(response)  # Clear cookies on the redirect response
    return response

@router.get("/logout")
def logout_get():
    """Handle browser navigation to /logout."""
    response = RedirectResponse("/login", status_code=303)
    logout_service(response)  # Clear cookies on the redirect response
    return response
    
# ---------------------------------------------------------------------------
# Check-In page (web)
# ---------------------------------------------------------------------------


# Render the form
@router.get("/check-in", response_class=HTMLResponse)
def check_in_form(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # Pre-fetch product & location lists for datalists (id + name only)
    products = (
        db.query(Product.id, Product.name).order_by(Product.name.asc()).all()
    )
    locations = (
        db.query(StorageLocation.id, StorageLocation.name)
        .order_by(StorageLocation.name.asc())
        .all()
    )

    return templates.TemplateResponse(
        "check_in.html",
        {
            "request": request,
            "products": products,
            "locations": locations,
            "is_admin": user.role.value == "admin",
            "is_authenticated": True,
        },
    )


# Handle submission
@router.post("/check-in/confirm")
def check_in_confirm(
    request: Request,
    product_id: List[int] = Form(...),
    lot_number: List[str] | None = Form(None),
    quantity: List[int] = Form(...),
    storage_location_id: List[int] = Form(...),
    expiration: List[str] | None = Form(None),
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

    from app.schemas.check_in import CheckInBatch, CheckInLine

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
                expiration_date=exp_date,
            )
        )

    batch = CheckInBatch(note=note, lines=lines)

    # Business logic – also prints barcodes
    receive_batch(db, user, batch)

    return toast_response("Check-in successful! Apply barcodes to packages.", redirect="/")

# ---------------------------------------------------------------------------
# Check-Out page (web)
# ---------------------------------------------------------------------------

@router.get("/check-out", response_class=HTMLResponse)
def check_out_form(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # Pre-fetch product list (id + name)
    products = (
        db.query(Product.id, Product.name)
        .order_by(Product.name.asc())
        .all()
    )

    return templates.TemplateResponse(
        "check_out.html",
        {
            "request": request,
            "products": products,
            "is_admin": user.role.value == "admin",
            "is_authenticated": True,
        },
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
        # Return error response with explicit headers and content
        return toast_response(str(e), success=False, status_code=400)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Shape data for the template
    packages = [
        {
            "barcode": pkg.barcode,
            "product_name": pkg.lot.product.name,
            "lot_code": pkg.lot.serial,
            "units": units,
        }
        for pkg, units in picked
    ]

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
        {
            "request": request,
            "checkout_id": checkout_id,
            "packages": packages,
            "is_admin": user.role.value == "admin",
            "is_authenticated": True,
        },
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

# ---------------------------------------------------------------------------
# Cancel a pending checkout
# ---------------------------------------------------------------------------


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
    from fastapi.templating import Jinja2Templates
    templates = Jinja2Templates(directory=BASE_DIR / "templates")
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

@router.get("/product/{product_id}/panel", response_class=HTMLResponse)
def product_panel(
    request: Request,
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    product = get_product(product_id, db)
    editable = user.role.value == "admin"
    from app.models.category import Category
    from app.models.unit_of_measure import UnitOfMeasure
    categories = db.query(Category).order_by(Category.name).all()
    uoms = db.query(UnitOfMeasure).order_by(UnitOfMeasure.label).all()
    return templates.TemplateResponse(
        "components/product_panel.html",
        {
            "request": request,
            "product": product,
            "editable": editable,
            "is_admin": editable,
            "categories": categories,
            "uoms": uoms,
            "is_authenticated": True,
        },
    )


@router.get("/product/{product_id}/lots", response_class=HTMLResponse)
def product_lot_rows(
    request: Request,
    product_id: int,
    db: Session = Depends(get_db),
):
    from app.models.enums import PackageStatus
    product = get_product(product_id, db)
    lots = (
        db.query(Lot)
        .filter(Lot.product_id == product.id)
        .all()
    )
    rows: list[dict] = []
    for lot in lots:
        pkg_count = sum(
            1
            for pkg in lot.packages
            if pkg.status == PackageStatus.stock and pkg.units_remaining > 0
        )
        from datetime import date, timedelta
        # Determine earliest package expiry within this lot
        expiries = [pkg.expiration_date for pkg in lot.packages if pkg.expiration_date]
        earliest_exp = min(expiries) if expiries else None
        if earliest_exp:
            delta = earliest_exp - date.today()
            expiring = 0 < delta.days <= 30
            expired = delta.days <= 0
        else:
            expiring = False
            expired = False
        rows.append(
            {
                "serial": lot.serial,
                "expiry": earliest_exp.isoformat() if earliest_exp else "",
                "packages": pkg_count,
                "units_per_package": product.units_per_package,
                "location": lot.storage_location.name,
                "lot_id": lot.id,
                "expiring": expiring,
                "expired": expired,
            }
        )
    return templates.TemplateResponse(
        "components/lot_rows.html",
        {
            "request": request,
            "rows": rows,
            "is_admin": request.state.user.role == "admin" if hasattr(request.state, "user") else False,
            "is_authenticated": True,
        },
    ) 

# ---------------------------------------------------------------------------
# Check-In – print labels (web)
# ---------------------------------------------------------------------------


@router.post("/check-in/print")
def check_in_print(
    request: Request,
    product_id: List[int] = Form(...),
    lot_number: List[str] | None = Form(None),
    quantity: List[int] = Form(...),
    storage_location_id: List[int] = Form(...),
    expiration: List[str] | None = Form(None),
    note: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Create the batch, generate a multi-page PDF with all labels, and stream it.

    The caller is expected to *print* the returned PDF. The response includes
    an ``X-Batch-Id`` header so the client can reference this batch later if
    needed (e.g. to confirm the user has applied the labels).
    """

    count = len(product_id)
    if not (
        count
        and len(quantity) == count
        and len(storage_location_id) == count
        and (lot_number is None or len(lot_number) == count)
        and (expiration is None or len(expiration) == count)
    ):
        raise HTTPException(status_code=400, detail="Malformed submission – mismatched field lengths")

    # Build Pydantic payload
    from app.schemas.check_in import CheckInBatch, CheckInLine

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
                expiration_date=exp_date,
            )
        )

    batch = CheckInBatch(note=note, lines=lines)

    # Persist + generate labels (packages & barcodes)
    tx = receive_batch(db, user, batch)

    # Build combined PDF for all packages in the transaction
    from app.core.label_pdf import generate_labels_pdf

    packages = [l.package for l in tx.transaction_lines]
    pdf_bytes = generate_labels_pdf(packages)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"X-Batch-Id": str(tx.id)},
    ) 