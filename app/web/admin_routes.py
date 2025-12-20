"""Admin web interface routes."""
from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.responses import StreamingResponse
from reportlab.lib import units
from sqlalchemy.orm import Session
from typing import Optional

from app.db.sqlite import get_db
from app.core.security import get_current_user, require_admin
from app.core.toast import toast_response
from app.models.user import User
from app.models.enums import UserRole
from app.models.category import Category
from app.models.department import Department
from app.models.storage_location import StorageLocation
from app.models.unit_of_measure import UnitOfMeasure
from app.web.utils import templates, get_base_template_context
from app.services.users import (
    list_users as list_users_service,
    create_user as create_user_service,
    update_user as update_user_service,
    delete_user as delete_user_service,
    get_user_by_id as get_user_by_id_service,
)
from app.services.categories import (
    list_categories as list_categories_service,
    create_category as create_category_service,
    update_category as update_category_service,
    delete_category as delete_category_service,
    get_category_by_id as get_category_by_id_service,
)
from app.services.storage_locations import (
    list_locations as list_locations_service,
    create_location as create_location_service,
    update_location as update_location_service,
    delete_location as delete_location_service,
    get_location_by_id as get_location_by_id_service,
)
from app.services.uom import (
    list_uoms as list_uoms_service,
    create_uom as create_uom_service,
    update_uom as update_uom_service,
    delete_uom as delete_uom_service,
    get_uom_by_id as get_uom_by_id_service,
)
from app.services.product import (
    list_products as list_products_service,
    create_product as create_product_service,
    update_product as update_product_service,
    delete_product as delete_product_service,
    get_product as get_product_service,
)
from app.services.transactions import (
    list_transactions as list_transactions_service,
    get_transaction as get_transaction_service,
    update_transaction as update_transaction_service,
    delete_transaction as delete_transaction_service,
    revert_transaction as revert_transaction_service,
)
from app.services.packages import (
    list_packages as list_packages_service,
    create_package as create_package_service,
    update_package as update_package_service,
    delete_package as delete_package_service,
)
from app.services.departments import (
    list_departments as list_departments_service,
    create_department as create_department_service,
    update_department as update_department_service,
    delete_department as delete_department_service,
    get_department_by_id as get_department_by_id_service,
)
from app.schemas.transaction import TransactionUpdate
from app.schemas.package import PackageCreate, PackageUpdate
from app.models.enums import TxType, TransactionStatus, PackageStatus
from app.models.package import Package
from app.schemas.user import UserCreate
from app.schemas.category import CategoryCreate, CategoryUpdate
from app.schemas.department import DepartmentRead
from app.schemas.department import DepartmentCreate, DepartmentUpdate
from app.schemas.department import DepartmentCreate, DepartmentUpdate
from app.schemas.storage_location import StorageLocationCreate, StorageLocationUpdate
from app.schemas.unit_of_measure import UnitOfMeasureCreate, UnitOfMeasureUpdate
from app.schemas.product import ProductCreate, ProductUpdate

router = APIRouter()


# ==================== MAIN ADMIN PAGE ====================

