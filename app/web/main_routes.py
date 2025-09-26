"""Main web pages (dashboard, stock, admin)."""
from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session, joinedload
from datetime import timezone
from zoneinfo import ZoneInfo
import datetime as _dt

from app.db.sqlite import get_db
from app.core.security import get_current_user, require_admin
from app.models.user import User
from app.models.transaction_line import TransactionLine
from app.models.transaction import Transaction
from app.models.package import Package
from app.models.lot import Lot
from app.models.product import Product
from app.models.enums import PackageStatus
from app.models.storage_location import StorageLocation
from app.services.product import get_product
from app.services.transactions import get_transaction as get_transaction_service
from app.services.users import list_users as list_users_service
from app.services.inventory import list_user_pending_checkouts, list_product_stock, list_stock_by_category, get_expiry_counts, get_stability_counts, list_active_stability_items, clear_stability_item
from sqlalchemy import or_
from app.web.utils import templates, get_base_template_context


router = APIRouter()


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
    # multiple products/lots we label the field as "Multiple".
    txs = q.all()

    rows: list[dict] = []
    for tx in txs:
        lines = tx.transaction_lines

        # For dashboard display, quantity should show the number of packages involved
        package_count = len(lines)

        # Derive representative product / lot (or mark as multiple)
        if lines:
            first_line = lines[0]
            first_product = first_line.package.lot.product
            first_lot = first_line.package.lot

            multi_products = any(l.package.lot.product.id != first_product.id for l in lines)
            multi_lots = any(l.package.lot.id != first_lot.id for l in lines)

            product_name = "Multiple" if multi_products else first_product.name
            lot_code = "Multiple" if multi_lots else first_lot.serial
        else:
            # Reverted transactions have no lines; keep them visible with placeholders
            product_name = "-"
            lot_code = "-"

        # Build line summaries for UI expansion
        line_summaries: list[dict] = []
        for l in lines:
            p = l.package.lot.product
            line_summaries.append(
                {
                    "product_name": p.name,
                    "lot_code": l.package.lot.serial,
                    "package_barcode": l.package.barcode,
                    "units": 1 if getattr(p, "packages_only", False) else abs(l.quantity_change),
                    "uom": ("pkg" if getattr(p, "packages_only", False) else p.uom.label),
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
                "quantity": package_count,
                "unit_of_measure": {"symbol": "pkg"},
                "lines": line_summaries,
                "note": tx.note,
                "status": tx.status.value,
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
    for tx in pending_txs:
        created_aware = (
            tx.created_at.replace(tzinfo=_dt.timezone.utc)
            if tx.created_at.tzinfo is None
            else tx.created_at
        )
        elapsed = _dt.datetime.now(_dt.timezone.utc) - created_aware
        minutes_left = max(0, 10 - int(elapsed.total_seconds() // 60))
        tx.minutes_left = minutes_left # Add minutes_left directly to the Transaction object

    return templates.TemplateResponse(
        "index.html",
        get_base_template_context(
            user,
            request=request,
            data=data,
            sort_field=sort_field,
            sort_dir=sort_dir,
            pending=pending_txs, # Pass the raw Transaction objects
        ),
    )


@router.get("/transactions/{transaction_id}/edit-panel", response_class=HTMLResponse)
def transaction_edit_panel(
    request: Request,
    transaction_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Admin-only inline edit panel for a transaction on the dashboard."""
    tx = get_transaction_service(transaction_id, db)
    users = list_users_service(db)
    from app.models.enums import TxType, TransactionStatus

    ctx = get_base_template_context(user, request=request)
    ctx.update({
        "transaction": tx,
        "users": users,
        "tx_types": [t.value for t in TxType],
        "tx_statuses": [s.value for s in TransactionStatus],
    })
    return templates.TemplateResponse("components/transaction_edit_panel.html", ctx)


@router.get("/stock", response_class=HTMLResponse)
def stock_page(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Stock overview page."""
    prod_rows = list_stock_by_category(db)
    stability_items = list_active_stability_items(db)

    return templates.TemplateResponse(
        "stock.html",
        get_base_template_context(
            user,
            request=request,
            products=prod_rows,
            stability_items=stability_items
        ),
    )


@router.get("/banners", response_class=HTMLResponse)
def global_banners(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Return combined banners snippet (pending checkouts + expiry + stability warnings)."""
    pending_txs = list_user_pending_checkouts(db, user.id)
    import datetime as _dt
    for tx in pending_txs:
        created_aware = (
            tx.created_at.replace(tzinfo=_dt.timezone.utc)
            if tx.created_at.tzinfo is None
            else tx.created_at
        )
        elapsed = _dt.datetime.now(_dt.timezone.utc) - created_aware
        minutes_left = max(0, 10 - int(elapsed.total_seconds() // 60))
        tx.minutes_left = minutes_left

    expiry_counts = get_expiry_counts(db, days=7)
    stability_counts = get_stability_counts(db)

    # Respect client-side dismissals to avoid flash of banners before JS hides them
    # Only expiring-soon and non-expired stability banners are suppressible client-side.
    try:
        import time
        ttl_seconds = 8 * 60 * 60
        exp_ts = request.headers.get('X-Dismiss-Expiring-TS')
        stab_ts = request.headers.get('X-Dismiss-Stability-TS')
        now = int(time.time())
        if exp_ts:
            ts = int(exp_ts)
            if now - ts < ttl_seconds:
                # Only hide expiring-soon; never hide expired
                expiry_counts = {"expired": expiry_counts.get("expired", 0), "expiring": 0}
        if stab_ts:
            ts = int(stab_ts)
            if now - ts < ttl_seconds:
                # Only hide stability expiring-today; never hide stability expired
                stability_counts = {"stability_expiring_today": 0, "stability_expired": stability_counts.get("stability_expired", 0)}
    except Exception:
        # best-effort; if headers missing or parse fails, fall back to server truth
        pass

    ctx = get_base_template_context(
        user,
        request=request,
        pending=pending_txs,
        expiry=expiry_counts,
        stability=stability_counts,
    )
    return templates.TemplateResponse("components/banners.html", ctx)





@router.get("/product/{product_id}/lots", response_class=HTMLResponse)
def product_lot_rows(
    request: Request,
    product_id: int,
    db: Session = Depends(get_db),
):
    """Get lot rows for a product."""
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
        today = date.today()
        horizon = today + timedelta(days=7)
        # Determine earliest package expiry within this lot, considering only in-stock, non-empty packages
        expiries = [
            pkg.expiration_date
            for pkg in lot.packages
            if pkg.status == PackageStatus.stock and pkg.units_remaining > 0 and pkg.expiration_date
        ]
        earliest_exp = min(expiries) if expiries else None
        if earliest_exp:
            expired = earliest_exp < today
            expiring = (earliest_exp >= today and earliest_exp <= horizon)
        else:
            expiring = False
            expired = False
        rows.append(
            {
                "serial": lot.serial,
                "expiry": earliest_exp.isoformat() if earliest_exp else "",
                "packages": pkg_count,
                "units_per_package": ("pkg" if getattr(product, "packages_only", False) else product.units_per_package),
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


@router.get("/stock/products/{product_id}/packages", response_class=HTMLResponse)
def stock_product_packages_panel(
    request: Request,
    product_id: int,
    q: str | None = None,
    page: int = 1,
    limit: int = 15,
    db: Session = Depends(get_db),
):
    """Render a collapsible panel under a product row listing individual packages with search + pagination."""
    page = max(1, page)
    limit = max(5, min(limit, 100))
    product = get_product(product_id, db)

    base_q = (
        db.query(Package)
        .join(Package.lot)
        .join(Package.storage_location)
        .options(
            joinedload(Package.lot),
            joinedload(Package.storage_location),
        )
        .filter(Lot.product_id == product.id, Package.status == PackageStatus.stock)
    )

    if q:
        like = f"%{q}%"
        base_q = base_q.filter(
            or_(
                Package.barcode.ilike(like),
                Lot.serial.ilike(like),
                StorageLocation.name.ilike(like),
            )
        )

    total = base_q.count()
    packages = (
        base_q.order_by(Lot.serial, Package.expiration_date, Package.barcode)
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    rows: list[dict] = []
    for pkg in packages:
        # Determine expiry flags for each package (independent of status filtering here)
        exp_str = pkg.expiration_date.isoformat() if pkg.expiration_date else ""
        if pkg.expiration_date:
            from datetime import date
            delta_days = (pkg.expiration_date - date.today()).days
            expired_flag = delta_days < 0
            expiring_flag = 0 <= delta_days <= 7 and not expired_flag
        else:
            expired_flag = False
            expiring_flag = False
        rows.append(
            {
                "id": pkg.id,
                "barcode": pkg.barcode,
                "lot_serial": pkg.lot.serial,
                "expiration": exp_str,
                "location": pkg.storage_location.name,
                "location_id": pkg.storage_location_id,
                "units_remaining": pkg.units_remaining,
                "expired": expired_flag,
                "expiring": expiring_flag,
            }
        )

    return templates.TemplateResponse(
        "components/stock_product_packages_panel.html",
        {
            "request": request,
            "product": product,
            "rows": rows,
            "q": q or "",
            "page": page,
            "limit": limit,
            "total": total,
            "is_admin": getattr(request.state, "user", None) and request.state.user.role == "admin",
        },
    )

@router.put("/stock/packages/{package_id}", response_class=HTMLResponse)
def update_stock_package_row(
    request: Request,
    package_id: int,
    units_remaining: int | None = Form(None),
    storage_location_id: int | None = Form(None),
    db: Session = Depends(get_db),
):
    """Update limited package fields and return a single table row for HTMX swap."""
    pkg: Package | None = db.get(Package, package_id)
    if not pkg:
        return HTMLResponse("Package not found", status_code=404)

    if units_remaining is not None:
        pkg.units_remaining = max(0, units_remaining)
    if storage_location_id is not None:
        pkg.storage_location_id = storage_location_id

    db.commit()
    db.refresh(pkg)

    row = {
        "id": pkg.id,
        "barcode": pkg.barcode,
        "lot_serial": pkg.lot.serial,
        "expiration": pkg.expiration_date.isoformat() if pkg.expiration_date else "",
        "location": pkg.storage_location.name,
        "location_id": pkg.storage_location_id,
        "units_remaining": pkg.units_remaining,
    }

    # Return the swapped row and also trigger a toast with redirect to refresh the page
    resp = templates.TemplateResponse(
        "components/stock_package_row.html",
        {"request": request, "r": row, "is_admin": True},
    )
    import json
    resp.headers["HX-Trigger"] = json.dumps({
        "toast": {"message": "Package updated", "success": True, "redirect": "/stock"}
    })
    return resp


@router.delete("/stock/packages/{package_id}", response_class=HTMLResponse)
def remove_expired_package(
    request: Request,
    package_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Allow any authenticated user to remove (expire) an expired package from stock view.

    Logic: if package has expiration_date in past (or status already expired), mark status=expired and set units_remaining=0.
    Returns an empty response with HX-Trigger to refresh stock page.
    We do not hard-delete to preserve transaction history.
    """
    pkg: Package | None = db.get(Package, package_id)
    if not pkg:
        return HTMLResponse("Not found", status_code=404)
    from datetime import date
    today = date.today()
    # Only allow if truly expired by date or already expired status
    if not (pkg.expiration_date and pkg.expiration_date < today) and pkg.status != PackageStatus.expired:
        return HTMLResponse("Package not expired", status_code=400)
    # Mark expired + zero remaining
    pkg.status = PackageStatus.expired
    pkg.units_remaining = 0
    db.commit()
    import json
    resp = HTMLResponse("")
    # Trigger toast + refresh entire /stock page so product counts update
    resp.headers["HX-Trigger"] = json.dumps({
        "toast": {"message": f"Package {pkg.barcode} removed", "success": True},
        "refresh-banners": True
    })
    return resp


@router.post("/stock/stability/{line_id}/clear", response_class=HTMLResponse)
def clear_stability_line(
    request: Request,
    line_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Mark a stability-tracked withdrawal as cleared from circulation."""
    try:
        clear_stability_item(db, line_id)
        import json
        resp = HTMLResponse("")
        resp.headers["HX-Trigger"] = json.dumps({
            "toast": {"message": "Item cleared", "success": True, "redirect": "/stock#in-use"},
            "refresh-banners": True
        })
        return resp
    except Exception as e:
        return HTMLResponse(str(e), status_code=400)