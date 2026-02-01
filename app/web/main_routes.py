"""Main web pages (dashboard, stock, admin)."""
from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import HTMLResponse, StreamingResponse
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
from app.services.inventory import list_user_pending_checkouts, list_product_stock, list_stock_by_category, get_dashboard_expiry_alerts
from sqlalchemy import or_
from app.web.utils import templates, get_base_template_context

# Initialize router before using it in any decorators
router = APIRouter()

@router.put("/stock/stability/clear", response_class=HTMLResponse)
def clear_stability_entry(
    request: Request,
    product_id: int | None = Form(None),
    lot_serial: str | None = Form(None),
    package_id: int | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Clear all active stability lines for a given product+lot pair.

    This sets stability_cleared_at on contributing TransactionLines. It does not change stock.
    To remove the package from stock, use the standard dispose flow from the packages panel.
    """
    # Determine scope: either specific package_id, or product+lot
    lines = []
    from app.models.enums import TxType, TransactionStatus
    if package_id:
        q = (
            db.query(TransactionLine)
            .join(Transaction, TransactionLine.transaction_id == Transaction.id)
            .filter(TransactionLine.package_id == package_id)
            .filter(Transaction.type == TxType.check_out)
            .filter(Transaction.status == TransactionStatus.completed)
            .filter(TransactionLine.stability_cleared_at.is_(None))
        )
        lines = q.all()
    else:
        # Resolve lot by product + serial
        if product_id is None or not lot_serial:
            return HTMLResponse("Missing identifiers", status_code=400)
        lot = db.query(Lot).filter(Lot.product_id == product_id, Lot.serial == lot_serial).first()
        if not lot:
            return HTMLResponse("Lot not found", status_code=404)
        q = (
            db.query(TransactionLine)
            .join(Transaction, TransactionLine.transaction_id == Transaction.id)
            .join(Package, TransactionLine.package_id == Package.id)
            .filter(Package.lot_id == lot.id)
            .filter(Transaction.type == TxType.check_out)
            .filter(Transaction.status == TransactionStatus.completed)
            .filter(TransactionLine.stability_cleared_at.is_(None))
        )
        lines = q.all()
    if not lines:
        # Nothing to clear; return empty with a gentle toast
        import json
        resp = HTMLResponse("")
        resp.headers["HX-Trigger"] = json.dumps({
            "toast": {"message": "No active stability entries found", "success": False}
        })
        return resp
    from datetime import timezone as _tz
    now = _dt.datetime.now(_tz.utc)
    for ln in lines:
        ln.stability_cleared_at = now
        db.add(ln)
    # Also dispose associated packages from stock (treat like empty)
    pkg_ids = list({ln.package_id for ln in lines})
    if pkg_ids:
        pkgs = db.query(Package).filter(Package.id.in_(pkg_ids)).all()
        from datetime import datetime, timezone as _tz
        for pkg in pkgs:
            if pkg.status != PackageStatus.stock:
                continue
            prod = pkg.lot.product if pkg.lot else None
            is_packages_only = getattr(prod, "packages_only", False) if prod else False
            # Dispose only if the product is packages-only or the package has no remaining units
            if is_packages_only or pkg.units_remaining == 0:
                pkg.units_remaining = 0
                pkg.status = PackageStatus.expired
                pkg.reserved_by_id = None
                pkg.reserved_at = None
                pkg.last_modified_at = datetime.now(_tz.utc)
                pkg.last_modified_by_tx_id = None
                pkg.last_modified_reason = "stability clearing: disposed package"
                db.add(pkg)
    db.commit()

    # Remove the row and show a toast
    import json
    resp = HTMLResponse("")
    resp.headers["HX-Trigger"] = json.dumps({
        "toast": {"message": "Item cleared", "success": True}
    })
    return resp


@router.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    db: Session = Depends(get_db),
    page: int = 1,
    sort: str | None = None,
    user: User = Depends(get_current_user),
    # Filter parameters
    product_filter: str | None = None,
    department_filter: str | None = None,
    lot_filter: str | None = None,
    user_filter: str | None = None,
    type_filter: str | None = None,
    status_filter: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
):
    """Render dashboard with paginated + sortable + filterable transactions table."""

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
            if sf in {"product", "lot", "user", "qty", "date", "department"}:
                sort_field = sf
            if sd in {"asc", "desc"}:
                sort_dir = sd
        except ValueError:
            pass  # ignore malformed values

    # Map field to SQLAlchemy column expression
    # Note: product, lot, and department are sorted in Python after aggregation
    col_map = {
        "user": Transaction.user_id,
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
            # Eager-load product -> uom
            joinedload(Transaction.transaction_lines)
            .joinedload(TransactionLine.package)
            .joinedload(Package.lot)
            .joinedload(Lot.product)
            .joinedload(Product.uom),
            # Eager-load product -> department (separate branch from product)
            joinedload(Transaction.transaction_lines)
            .joinedload(TransactionLine.package)
            .joinedload(Package.lot)
            .joinedload(Lot.product)
            .joinedload(Product.department),
        )
    )

    # Apply filters at database level where possible
    if user_filter:
        q = q.filter(Transaction.user_id == int(user_filter))
    if type_filter:
        from app.models.enums import TxType
        q = q.filter(Transaction.type == TxType(type_filter))
    if status_filter:
        from app.models.enums import TransactionStatus
        q = q.filter(Transaction.status == TransactionStatus(status_filter))
    if start_date:
        from datetime import datetime
        start_dt = datetime.fromisoformat(start_date + "T00:00:00")
        q = q.filter(Transaction.created_at >= start_dt)
    if end_date:
        from datetime import datetime
        end_dt = datetime.fromisoformat(end_date + "T23:59:59")
        q = q.filter(Transaction.created_at <= end_dt)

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

        # Department name (safe fallback)
        dept_name = "-"
        dept_id = None
        if lines:
            try:
                dept_obj = first_product.department
                dept_name = getattr(dept_obj, "name", "-") if dept_obj else "-"
                dept_id = getattr(dept_obj, "id", None) if dept_obj else None
            except Exception:
                dept_name = "-"

        rows.append(
            {
                "id": tx.id,
                "type": tx.type.value,
                "created_at": london_dt,
                "product": {"name": product_name, "department": {"name": dept_name, "id": dept_id}},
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

    # Apply Python-based filters for product, department, and lot
    filtered_rows = []
    for r in rows:
        # Product filter
        if product_filter:
            # Check aggregated product name
            if product_filter.lower() in r["product"]["name"].lower():
                pass  # Found in aggregated field
            else:
                # For "Multiple" product transactions, check individual lines
                found_in_lines = any(
                    product_filter.lower() in line["product_name"].lower()
                    for line in r.get("lines", [])
                )
                if not found_in_lines:
                    continue
        
        # Department filter (match by department ID from dropdown)
        if department_filter:
            dept_id = r["product"]["department"].get("id")
            # Skip if department doesn't match
            if dept_id is None or str(dept_id) != department_filter:
                continue
        
        # Lot filter - check both aggregated lot and individual lines
        if lot_filter:
            # Check aggregated lot field
            if lot_filter.lower() in r["lot"]["code"].lower():
                pass  # Found in aggregated field
            else:
                # For "Multiple" lot transactions, check individual lines
                found_in_lines = any(
                    lot_filter.lower() in line["lot_code"].lower()
                    for line in r.get("lines", [])
                )
                if not found_in_lines:
                    continue
        
        filtered_rows.append(r)
    rows = filtered_rows

    # Sorting (performed in Python since we now have aggregated rows)
    def sort_key(r):
        match sort_field:
            case "product":
                return r["product"]["name"].lower()
            case "department":
                return r["product"]["department"]["name"].lower()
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

    # Get all unique values for filter dropdowns
    from app.services.users import list_users as list_users_service
    from app.services.departments import list_departments as list_departments_service
    from app.models.enums import TxType, TransactionStatus
    
    all_users = list_users_service(db)
    all_departments = list_departments_service(db)
    
    ctx = get_base_template_context(
        user,
        request=request,
        data=data,
        sort_field=sort_field,
        sort_dir=sort_dir,
        # Filter options for dropdowns
        all_users=all_users,
        all_departments=all_departments,
        tx_types=[t.value for t in TxType],
        tx_statuses=[s.value for s in TransactionStatus],
        # Current filter values
        product_filter=product_filter or "",
        department_filter=department_filter or "",
        lot_filter=lot_filter or "",
        user_filter=user_filter or "",
        type_filter=type_filter or "",
        status_filter=status_filter or "",
        start_date=start_date or "",
        end_date=end_date or "",
    )

    return templates.TemplateResponse(
        "index.html",
        ctx,
    )


@router.post("/dismiss/expiring-banner", response_class=HTMLResponse)
def dismiss_expiring_banner(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Dismiss the expiring-soon banner for the rest of the current local (London) day.

    Returns empty body with a Set-Cookie header.
    """
    now_london = _dt.datetime.now(ZoneInfo("Europe/London"))
    today_str = now_london.date().isoformat()
    resp = HTMLResponse("")
    # Cookie scoped to path /, expires at start of next day 09:00 check (set 24h max-age is acceptable)
    # Safer: expire at midnight London
    tomorrow = now_london.replace(hour=0, minute=0, second=0, microsecond=0) + _dt.timedelta(days=1)
    max_age = int((tomorrow - now_london).total_seconds())
    resp.set_cookie(
        key="expiring_banner_dismissed",
        value=today_str,
        max_age=max_age,
        path="/",
        httponly=False,
        samesite="lax",
    )
    return resp


@router.get("/api/notifications")
def get_notifications(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get all current notifications for the user.
    
    Returns JSON with notification data:
    - priority: 'critical' (red), 'warning' (yellow), or 'none'
    - notifications: list of notification objects with type, message, count, link
    """
    from fastapi.responses import JSONResponse
    
    # Get expiry alerts
    alerts = get_dashboard_expiry_alerts(db)
    
    # Get pending checkouts for this user
    pending_txs = list_user_pending_checkouts(db, user.id)
    for tx in pending_txs:
        created_aware = (
            tx.created_at.replace(tzinfo=_dt.timezone.utc)
            if tx.created_at.tzinfo is None
            else tx.created_at
        )
        elapsed = _dt.datetime.now(_dt.timezone.utc) - created_aware
        minutes_left = max(0, 10 - int(elapsed.total_seconds() // 60))
        tx.minutes_left = minutes_left
    
    notifications = []
    has_critical = False
    has_warning = False
    
    # Critical: Expired stock
    expired_total = (alerts.get("expired_stock_count", 0) or 0) + (alerts.get("expired_stability_count", 0) or 0)
    if expired_total > 0:
        has_critical = True
        expired_stock = alerts.get("expired_stock_count", 0) or 0
        expired_stability = alerts.get("expired_stability_count", 0) or 0
        
        msg_parts = []
        if expired_stock > 0:
            msg_parts.append(f"{expired_stock} expired package{'s' if expired_stock != 1 else ''} in stock")
        if expired_stability > 0:
            msg_parts.append(f"{expired_stability} expired in-use stability item{'s' if expired_stability != 1 else ''}")
        
        notifications.append({
            "type": "critical",
            "title": "Expired Items",
            "message": " and ".join(msg_parts),
            "count": expired_total,
            "link": "/stock?filter=expired"
        })
    
    # Warning: Low stock (at or below reorder threshold)
    from app.models.product import Product
    from app.services.inventory import get_stock_level_for_product
    
    low_stock_products = []
    products = db.query(Product).filter(Product.reorder_threshold > 0).all()
    for product in products:
        stock_level = get_stock_level_for_product(product, db)
        if stock_level <= product.reorder_threshold:
            low_stock_products.append(product.name)
    
    if low_stock_products:
        has_warning = True
        count = len(low_stock_products)
        # Show up to 3 product names
        product_list = ", ".join(low_stock_products[:3])
        if count > 3:
            product_list += f" and {count - 3} more"
        
        notifications.append({
            "type": "warning",
            "title": "Low Stock",
            "message": f"{count} product{'s' if count != 1 else ''} at or below reorder threshold: {product_list}",
            "count": count,
            "link": "/stock?filter=low"
        })
    
    # Warning: Expiring soon (next 7 days)
    expiring_count = alerts.get("expiring_stock_count", 0) or 0
    if expiring_count > 0:
        has_warning = True
        notifications.append({
            "type": "warning",
            "title": "Expiring Soon",
            "message": f"{expiring_count} package{'s' if expiring_count != 1 else ''} expiring in next 7 days",
            "count": expiring_count,
            "link": "/stock?filter=expiring"
        })
    
    # Warning: Pending checkouts
    if pending_txs:
        has_warning = True
        for tx in pending_txs:
            # Get product names from transaction lines
            product_names = []
            for line in tx.transaction_lines:
                if line.package and line.package.lot and line.package.lot.product:
                    product_names.append(line.package.lot.product.name)
            
            # Show up to 3 products
            product_list = ", ".join(product_names[:3])
            if len(product_names) > 3:
                product_list += f" and {len(product_names) - 3} more"
            
            notifications.append({
                "type": "warning",
                "title": "Pending Checkout",
                "message": f"{product_list} expires in {tx.minutes_left} minute{'s' if tx.minutes_left != 1 else ''}",
                "count": len(tx.transaction_lines),
                "link": f"/check-out/pick?checkout_id={tx.id}",
                "action_text": "Resume",
                "cancel_link": f"/check-out/cancel?checkout_id={tx.id}"
            })
    
    # Determine overall priority
    priority = "critical" if has_critical else ("warning" if has_warning else "none")
    
    return JSONResponse({
        "priority": priority,
        "notifications": notifications,
        "total_count": len(notifications)
    })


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

    # In-use / Stability: list per-package entries from completed checkouts for products with stability
    from datetime import date as _date, timedelta as _timedelta
    from sqlalchemy import func
    from app.models.enums import TxType, TransactionStatus
    # For each completed checkout line, compute stability expiry = min(package expiry, checkout + product_stability)
    # and sum units per package until cleared.
    lines_q = (
        db.query(TransactionLine, Transaction, Package, Lot, Product)
        .join(Transaction, TransactionLine.transaction_id == Transaction.id)
        .join(Package, TransactionLine.package_id == Package.id)
        .join(Lot, Package.lot_id == Lot.id)
        .join(Product, Lot.product_id == Product.id)
        .filter(Transaction.type == TxType.check_out)
        .filter(Transaction.status == TransactionStatus.completed)
        .filter(Product.product_stability.isnot(None))
        .filter(TransactionLine.stability_cleared_at.is_(None))
    )

    # Group by package for display
    grouped: dict[int, dict] = {}
    today = _date.today()
    for line, tx, pkg, lot, prod in lines_q.all():
        # Determine units taken from this line
        units_taken = 1 if getattr(prod, "packages_only", False) else abs(line.quantity_change)
        # Stability expires on min(package expiry, checkout_date + product_stability)
        start_date = tx.created_at.date() if hasattr(tx.created_at, 'date') else today
        stability_expires = start_date + _timedelta(days=prod.product_stability or 0)
        if pkg.expiration_date is not None:
            stability_expires = min(stability_expires, pkg.expiration_date)

        key = pkg.id
        entry = grouped.get(key)
        if not entry:
            entry = {
                "package_id": pkg.id,
                "product_name": prod.name,
                "lot_code": lot.serial,
                "barcode": pkg.barcode,
                "units_in_use": 0,
                "stability_expiry": stability_expires,
                "package_expiry": pkg.expiration_date,
                "location": pkg.storage_location.name if pkg.storage_location else "",
            }
            grouped[key] = entry
        else:
            # keep the earliest stability expiry across contributing lines
            entry["stability_expiry"] = min(entry["stability_expiry"], stability_expires)
        entry["units_in_use"] += units_taken

    # Build rows with status chips
    in_use_packages: list[dict] = []
    for entry in grouped.values():
        exp_date = entry["stability_expiry"]
        days_left = (exp_date - today).days if exp_date else 9999
        if exp_date and days_left < 0:
            status = "Expired"
        elif exp_date and days_left <= 30:
            status = "Expiring soon"
        else:
            status = "In use"
        in_use_packages.append({
            "package_id": entry["package_id"],
            "product_name": entry["product_name"],
            "barcode": entry["barcode"],
            "lot_code": entry["lot_code"],
            "units_in_use": entry["units_in_use"],
            "stability_expiry": entry["stability_expiry"].isoformat() if entry["stability_expiry"] else "",
            "package_expiry": entry["package_expiry"].isoformat() if entry["package_expiry"] else "",
            "status": status,
        })

    return templates.TemplateResponse(
        "stock.html",
        get_base_template_context(
            user,
            request=request,
            products=prod_rows,
            in_use_packages=in_use_packages,
        ),
    )


@router.get("/stock/export.csv")
def export_stock_csv(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    filter: str | None = None,
):
    """Export stock as CSV with one row per package.

    Columns: product, lot, package, expiry, location, expiry_status, units_remaining
    Filters: all | low | expiring | expired (matching stock page semantics)
    """
    from io import StringIO
    import csv
    from datetime import date as _date
    from sqlalchemy.orm import joinedload
    from sqlalchemy import func
    from app.models.product import Product
    from app.models.lot import Lot
    from app.models.package import Package
    from app.models.enums import PackageStatus

    mode = (filter or "all").lower()
    today = _date.today()

    # Precompute low-stock products (unopened <= reorder_threshold)
    low_product_ids: set[int] = set()
    if mode == "low":
        unopened_counts = (
            db.query(Product.id, Product.reorder_threshold, func.count(Package.id))
            .join(Lot, Lot.product_id == Product.id)
            .join(Package, Package.lot_id == Lot.id)
            .filter(
                Package.status == PackageStatus.stock,
                Package.reserved_by_id.is_(None),
                Package.units_remaining == Product.units_per_package,
            )
            .group_by(Product.id, Product.reorder_threshold)
            .all()
        )
        for pid, threshold, count in unopened_counts:
            if count <= (threshold or 0):
                low_product_ids.add(pid)

    # Base packages query (status=stock, non-empty) with eager loads
    packages = (
        db.query(Package)
        .join(Package.lot)
        .join(Lot.product)
        .options(
            joinedload(Package.lot).joinedload(Lot.product),
            joinedload(Package.storage_location),
        )
        .filter(Package.status == PackageStatus.stock)
        .filter(Package.units_remaining > 0)
        .order_by(Lot.product_id, Lot.serial, Package.seq)
        .all()
    )

    # Build rows applying filter semantics
    def expiry_status_for(date_val):
        if not date_val:
            return ""
        if date_val <= today:
            return "Expired"
        delta = (date_val - today).days
        return "Expiring soon" if 0 < delta <= 30 else ""

    rows: list[list[str]] = []
    for p in packages:
        prod = p.lot.product
        status = expiry_status_for(p.expiration_date)

        # Apply filters
        include = True
        if mode == "expiring":
            include = status == "Expiring soon"
        elif mode == "expired":
            include = status == "Expired"
        elif mode == "low":
            include = prod.id in low_product_ids
        # 'all' includes all stock packages
        if not include:
            continue

        # Prevent Excel from auto-converting lot/package like "53-01-02" into dates by prefixing a single quote
        const_lot = (p.lot.serial or "")
        const_pkg = (p.barcode or "")
        lot_text = ("'" + const_lot) if const_lot else ""
        pkg_text = ("'" + const_pkg) if const_pkg else ""

        rows.append([
            prod.name,
            lot_text,
            pkg_text,
            p.expiration_date.isoformat() if p.expiration_date else "",
            (p.storage_location.name if p.storage_location else ""),
            status,
            str(p.units_remaining),
        ])

    # Prepare CSV
    headers = [
        "product",
        "lot",
        "package",
        "expiry",
        "location",
        "expiry_status",
        "units_remaining",
    ]
    buf = StringIO()
    w = csv.writer(buf)
    w.writerow(headers)
    for r in rows:
        w.writerow(r)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=stock_export.csv",
        },
    )


@router.get("/stock/export.xlsx")
def export_stock_xlsx(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    filter: str | None = None,
):
    """Export stock as a native Excel file with correct cell types.

    Columns: product, lot, package, expiry (date), location, expiry_status, units_remaining (number)
    Filters: all | low | expiring | expired (matching stock page semantics)
    """
    from io import BytesIO
    from datetime import date as _date
    from sqlalchemy.orm import joinedload
    from sqlalchemy import func
    from openpyxl import Workbook
    from openpyxl.styles import NamedStyle, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.worksheet import Worksheet
    from app.models.product import Product
    from app.models.lot import Lot
    from app.models.package import Package
    from app.models.enums import PackageStatus

    mode = (filter or "all").lower()
    today = _date.today()

    # Precompute low-stock product IDs
    low_product_ids: set[int] = set()
    if mode == "low":
        unopened_counts = (
            db.query(Product.id, Product.reorder_threshold, func.count(Package.id))
            .join(Lot, Lot.product_id == Product.id)
            .join(Package, Package.lot_id == Lot.id)
            .filter(
                Package.status == PackageStatus.stock,
                Package.reserved_by_id.is_(None),
                Package.units_remaining == Product.units_per_package,
            )
            .group_by(Product.id, Product.reorder_threshold)
            .all()
        )
        for pid, threshold, count in unopened_counts:
            if count <= (threshold or 0):
                low_product_ids.add(pid)

    # Query packages in stock (non-empty)
    packages = (
        db.query(Package)
        .join(Package.lot)
        .join(Lot.product)
        .options(
            joinedload(Package.lot).joinedload(Lot.product),
            joinedload(Package.storage_location),
        )
        .filter(Package.status == PackageStatus.stock)
        .filter(Package.units_remaining > 0)
        .order_by(Lot.product_id, Lot.serial, Package.seq)
        .all()
    )

    def expiry_status_for(date_val):
        if not date_val:
            return ""
        if date_val <= today:
            return "Expired"
        delta = (date_val - today).days
        return "Expiring soon" if 0 < delta <= 30 else ""

    # Build workbook
    wb = Workbook()
    ws: Worksheet = wb.active
    ws.title = "Stock"

    headers = [
        "product",
        "lot",
        "package",
        "expiry",
        "location",
        "expiry_status",
        "units_remaining",
    ]
    ws.append(headers)

    # Styles
    header = NamedStyle(name="header")
    header.font = Font(bold=True)
    try:
        wb.add_named_style(header)
    except ValueError:
        pass
    for c in range(1, len(headers) + 1):
        ws.cell(row=1, column=c).style = header

    # Data rows
    for p in packages:
        prod = p.lot.product
        status = expiry_status_for(p.expiration_date)
        include = True
        if mode == "expiring":
            include = status == "Expiring soon"
        elif mode == "expired":
            include = status == "Expired"
        elif mode == "low":
            include = prod.id in low_product_ids
        if not include:
            continue

        ws.append([
            prod.name,
            p.lot.serial,
            p.barcode,
            p.expiration_date,  # Excel date type
            (p.storage_location.name if p.storage_location else ""),
            status,
            int(p.units_remaining),
        ])

    # Column widths
    widths = [24, 14, 18, 12, 18, 14, 16]
    for idx, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = w

    # Visual hint for expired/expiring via fill (optional, lightweight)
    for r in range(2, ws.max_row + 1):
        status = ws.cell(row=r, column=6).value
        if status == "Expired":
            ws.cell(row=r, column=6).fill = PatternFill("solid", fgColor="FECACA")  # red-200
        elif status == "Expiring soon":
            ws.cell(row=r, column=6).fill = PatternFill("solid", fgColor="FEF3C7")  # amber-100

    out = BytesIO()
    wb.save(out)
    out.seek(0)

    return StreamingResponse(
        out,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": "attachment; filename=stock_export.xlsx",
        },
    )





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
                "units_per_package": ("pkg" if getattr(product, "packages_only", False) else product.units_per_package),
                "location": lot.storage_location.name,
                "lot_id": lot.id,
                "expired": expired,
                "expiring": expiring,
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

    # Compute active stability package IDs for this product (uncleared completed checkouts)
    from app.models.enums import TxType, TransactionStatus
    active_pkg_ids: list[int] = [
        pid
        for (pid,) in (
            db.query(TransactionLine.package_id)
            .join(Transaction, TransactionLine.transaction_id == Transaction.id)
            .join(Package, TransactionLine.package_id == Package.id)
            .join(Lot, Package.lot_id == Lot.id)
            .filter(Lot.product_id == product.id)
            .filter(Transaction.type == TxType.check_out)
            .filter(Transaction.status == TransactionStatus.completed)
            .filter(TransactionLine.stability_cleared_at.is_(None))
            .distinct()
            .all()
        )
    ]

    # Base packages query: include non-empty stock OR zero-unit packages with active stability
    base_q = (
        db.query(Package)
        .join(Package.lot)
        .join(Package.storage_location)
        .options(
            joinedload(Package.lot),
            joinedload(Package.storage_location),
        )
        .filter(Lot.product_id == product.id)
        .filter(Package.status == PackageStatus.stock)
        .filter(
            (Package.units_remaining > 0) | (Package.id.in_(active_pkg_ids) if active_pkg_ids else False)
        )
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

    # Precomputed active set retained for potential internal logic (no chip shown in UI)
    active_pkg_ids_set: set[int] = set(active_pkg_ids)

    rows: list[dict] = []
    from datetime import date as _date
    for pkg in packages:
    # Previously used to mark a package row as "In use"; removed from UI to avoid confusion
        # Compute expiry flags for coloring
        exp_date = pkg.expiration_date
        is_expired = False
        is_expiring = False
        if exp_date:
            if exp_date <= _date.today():
                is_expired = True
            else:
                delta = exp_date - _date.today()
                is_expiring = 0 < delta.days <= 30
        rows.append(
            {
                "id": pkg.id,
                "barcode": pkg.barcode,
                "lot_serial": pkg.lot.serial,
                "expiration": pkg.expiration_date.isoformat() if pkg.expiration_date else "",
                "location": pkg.storage_location.name,
                "location_id": pkg.storage_location_id,
                "units_remaining": pkg.units_remaining,
                # 'in_use' omitted from row; display handled in stability section only
                "expired": is_expired,
                "expiring": is_expiring,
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

    from datetime import datetime, timezone as _tz
    changes = []
    if units_remaining is not None:
        old_units = pkg.units_remaining
        pkg.units_remaining = max(0, units_remaining)
        changes.append(f"units {old_units}->{units_remaining}")
    if storage_location_id is not None:
        pkg.storage_location_id = storage_location_id
        changes.append(f"location changed")
    
    if changes:
        pkg.last_modified_at = datetime.now(_tz.utc)
        pkg.last_modified_by_tx_id = None
        pkg.last_modified_reason = f"manual update: {', '.join(changes)}"

    db.commit()
    db.refresh(pkg)

    # If units hit zero, remove from the UI (no longer in stock listing)
    if pkg.units_remaining == 0 or pkg.status != PackageStatus.stock:
        import json
        resp = HTMLResponse("")
        resp.headers["HX-Trigger"] = json.dumps({
            "toast": {"message": "Package updated", "success": True},
            "refresh-stock-panels": True
        })
        return resp

    row = {
        "id": pkg.id,
        "barcode": pkg.barcode,
        "lot_serial": pkg.lot.serial,
        "expiration": pkg.expiration_date.isoformat() if pkg.expiration_date else "",
        "location": pkg.storage_location.name,
        "location_id": pkg.storage_location_id,
        "units_remaining": pkg.units_remaining,
        "in_use": (
            (not getattr(pkg.lot.product, "packages_only", False))
            and (getattr(pkg.lot.product, "product_stability", None) is not None)
            and (0 < pkg.units_remaining < pkg.lot.product.units_per_package)
        ),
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


@router.put("/stock/packages/{package_id}/dispose", response_class=HTMLResponse)
def dispose_package(
    request: Request,
    package_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Dispose of a package from stock: set units to 0 and mark as expired.

    This endpoint is idempotent and intended for removing expired items from the stock view.
    """
    pkg: Package | None = db.get(Package, package_id)
    if not pkg:
        return HTMLResponse("Package not found", status_code=404)

    # Only allow disposing packages that are currently in stock
    if pkg.status != PackageStatus.stock:
        return HTMLResponse("Package not in stock", status_code=400)

    # Set units to 0 and mark as expired (disposed)
    from datetime import datetime, timezone as _tz
    pkg.units_remaining = 0
    pkg.status = PackageStatus.expired
    pkg.reserved_by_id = None
    pkg.reserved_at = None
    pkg.last_modified_at = datetime.now(_tz.utc)
    pkg.last_modified_by_tx_id = None
    pkg.last_modified_reason = "manual disposal: removed from stock"
    db.commit()

    # Return empty content to remove the row and trigger refresh
    import json
    resp = HTMLResponse("")
    resp.headers["HX-Trigger"] = json.dumps({
        "toast": {"message": "Package removed from stock", "success": True},
        "refresh-stock-panels": True
    })
    return resp


# removed stability removal endpoint; we use /stock/packages/{id}/dispose instead