@router.get("/admin", response_class=HTMLResponse)
def admin_page(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Admin dashboard with all CRUD operations."""
    # Fetch all data for the admin panel
    users = list_users_service(db)
    products = list_products_service(db=db)
    categories = list_categories_service(db)
    from app.services.departments import list_departments as list_departments_service
    departments = list_departments_service(db)
    locations = list_locations_service(db=db)
    uoms = list_uoms_service(db=db)
    # Packages for admin tab
    packages = list_packages_service(db=db)
    # Simple user lookup to display names next to user_id
    user_lookup: dict[int, str] = {}
    for u in users:
        full = f"{u.first_name} {u.last_name}".strip()
        user_lookup[u.id] = full if full else u.email
    
    context = get_base_template_context(user, request=request)
    context.update({
        "users": users,
        "products": products,
        "categories": categories,
        "departments": departments,
        "locations": locations,
        "uoms": uoms,
        "packages": packages,
        "user_lookup": user_lookup,
        "user_roles": [role.value for role in UserRole],
    })
    
    return templates.TemplateResponse("admin.html", context)


# ==================== CSV EXPORT HELPERS ====================

def _csv_response(filename: str, headers: list[str], rows: list[list[str]]):
    import csv
    from io import StringIO

    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=\"{filename}\"",
        },
    )


@router.get("/admin/export/users.csv")
def export_users_csv(
    db: Session = Depends(get_db), 
    user: User = Depends(get_current_user), 
    _: None = Depends(require_admin),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    from datetime import datetime
    users = list_users_service(db)
    
    # Filter by date range if provided
    if start_date or end_date:
        filtered_users = []
        for u in users:
            created_date = u.created_at.date() if u.created_at else None
            if created_date:
                if start_date and created_date < datetime.fromisoformat(start_date).date():
                    continue
                if end_date and created_date > datetime.fromisoformat(end_date).date():
                    continue
            filtered_users.append(u)
        users = filtered_users
    
    headers = ["id", "email", "first_name", "last_name", "role", "created_at", "updated_at"]
    rows = [[str(u.id), u.email, u.first_name, u.last_name, u.role, u.created_at.isoformat(), u.updated_at.isoformat()] for u in users]
    return _csv_response("users.csv", headers, rows)


@router.get("/admin/export/products.csv")
def export_products_csv(
    db: Session = Depends(get_db), 
    user: User = Depends(get_current_user), 
    _: None = Depends(require_admin),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    from datetime import datetime
    products = list_products_service(db=db)
    
    # Filter by date range if provided
    if start_date or end_date:
        filtered_products = []
        for p in products:
            created_date = p.created_at.date() if p.created_at else None
            if created_date:
                if start_date and created_date < datetime.fromisoformat(start_date).date():
                    continue
                if end_date and created_date > datetime.fromisoformat(end_date).date():
                    continue
            filtered_products.append(p)
        products = filtered_products
    
    headers = [
        "id", "name", "ref", "supplier", "reorder_threshold", "units_per_package",
        "category_id", "category_name", "department_id", "department_name", "uom_id", "uom_label", "storage_temp",
        "description", "price", "packages_only", "allow_expiration", "product_stability", "created_at", "updated_at"
    ]
    rows: list[list[str]] = []
    for p in products:
        category = getattr(p, "category", None)
        department = getattr(p, "department", None)
        uom = getattr(p, "uom", None)
        rows.append([
            str(p.id),
            p.name,
            p.ref,
            p.supplier,
            str(p.reorder_threshold),
            str(p.units_per_package),
            str(getattr(category, 'id', '')),
            getattr(category, 'name', '') or '',
            str(getattr(department, 'id', '')),
            getattr(department, 'name', '') or '',
            str(getattr(uom, 'id', '')),
            getattr(uom, 'label', '') or '',
            p.storage_temp,
            p.description or '',
            f"{p.price:.2f}" if p.price is not None else "",
            'true' if getattr(p, 'packages_only', False) else 'false',
            'true' if getattr(p, 'allow_expiration', True) else 'false',
            str(getattr(p, 'product_stability', '') or ''),
            p.created_at.isoformat() if p.created_at else '',
            p.updated_at.isoformat() if p.updated_at else '',
        ])
    return _csv_response("products.csv", headers, rows)


@router.get("/admin/export/categories.csv")
def export_categories_csv(
    db: Session = Depends(get_db), 
    user: User = Depends(get_current_user), 
    _: None = Depends(require_admin),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    from datetime import datetime
    categories = list_categories_service(db)
    
    # Filter by date range if provided
    if start_date or end_date:
        filtered_categories = []
        for c in categories:
            created_date = getattr(c, "created_at", None)
            if created_date:
                created_date = created_date.date()
                if start_date and created_date < datetime.fromisoformat(start_date).date():
                    continue
                if end_date and created_date > datetime.fromisoformat(end_date).date():
                    continue
            filtered_categories.append(c)
        categories = filtered_categories
    
    headers = ["id", "name", "created_at", "updated_at"]
    rows: list[list[str]] = []
    for c in categories:
        created = getattr(c, "created_at", None)
        updated = getattr(c, "updated_at", None)
        rows.append([
            str(c.id),
            c.name,
            created.isoformat() if created else "",
            updated.isoformat() if updated else "",
        ])
    return _csv_response("categories.csv", headers, rows)


@router.get("/admin/export/departments.csv")
def export_departments_csv(
    db: Session = Depends(get_db), 
    user: User = Depends(get_current_user), 
    _: None = Depends(require_admin),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    from datetime import datetime
    deps = list_departments_service(db)
    
    # Filter by date range if provided
    if start_date or end_date:
        filtered_deps = []
        for d in deps:
            created_date = getattr(d, "created_at", None)
            if created_date:
                created_date = created_date.date()
                if start_date and created_date < datetime.fromisoformat(start_date).date():
                    continue
                if end_date and created_date > datetime.fromisoformat(end_date).date():
                    continue
            filtered_deps.append(d)
        deps = filtered_deps
    
    headers = ["id", "name", "email_list", "created_at", "updated_at"]
    rows: list[list[str]] = []
    for d in deps:
        created = getattr(d, "created_at", None)
        updated = getattr(d, "updated_at", None)
        rows.append([
            str(d.id),
            d.name,
            ", ".join(d.email_list or []),
            created.isoformat() if created else "",
            updated.isoformat() if updated else "",
        ])
    return _csv_response("departments.csv", headers, rows)


@router.get("/admin/export/locations.csv")
def export_locations_csv(
    db: Session = Depends(get_db), 
    user: User = Depends(get_current_user), 
    _: None = Depends(require_admin),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    from datetime import datetime
    locations = list_locations_service(db=db)
    
    # Filter by date range if provided
    if start_date or end_date:
        filtered_locations = []
        for l in locations:
            created_date = getattr(l, "created_at", None)
            if created_date:
                created_date = created_date.date()
                if start_date and created_date < datetime.fromisoformat(start_date).date():
                    continue
                if end_date and created_date > datetime.fromisoformat(end_date).date():
                    continue
            filtered_locations.append(l)
        locations = filtered_locations
    
    headers = ["id", "name", "description", "created_at", "updated_at"]
    rows: list[list[str]] = []
    for l in locations:
        created = getattr(l, "created_at", None)
        updated = getattr(l, "updated_at", None)
        rows.append([
            str(l.id),
            l.name,
            l.description or "",
            created.isoformat() if created else "",
            updated.isoformat() if updated else "",
        ])
    return _csv_response("locations.csv", headers, rows)


@router.get("/admin/export/uoms.csv")
def export_uoms_csv(
    db: Session = Depends(get_db), 
    user: User = Depends(get_current_user), 
    _: None = Depends(require_admin),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    from datetime import datetime
    uoms = list_uoms_service(db=db)
    
    # Filter by date range if provided
    if start_date or end_date:
        filtered_uoms = []
        for u in uoms:
            created_date = getattr(u, "created_at", None)
            if created_date:
                created_date = created_date.date()
                if start_date and created_date < datetime.fromisoformat(start_date).date():
                    continue
                if end_date and created_date > datetime.fromisoformat(end_date).date():
                    continue
            filtered_uoms.append(u)
        uoms = filtered_uoms
    
    headers = ["id", "label", "created_at", "updated_at"]
    rows: list[list[str]] = []
    for u in uoms:
        created = getattr(u, "created_at", None)
        updated = getattr(u, "updated_at", None)
        rows.append([
            str(u.id),
            u.label,
            created.isoformat() if created else "",
            updated.isoformat() if updated else "",
        ])
    return _csv_response("uoms.csv", headers, rows)


@router.get("/admin/export/transactions.csv")
def export_transactions_csv(
    db: Session = Depends(get_db), 
    user: User = Depends(get_current_user), 
    _: None = Depends(require_admin),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    from datetime import datetime
    from sqlalchemy.orm import joinedload
    from app.models.transaction import Transaction
    from app.models.transaction_line import TransactionLine
    from app.models.package import Package
    from app.models.lot import Lot
    from app.models.product import Product

    query = (
        db.query(Transaction)
        .options(
            joinedload(Transaction.user),
            joinedload(Transaction.transaction_lines)
            .joinedload(TransactionLine.package)
            .joinedload(Package.lot)
            .joinedload(Lot.product)
        )
    )
    
    # Filter by date range if provided
    if start_date:
        start_dt = datetime.fromisoformat(start_date + "T00:00:00")
        query = query.filter(Transaction.created_at >= start_dt)
    
    if end_date:
        end_dt = datetime.fromisoformat(end_date + "T23:59:59")
        query = query.filter(Transaction.created_at <= end_dt)
    
    txs = query.order_by(Transaction.created_at.desc()).all()
    
    headers = [
        "tx_id", "tx_type", "tx_status", "tx_created_at", "tx_updated_at",
        "user_id", "user_email", "user_first_name", "user_last_name",
        "line_id", "package_id", "package_barcode", "package_units_change",
        "lot_id", "lot_serial", "product_id", "product_name"
    ]
    rows: list[list[str]] = []
    for tx in txs:
        for line in tx.transaction_lines:
            pkg = line.package
            lot = pkg.lot if pkg else None
            product = lot.product if lot else None
            rows.append([
                str(tx.id),
                tx.type.value if tx.type else '',
                tx.status.value if tx.status else '',
                tx.created_at.isoformat() if tx.created_at else '',
                tx.updated_at.isoformat() if tx.updated_at else '',
                str(getattr(tx.user, 'id', '')),
                getattr(tx.user, 'email', '') or '',
                getattr(tx.user, 'first_name', '') or '',
                getattr(tx.user, 'last_name', '') or '',
                str(line.id),
                str(getattr(pkg, 'id', '')),
                getattr(pkg, 'barcode', '') or '',
                str(getattr(line, 'quantity_change', '')),
                str(getattr(lot, 'id', '')),
                getattr(lot, 'serial', '') or '',
                str(getattr(product, 'id', '')),
                getattr(product, 'name', '') or '',
            ])
    return _csv_response("transactions.csv", headers, rows)


@router.get("/admin/export/packages.csv")
def export_packages_csv(
    db: Session = Depends(get_db), 
    user: User = Depends(get_current_user), 
    _: None = Depends(require_admin),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    from datetime import datetime
    from sqlalchemy.orm import joinedload
    from app.models.package import Package
    from app.models.lot import Lot
    from app.models.product import Product
    from app.models.storage_location import StorageLocation

    query = (
        db.query(Package)
        .options(
            joinedload(Package.lot).joinedload(Lot.product),
            joinedload(Package.storage_location),
            joinedload(Package.reserved_by),
            joinedload(Package.received_by),
        )
    )
    
    # Filter by date range if provided
    if start_date or end_date:
        if start_date:
            start_dt = datetime.fromisoformat(start_date + "T00:00:00")
            query = query.filter(Package.created_at >= start_dt)
        
        if end_date:
            end_dt = datetime.fromisoformat(end_date + "T23:59:59")
            query = query.filter(Package.created_at <= end_dt)
    
    pkgs = query.order_by(Package.barcode).all()
    
    headers = [
        "id", "barcode", "seq", "units_remaining", "status",
        "lot_id", "lot_serial", "product_id", "product_name",
        "storage_location_id", "storage_location_name",
        "reserved_by_id", "reserved_at", "received_by_id",
        "temp_on_arrival", "expiration_date", "created_at", "updated_at"
    ]
    rows: list[list[str]] = []
    for p in pkgs:
        lot = p.lot
        product = lot.product if lot else None
        rows.append([
            str(p.id),
            p.barcode,
            str(p.seq),
            str(p.units_remaining),
            p.status.value if p.status else '',
            str(getattr(lot, 'id', '')),
            getattr(lot, 'serial', '') or '',
            str(getattr(product, 'id', '')),
            getattr(product, 'name', '') or '',
            str(getattr(p.storage_location, 'id', '')),
            getattr(p.storage_location, 'name', '') or '',
            str(getattr(p, 'reserved_by_id', '') or ''),
            p.reserved_at.isoformat() if p.reserved_at else '',
            str(getattr(p, 'received_by_id', '') or ''),
            p.temp_on_arrival or '',
            p.expiration_date.isoformat() if p.expiration_date else '',
            p.created_at.isoformat() if p.created_at else '',
            p.updated_at.isoformat() if p.updated_at else '',
        ])
    return _csv_response("packages.csv", headers, rows)


# ==================== PACKAGE MANAGEMENT ====================

@router.get("/admin/packages/new", response_class=HTMLResponse)
def package_new_form(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    from app.models.lot import Lot
    from app.models.storage_location import StorageLocation
    lots = db.query(Lot).order_by(Lot.serial).all()
    locations = db.query(StorageLocation).order_by(StorageLocation.name).all()
    context = get_base_template_context(user, request=request)
    context.update({
        "lots": lots,
        "locations": locations,
        "package_statuses": [s.value for s in PackageStatus],
    })
    return templates.TemplateResponse("admin/package_new.html", context)


@router.post("/admin/packages/new")
def package_create(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    barcode: str = Form(...),
    seq: int = Form(...),
    units_remaining: int = Form(...),
    lot_id: int = Form(...),
    storage_location_id: int = Form(...),
    temp_on_arrival: str | None = Form(None),
    status: str | None = Form(None),
    expiration_date: str | None = Form(None),
):
    try:
        from datetime import date
        exp = date.fromisoformat(expiration_date) if expiration_date else None
        payload = PackageCreate(
            barcode=barcode,
            seq=seq,
            units_remaining=units_remaining,
            lot_id=lot_id,
            storage_location_id=storage_location_id,
            temp_on_arrival=temp_on_arrival,
            status=PackageStatus(status) if status else None,
            expiration_date=exp,
        )
        create_package_service(payload, user, db)
        return toast_response("Package created successfully!", redirect="/admin#packages")
    except Exception as e:
        return toast_response(f"Error creating package: {str(e)}", success=False, status_code=400)


@router.get("/admin/packages/{package_id}/panel", response_class=HTMLResponse)
def package_panel(
    request: Request,
    package_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    from app.models.lot import Lot
    from app.models.storage_location import StorageLocation
    pkg = db.get(Package, package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Package not found")
    lots = db.query(Lot).order_by(Lot.serial).all()
    locations = db.query(StorageLocation).order_by(StorageLocation.name).all()
    context = get_base_template_context(user, request=request)
    context.update({
        "pkg": pkg,
        "lots": lots,
        "locations": locations,
        "package_statuses": [s.value for s in PackageStatus],
    })
    return templates.TemplateResponse("admin/panels/package_panel.html", context)


@router.put("/admin/packages/{package_id}")
def package_update(
    request: Request,
    package_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    barcode: str | None = Form(None),
    seq: int | None = Form(None),
    units_remaining: int | None = Form(None),
    lot_id: int | None = Form(None),
    storage_location_id: int | None = Form(None),
    temp_on_arrival: str | None = Form(None),
    status: str | None = Form(None),
    expiration_date: str | None = Form(None),
):
    try:
        from datetime import date
        exp = date.fromisoformat(expiration_date) if expiration_date else None
        payload = PackageUpdate(
            # Only include fields that were actually provided; others remain unset
            units_remaining=units_remaining,
            storage_location_id=storage_location_id,
            temp_on_arrival=temp_on_arrival,
            expiration_date=exp,
        )
        before = db.get(Package, package_id)
        prev_snapshot = {
            "units_remaining": before.units_remaining,
            "storage_location_id": before.storage_location_id,
            "temp_on_arrival": before.temp_on_arrival or "",
            "expiration_date": before.expiration_date,
        }
        updated = update_package_service(package_id, payload, db)
        # Detect if anything actually changed after service call
        changed = (
            updated.units_remaining != prev_snapshot["units_remaining"] or
            updated.storage_location_id != prev_snapshot["storage_location_id"] or
            (updated.temp_on_arrival or "") != prev_snapshot["temp_on_arrival"] or
            updated.expiration_date != prev_snapshot["expiration_date"]
        )
        if not changed:
            return toast_response("No changes", redirect="/admin#packages")
        # Always refresh the page to reflect saved change
        return toast_response("Package updated successfully!", redirect="/admin#packages")
    except Exception as e:
        return toast_response(f"Error updating package: {str(e)}", success=False, status_code=400)


@router.delete("/admin/packages/{package_id}")
def package_delete(
    request: Request,
    package_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    try:
        delete_package_service(package_id, db)
        return toast_response("Package deleted successfully!", redirect="/admin#packages")
    except Exception as e:
        return toast_response(f"Error deleting package: {str(e)}", success=False, status_code=400)


# ==================== TRANSACTIONS ====================

@router.get("/admin/transactions/{transaction_id}/panel", response_class=HTMLResponse)
def transaction_panel(
    request: Request,
    transaction_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Inline edit panel for a transaction."""
    tx = get_transaction_service(transaction_id, db)
    users = list_users_service(db)
    context = get_base_template_context(user, request=request)
    context.update({
        "transaction": tx,
        "tx_types": [t.value for t in TxType],
        "tx_statuses": [s.value for s in TransactionStatus],
        "users": users,
    })
    return templates.TemplateResponse("admin/panels/transaction_panel.html", context)


@router.put("/admin/transactions/{transaction_id}")
def transaction_update(
    request: Request,
    transaction_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    user_id: int = Form(...),
    type: str = Form(...),
    status: str = Form(...),
    note: str | None = Form(None),
):
    """Update a transaction."""
    try:
        # Load current to compare
        tx = get_transaction_service(transaction_id, db)
        changed = False
        if tx.user_id != user_id:
            changed = True
        if tx.type != TxType(type):
            changed = True
        # Prevent setting to forbidden statuses via edit
        forbidden = {TransactionStatus.cancelled.value, TransactionStatus.reverted.value}
        if status in forbidden:
            raise HTTPException(status_code=400, detail="Status not editable")
        if tx.status != TransactionStatus(status):
            changed = True
        if (tx.note or "") != (note or ""):
            changed = True

        if not changed:
            # No-op: silently succeed and close any panel via toast redirect
            return toast_response("No changes", redirect="/")

        update_data = TransactionUpdate(
            user_id=user_id,
            type=TxType(type),
            status=TransactionStatus(status),
            note=note,
        )
        update_transaction_service(transaction_id, update_data, db)
        return toast_response("Transaction updated successfully!", redirect="/")
    except Exception as e:
        return toast_response(f"Error updating transaction: {str(e)}", success=False, status_code=400)


@router.delete("/admin/transactions/{transaction_id}")
def transaction_revert(
    request: Request,
    transaction_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Revert a transaction and remove it completely."""
    try:
        # Revert effects but keep a record: mark status as 'reverted' and clear lines
        from app.models.transaction import Transaction
        from app.models.transaction_line import TransactionLine
        from app.models.enums import TransactionStatus
        tx = db.get(Transaction, transaction_id)
        if not tx:
            raise HTTPException(status_code=404, detail="Transaction not found")

        # Apply business revert (inventory reversal) then keep the transaction and its lines
        # so history remains intact. We reverse inventory effects only.
        if tx.type == TxType.check_in:
            # Check-in: reverse effect by voiding packages from stock but keep lines for history
            from app.models.enums import PackageStatus
            for line in tx.transaction_lines:
                pkg = line.package
                # If this package has subsequent activity, we can't safely revert
                other_lines = [l for l in pkg.transaction_lines if l.transaction_id != tx.id]
                if other_lines:
                    raise HTTPException(status_code=400, detail=f"Cannot revert: package {pkg.barcode} has subsequent activity")
                pkg.units_remaining = 0
                pkg.status = PackageStatus.expired
                pkg.reserved_by_id = None
                pkg.reserved_at = None
        elif tx.type == TxType.check_out:
            # Check-out: restore units and clear reservations; keep lines
            for line in tx.transaction_lines:
                pkg = line.package
                pkg.units_remaining += line.quantity_change
                pkg.reserved_by_id = None
                pkg.reserved_at = None
        else:
            # Adjust: invert the quantity change; keep lines
            for line in tx.transaction_lines:
                pkg = line.package
                pkg.units_remaining -= line.quantity_change

        # Mark transaction as reverted and save
        tx.status = TransactionStatus.reverted
        db.add(tx)
        db.commit()
        db.refresh(tx)
        return toast_response("Transaction reverted successfully!", redirect="/")
    except Exception as e:
        return toast_response(f"Error reverting transaction: {str(e)}", success=False, status_code=400)


# ==================== USER MANAGEMENT ====================

@router.get("/admin/users/new", response_class=HTMLResponse)
def user_new_form(
    request: Request,
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Show form to create a new user."""
    context = get_base_template_context(user, request=request)
    context.update({
        "user_roles": [role.value for role in UserRole],
    })
    return templates.TemplateResponse("admin/user_new.html", context)


@router.post("/admin/users/new")
def user_create(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    email: str = Form(...),
    first_name: str = Form(...),
    last_name: str = Form(...),
    password: str = Form(...),
    role: str = Form(...),
):
    """Create a new user."""
    try:
        user_data = UserCreate(
            email=email,
            first_name=first_name,
            last_name=last_name,
            password=password,
            role=UserRole(role)
        )
        create_user_service(user_data, db)
        return toast_response("User created successfully!", redirect="/admin")
    except Exception as e:
        return toast_response(f"Error creating user: {str(e)}", success=False, status_code=400)


@router.get("/admin/users/{user_id}/panel", response_class=HTMLResponse)
def user_panel(
    request: Request,
    user_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Get edit panel for a user."""
    target_user = get_user_by_id_service(user_id, db)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    context = get_base_template_context(user, request=request)
    context.update({
        "user": target_user,
        "user_roles": [role.value for role in UserRole],
    })
    
    return templates.TemplateResponse("admin/panels/user_panel.html", context)


@router.put("/admin/users/{user_id}")
def user_update(
    request: Request,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    email: str = Form(...),
    first_name: str = Form(...),
    last_name: str = Form(...),
    role: str = Form(...),
    password: Optional[str] = Form(None),
):
    """Update user."""
    try:
        from app.schemas.user import UserUpdate
        update_data = UserUpdate(
            email=email,
            first_name=first_name,
            last_name=last_name,
        )
        user_obj, changed = update_user_service(
            user_id,
            update_data,
            db,
            role=UserRole(role),
            password=password if password else None,
        )
        if not changed:
            return toast_response("No changes", redirect="/admin#users")
        return toast_response("User updated successfully!", redirect="/admin#users")
    except Exception as e:
        return toast_response(f"Error updating user: {str(e)}", success=False, status_code=400)


@router.delete("/admin/users/{user_id}")
def user_delete(
    request: Request,
    user_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Delete user."""
    try:
        delete_user_service(user_id, db)
        return toast_response("User deleted successfully!", redirect="/admin")
    except Exception as e:
        return toast_response(f"Error deleting user: {str(e)}", success=False, status_code=400)


# ==================== CATEGORY MANAGEMENT ====================

@router.get("/admin/categories/new", response_class=HTMLResponse)
def category_new_form(
    request: Request,
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Show form to create a new category."""
    context = get_base_template_context(user, request=request)
    return templates.TemplateResponse("admin/category_new.html", context)


@router.post("/admin/categories/new")
def category_create(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    name: str = Form(...),
):
    """Create a new category."""
    try:
        category_data = CategoryCreate(name=name)
        create_category_service(category_data, db)
        return toast_response("Category created successfully!", redirect="/admin#categories")
    except Exception as e:
        return toast_response(f"Error creating category: {str(e)}", success=False, status_code=400)


@router.get("/admin/categories/{category_id}/panel", response_class=HTMLResponse)
def category_panel(
    request: Request,
    category_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Get edit panel for a category."""
    category = get_category_by_id_service(category_id, db)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    
    context = get_base_template_context(user, request=request)
    context.update({"category": category})
    
    return templates.TemplateResponse("admin/panels/category_panel.html", context)


@router.put("/admin/categories/{category_id}")
def category_update(
    request: Request,
    category_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    name: str = Form(...),
):
    """Update category."""
    try:
        current = get_category_by_id_service(category_id, db)
        if current and current.name == name:
            return toast_response("No changes", redirect="/admin#categories")
        update_data = CategoryUpdate(name=name)
        update_category_service(category_id, update_data, db)
        return toast_response("Category updated successfully!", redirect="/admin#categories")
    except Exception as e:
        return toast_response(f"Error updating category: {str(e)}", success=False, status_code=400)


@router.delete("/admin/categories/{category_id}")
def category_delete(
    request: Request,
    category_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Delete category."""
    try:
        delete_category_service(category_id, db)
        return toast_response("Category deleted successfully!", redirect="/admin#categories")
    except Exception as e:
        return toast_response(f"Error deleting category: {str(e)}", success=False, status_code=400)


# ==================== DEPARTMENT MANAGEMENT ====================

@router.get("/admin/departments/new", response_class=HTMLResponse)
def department_new_form(
    request: Request,
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Show form to create a new department."""
    context = get_base_template_context(user, request=request)
    return templates.TemplateResponse("admin/department_new.html", context)


@router.post("/admin/departments/new")
def department_create(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    name: str = Form(...),
    email_list: str = Form(""),
):
    """Create a new department."""
    try:
        emails = [email.strip() for email in email_list.split(",") if email.strip()]
        department_data = DepartmentCreate(name=name, email_list=emails)
        create_department_service(department_data, db)
        return toast_response("Department created successfully!", redirect="/admin#departments")
    except Exception as e:
        return toast_response(f"Error creating department: {str(e)}", success=False, status_code=400)


@router.get("/admin/departments/{department_id}/panel", response_class=HTMLResponse)
def department_panel(
    request: Request,
    department_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Get edit panel for a department."""
    department = get_department_by_id_service(department_id, db)
    if not department:
        raise HTTPException(status_code=404, detail="Department not found")
    context = get_base_template_context(user, request=request)
    context.update({"department": department})
    return templates.TemplateResponse("admin/panels/department_panel.html", context)


@router.put("/admin/departments/{department_id}")
def department_update(
    request: Request,
    department_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    name: str = Form(...),
    email_list: str = Form(""),
):
    """Update department."""
    try:
        emails = [email.strip() for email in email_list.split(",") if email.strip()]
        current = get_department_by_id_service(department_id, db)
        if current and current.name == name and (current.email_list or []) == emails:
            return toast_response("No changes", redirect="/admin#departments")
        update_data = DepartmentUpdate(name=name, email_list=emails)
        update_department_service(department_id, update_data, db)
        return toast_response("Department updated successfully!", redirect="/admin#departments")
    except Exception as e:
        return toast_response(f"Error updating department: {str(e)}", success=False, status_code=400)


@router.delete("/admin/departments/{department_id}")
def department_delete(
    request: Request,
    department_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Delete department."""
    try:
        delete_department_service(department_id, db)
        return toast_response("Department deleted successfully!", redirect="/admin#departments")
    except Exception as e:
        return toast_response(f"Error deleting department: {str(e)}", success=False, status_code=400)


# ==================== STORAGE LOCATION MANAGEMENT ====================

@router.get("/admin/locations/new", response_class=HTMLResponse)
def location_new_form(
    request: Request,
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Show form to create a new storage location."""
    context = get_base_template_context(user, request=request)
    return templates.TemplateResponse("admin/location_new.html", context)


@router.post("/admin/locations/new")
def location_create(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    name: str = Form(...),
    description: str = Form(""),
):
    """Create a new storage location."""
    try:
        location_data = StorageLocationCreate(
            name=name,
            description=description if description else None
        )
        create_location_service(location_data, db)
        return toast_response("Storage location created successfully!", redirect="/admin#locations")
    except Exception as e:
        return toast_response(f"Error creating storage location: {str(e)}", success=False, status_code=400)


@router.get("/admin/locations/{location_id}/panel", response_class=HTMLResponse)
def location_panel(
    request: Request,
    location_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Get edit panel for a storage location."""
    location = get_location_by_id_service(location_id, db)
    if not location:
        raise HTTPException(status_code=404, detail="Storage location not found")
    
    context = get_base_template_context(user, request=request)
    context.update({"location": location})
    
    return templates.TemplateResponse("admin/panels/location_panel.html", context)


@router.put("/admin/locations/{location_id}")
def location_update(
    request: Request,
    location_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    name: str = Form(...),
    description: str = Form(""),
):
    """Update storage location."""
    try:
        current = get_location_by_id_service(location_id, db)
        desc_val = description if description else None
        if current and current.name == name and (current.description or None) == desc_val:
            return toast_response("No changes", redirect="/admin#locations")
        update_data = StorageLocationUpdate(name=name, description=desc_val)
        update_location_service(location_id, update_data, db)
        return toast_response("Storage location updated successfully!", redirect="/admin#locations")
    except Exception as e:
        return toast_response(f"Error updating storage location: {str(e)}", success=False, status_code=400)


@router.delete("/admin/locations/{location_id}")
def location_delete(
    request: Request,
    location_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Delete storage location."""
    try:
        delete_location_service(location_id, db)
        return toast_response("Storage location deleted successfully!", redirect="/admin#locations")
    except Exception as e:
        return toast_response(f"Error deleting storage location: {str(e)}", success=False, status_code=400)


# ==================== UNIT OF MEASURE MANAGEMENT ====================

@router.get("/admin/uoms/new", response_class=HTMLResponse)
def uom_new_form(
    request: Request,
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Show form to create a new unit of measure."""
    context = get_base_template_context(user, request=request)
    return templates.TemplateResponse("admin/uom_new.html", context)


@router.post("/admin/uoms/new")
def uom_create(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    label: str = Form(...),
):
    """Create a new unit of measure."""
    try:
        uom_data = UnitOfMeasureCreate(label=label)
        create_uom_service(uom_data, db)
        return toast_response("Unit of measure created successfully!", redirect="/admin#uoms")
    except Exception as e:
        return toast_response(f"Error creating unit of measure: {str(e)}", success=False, status_code=400)


@router.get("/admin/uoms/{uom_id}/panel", response_class=HTMLResponse)
def uom_panel(
    request: Request,
    uom_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Get edit panel for a unit of measure."""
    uom = get_uom_by_id_service(uom_id, db)
    if not uom:
        raise HTTPException(status_code=404, detail="Unit of measure not found")
    
    context = get_base_template_context(user, request=request)
    context.update({"uom": uom})
    
    return templates.TemplateResponse("admin/panels/uom_panel.html", context)


@router.put("/admin/uoms/{uom_id}")
def uom_update(
    request: Request,
    uom_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    label: str = Form(...),
):
    """Update unit of measure."""
    try:
        current = get_uom_by_id_service(uom_id, db)
        if current and current.label == label:
            return toast_response("No changes", redirect="/admin#uoms")
        update_data = UnitOfMeasureUpdate(label=label)
        update_uom_service(uom_id, update_data, db)
        return toast_response("Unit of measure updated successfully!", redirect="/admin#uoms")
    except Exception as e:
        return toast_response(f"Error updating unit of measure: {str(e)}", success=False, status_code=400)


@router.delete("/admin/uoms/{uom_id}")
def uom_delete(
    request: Request,
    uom_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Delete unit of measure."""
    try:
        delete_uom_service(uom_id, db)
        return toast_response("Unit of measure deleted successfully!", redirect="/admin#uoms")
    except Exception as e:
        return toast_response(f"Error deleting unit of measure: {str(e)}", success=False, status_code=400)


# ==================== PRODUCT MANAGEMENT ====================

@router.get("/admin/products/new", response_class=HTMLResponse)
def product_new_form(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Show form to create a new product."""
    categories = db.query(Category).order_by(Category.name).all()
    departments = list_departments_service(db)
    uoms = db.query(UnitOfMeasure).order_by(UnitOfMeasure.label).all()
    context = get_base_template_context(user, request=request)
    context.update({
        "categories": categories,
        "departments": departments,
        "uoms": uoms,
    })
    return templates.TemplateResponse("admin/product_new.html", context)


@router.post("/admin/products/new")
def product_create(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    name: str = Form(...),
    ref: str = Form(...),
    units_per_package: int = Form(...),
    reorder_threshold: int = Form(...),
    supplier: str = Form(...),
    category_id: Optional[str] = Form(None),
    uom_id: int = Form(...),
    department_id: Optional[str] = Form(None),
    storage_temp: str = Form(...),
    description: str | None = Form(None),
    price: float = Form(0),
    packages_only: str | None = Form(None),
    allow_expiration: str | None = Form(None),
    per_unit_threshold: str | None = Form(None),
    product_stability: str | None = Form(None),
):
    """Create a new product."""

    dept_id = int(department_id) if department_id else None
    cat_id = int(category_id) if category_id else None

    try:
        # Optional stability days (blank => None)
        if product_stability is not None:
            s = str(product_stability).strip()
            stability_val = int(s) if s else None
        else:
            stability_val = None

        payload = ProductCreate(
            name=name,
            ref=ref,
            units_per_package=units_per_package,
            reorder_threshold=reorder_threshold,
            supplier=supplier,
            category_id=cat_id,
            uom_id=uom_id,
            department_id=dept_id,
            storage_temp=storage_temp,
            description=description,
            price=price,
            packages_only=bool(packages_only),
            allow_expiration=bool(allow_expiration),
            per_unit_threshold=bool(per_unit_threshold),
            product_stability=stability_val,
        )
        create_product_service(payload, db)
        return toast_response("Product created successfully!", redirect="/admin#products")
    except Exception as e:
        return toast_response(f"Error creating product: {str(e)}", success=False, status_code=400)


@router.get("/admin/products/{product_id}/panel", response_class=HTMLResponse)
def product_panel(
    request: Request,
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Get edit panel for a product."""
    product = get_product_service(product_id, db)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    categories = db.query(Category).order_by(Category.name).all()
    departments = list_departments_service(db)
    uoms = db.query(UnitOfMeasure).order_by(UnitOfMeasure.label).all()

    context = get_base_template_context(user, request=request)
    context.update({
        "product": product,
        "categories": categories,
        "departments": departments,
        "uoms": uoms,
        "editable": True,
        "is_admin": True,
    })

    return templates.TemplateResponse("admin/panels/product_panel.html", context)


@router.put("/admin/products/{product_id}")
def product_update(
    request: Request,
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
    name: str = Form(...),
    supplier: str = Form(...),
    units_per_package: int = Form(...),
    reorder_threshold: int = Form(...),
    category_id: str = Form(...),
    uom_id: int = Form(...),
    storage_temp: str = Form(...),
    description: str | None = Form(None),
    price: float = Form(0.0),
    product_stability: str | None = Form(None),
    packages_only: str | None = Form(None),
    allow_expiration: str | None = Form(None),
    per_unit_threshold: str | None = Form(None),
    department_id: Optional[str] = Form(None),
):
    """Update product."""
    cat_id = int(category_id) if category_id and category_id.strip() else None
    dept_id = int(department_id) if department_id and department_id.strip() else None
    try:
        # Load current to detect no-op
        product = get_product_service(product_id, db)

        # Safely parse optional product_stability (blank => keep current)
        if product_stability is None:
            new_product_stability = product.product_stability
        else:
            s = str(product_stability).strip()
            new_product_stability = int(s) if s else product.product_stability

        changed = (
            product.name != name or
            product.category_id != cat_id or
            product.reorder_threshold != reorder_threshold or
            product.uom_id != uom_id or
            product.storage_temp != storage_temp or
            product.supplier != supplier or
            product.units_per_package != units_per_package or
            (product.description or "") != (description or "") or
            (product.price or 0.0) != (float(price) if price is not None else 0.0) or
            (product.product_stability or None) != (new_product_stability or None) or
            (product.packages_only or False) != bool(packages_only) or
            (product.allow_expiration or False) != bool(allow_expiration) or
            (product.per_unit_threshold or False) != bool(per_unit_threshold) or
            product.department_id != dept_id
        )

        if not changed:
            return toast_response("No changes", redirect="/admin#products")

        update_data = ProductUpdate(
            name=name,
            category_id=cat_id,
            reorder_threshold=reorder_threshold,
            uom_id=uom_id,
            storage_temp=storage_temp,
            supplier=supplier,
            units_per_package=units_per_package,
            description=description,
            price=float(price) if price is not None else None,
            product_stability=new_product_stability,
            packages_only=bool(packages_only),
            allow_expiration=bool(allow_expiration),
            per_unit_threshold=bool(per_unit_threshold),
            department_id=dept_id,
        )
        update_product_service(product_id, update_data, db)
        return toast_response("Product updated successfully!", redirect="/admin#products")
    except Exception as e:
        return toast_response(f"Error updating product: {str(e)}", success=False, status_code=400)


@router.delete("/admin/products/{product_id}")
def product_delete(
    request: Request,
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    """Delete product."""
    try:
        delete_product_service(product_id, db)
        return toast_response("Product deleted successfully!", redirect="/admin#products")
    except Exception as e:
        return toast_response(f"Error deleting product: {str(e)}", success=False, status_code=400)