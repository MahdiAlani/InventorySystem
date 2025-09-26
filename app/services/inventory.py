from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload
from datetime import datetime, timedelta, timezone

from app.core.utils import send_email
from app.schemas.check_in import CheckInBatch
from app.schemas.check_out import (
    CheckoutRequest,
    CheckoutConfirmRequest,
)
from app.models import (
    Product,
    Lot,
    Package,
    Transaction,
    TransactionLine,
    StorageLocation,
    Category,
)
from app.models.enums import PackageStatus, TxType, TransactionStatus
from app.core.security import NotFoundError
from app.models.user import User
from app.services.notifications import notify_low_stock

# -------------------------------------------------
# Stock utilities
# -------------------------------------------------


def list_product_stock(db: Session) -> list[dict]:
    """Return per-product stock summary.

    Each dict contains:
        id                 – product ID
        name               – product name
        ref                – product reference/SKU
        unopened           – count of fully sealed packages in stock
        units_per_package  – units contained in each package
        reorder_threshold  – configured threshold indicating low stock
    """

    rows: list[dict] = []

    products = db.query(Product).order_by(Product.name.asc()).all()
    for prod in products:
        unopened_count: int = (
            db.query(func.count(Package.id))
            .join(Lot, Package.lot_id == Lot.id)
            .filter(
                Lot.product_id == prod.id,
                Package.status == PackageStatus.stock,
                Package.reserved_by_id.is_(None),
                Package.units_remaining == prod.units_per_package,
            )
            .scalar()
            or 0
        )

        rows.append(
            {
                "id": prod.id,
                "name": prod.name,
                "ref": prod.ref,
                "units_per_package": prod.units_per_package,
                "reorder_threshold": prod.reorder_threshold,
                "unopened": unopened_count,
            }
        )

    return rows


def list_stock_by_category(db: Session) -> list[dict]:
    """Group stock by category with per-product summaries and flags for UI.

    Returns list of dicts:
      - category_id
      - category_name
      - products: list of { id, name, ref, unopened, reorder_threshold, expiring }
      - category_product_count
    """

    results: list[dict] = []
    categories = db.query(Category).order_by(Category.name.asc()).all()

    from datetime import date, timedelta

    for cat in categories:
        group_products: list[dict] = []
        # Ensure stable order by product name
        prods = sorted(cat.products, key=lambda p: p.name.lower())

        for prod in prods:
            # unopened fully sealed packages
            unopened_count: int = (
                db.query(func.count(Package.id))
                .join(Lot, Package.lot_id == Lot.id)
                .filter(
                    Lot.product_id == prod.id,
                    Package.status == PackageStatus.stock,
                    Package.reserved_by_id.is_(None),
                    Package.units_remaining == prod.units_per_package,
                )
                .scalar()
                or 0
            )

            # expiry flags (consider only in-stock, non-empty packages)
            expiries = (
                db.query(Package.expiration_date)
                .join(Lot, Package.lot_id == Lot.id)
                .filter(
                    Lot.product_id == prod.id,
                    Package.status == PackageStatus.stock,
                    Package.units_remaining > 0,
                    Package.expiration_date.isnot(None),
                )
                .all()
            )
            dates = [d[0] for d in expiries if d[0] is not None]
            soon = False
            any_expired = False
            if dates:
                today = date.today()
                horizon = today + timedelta(days=7)
                # expired if any package has expiration < today
                any_expired = any(dt < today for dt in dates)
                # expiring soon if any package has expiration between today and horizon inclusive
                soon = any((dt >= today and dt <= horizon) for dt in dates)

            group_products.append(
                {
                    "id": prod.id,
                    "name": prod.name,
                    "ref": prod.ref,
                    "reorder_threshold": prod.reorder_threshold,
                    "unopened": unopened_count,
                    "expiring": soon,
                    "expired": any_expired,
                }
            )

        results.append(
            {
                "category_id": cat.id,
                "category_name": cat.name,
                "products": group_products,
                "category_product_count": len(group_products),
            }
        )

    return results

# -------------------------------------------------
# Helper
# -------------------------------------------------

def _ensure_user(db: Session, user: User):
    """Make sure the given *user* exists in the DB (for tests overriding auth)."""
    if user is None:
        raise ValueError("User dependency returned None")
    existing = db.get(User, user.id)
    if existing is None:
        # Merge returns a persistent instance; ensures any detached instance becomes managed
        db.merge(user)
        db.commit()


# -------------------------------------------------
# Receive batch (check-in)
# -------------------------------------------------

def receive_batch(db: Session, user, payload: CheckInBatch) -> Transaction:
    """
    Recieve a batch of packages.
    - Upsert lots
    - Auto-spawn packages + barcodes
    - Create one Transaction header + N lines
    - Print labels
    - Commit all changes
    """

    # Ensure user exists (important for tests w/ dependency override)
    _ensure_user(db, user)

    # Transaction header (no lines yet)
    batch = Transaction(
        user_id=user.id,
        type=TxType.check_in,
        note=payload.note,
        status=TransactionStatus.pending,
    )
    db.add(batch)

    # Process each line
    for line in payload.lines:
        # Find product
        product: Product | None = db.get(Product, line.product_id)
        if not product:
            raise NotFoundError(f"Product {line.product_id} not found")
        
        # Find storage location (required)
        storage_location = db.get(StorageLocation, line.storage_location_id)
        if not storage_location:
            raise NotFoundError(f"Storage location {line.storage_location_id} not found")

        # Generate auto lot number if not provided
        if line.lot_number:
            serial_val = line.lot_number
        else:
            # Find the next available sequential lot number for this product
            lot_num = 1
            while True:
                candidate_serial = str(lot_num)
                existing_lot = (
                    db.query(Lot)
                    .filter(Lot.product_id == line.product_id)
                    .filter(Lot.serial == candidate_serial)
                    .first()
                )
                if not existing_lot:
                    serial_val = candidate_serial
                    break
                lot_num += 1
        
        lot = (
            db.query(Lot)
              .filter_by(
                  product_id=line.product_id,
                  serial=serial_val,
              )
              .one_or_none()
        )

        # Upsert lot (no expiry stored on lot anymore)
        if not lot:
            lot = Lot(
                product_id=line.product_id,
                serial=serial_val,
                storage_location_id=line.storage_location_id,
            )
            db.add(lot)
            db.flush()
        # Calculate next seq
        last_seq = (
            db.query(func.max(Package.seq))
            .filter(Package.lot_id == lot.id)
            .scalar()
        ) or 0
        seq = last_seq + 1

        # Determine units per package if applicable.
        # For packages-only products we treat each package as a single pick unit.
        units_per_pkg = 1 if getattr(product, "packages_only", False) else (line.units_per_package or product.units_per_package)
        
        # Spawn new Package rows & barcodes (all share same expiry, may be None)
        for cur_seq in range(seq, seq + line.quantity):
            barcode = f"{lot.product_id}-{lot.serial}-{cur_seq:02}"
            pkg = Package(
                barcode=barcode,
                seq=cur_seq,
                units_remaining=units_per_pkg,
                lot=lot,
                storage_location_id=line.storage_location_id,
                status=PackageStatus.stock,
                temp_on_arrival=line.temp_on_arrival,
                expiration_date=line.expiration_date,
                received_by_id=user.id,  # Set to current user automatically
            )
            db.add(pkg)
            
            # Add a TransactionLine for this package
            db.add(
                TransactionLine(
                    transaction=batch,
                    package=pkg,
                    # In packages-only mode record 1 per package; else record the actual units per package
                    quantity_change=1 if getattr(product, "packages_only", False) else units_per_pkg,
                )
            )
        
    # Update the transaction status to completed
    batch.status = TransactionStatus.completed

    # Commit
    db.commit()
    db.refresh(batch)

    # # Print labels
    # print_batch(batch.transaction_lines)

    return batch

def prepare_checkout(
    db: Session,
    user: User,
    payload: CheckoutRequest,
):
    """Reserve the required quantity of each product, FIFO, and return packages picked.

    Returns (Transaction, list[(Package, units_to_pick)]).
    Raises ValueError if stock is insufficient for any line.
    """

    # Ensure user exists (important for tests w/ dependency override)
    _ensure_user(db, user)

    # Create an empty Transaction header so we have a persistent checkout_id.
    checkout_tx = Transaction(
        user_id=user.id,
        type=TxType.check_out,
        note=payload.note,
        status=TransactionStatus.pending,
    )
    db.add(checkout_tx)
    db.flush()  # so tx.id is populated before we return

    picked_packages: list[tuple[Package, int]] = []

    for line in payload.lines:

        # Find product
        product: Product | None = db.get(Product, line.product_id)
        if not product:
            raise NotFoundError(f"Product {line.product_id} not found")

        # In packages-only mode the requested quantity is number of packages.
        # Otherwise it's number of units.
        qty_needed = line.quantity

        # Query candidate packages for this product, order FIFO + opened first.
        base_q = _query_available_packages(db).filter(Lot.product_id == line.product_id)
        # ORDER BY opened-first, expiration date, seq (FIFO)
        candidates = (
            base_q.order_by(
                (Package.units_remaining < product.units_per_package).desc(),  # opened first
                Package.expiration_date.asc(),
                Package.seq.asc(),
            )
            .all()
        )

        for pkg in candidates:
            if qty_needed <= 0:
                break

            if getattr(product, "packages_only", False):
                # Take whole packages only
                take_units = pkg.units_remaining  # consume full package
                qty_needed -= 1
            else:
                take_units = min(pkg.units_remaining, qty_needed)
                qty_needed -= take_units

            # Mark reservation
            pkg.reserved_by_id = user.id
            pkg.reserved_at = datetime.utcnow()

            picked_packages.append((pkg, take_units))

            # Add a TransactionLine for this package
            line = TransactionLine(
                transaction=checkout_tx,
                package=pkg,
                quantity_change=1 if getattr(product, "packages_only", False) else take_units,
            )
            # If product has a stability window, assign per withdrawal units
            if product.product_stability:
                # stability measured in whole days from now
                line.stability_expires_at = datetime.utcnow() + timedelta(days=product.product_stability)
            db.add(line)

        if qty_needed > 0:
            raise ValueError(
                f"Insufficient stock for {product.name}."
            )

    # Commit reservation so other sessions see it.
    db.commit()
    db.refresh(checkout_tx)

    return checkout_tx, picked_packages


def finalize_checkout(
    db: Session,
    user: User,
    payload: CheckoutConfirmRequest,
):
    """Apply the stock movement based on the scanned packages."""

    # Ensure user exists (important for tests w/ dependency override)
    _ensure_user(db, user)

    # Fetch the pending Tx (checkout_id) and make sure it belongs to the caller.
    tx: Transaction | None = db.get(Transaction, payload.checkout_id)
    if not tx or tx.type != TxType.check_out:
        raise NotFoundError(f"Checkout {payload.checkout_id} not found")
    if tx.status != TransactionStatus.pending:
        raise ValueError("Checkout is not pending")
    if tx.user_id != user.id:
        raise ValueError("Checkout belongs to a different user")
    
    # Validate that none of the packages have expired since reservation
    from datetime import date as _date
    for line in tx.transaction_lines:
        pkg = line.package
        if pkg is None:
            continue
        if pkg.status == PackageStatus.expired:
            raise ValueError(f"Package {pkg.barcode} is expired and cannot be checked out.")
        if pkg.expiration_date is not None and pkg.expiration_date < _date.today():
            raise ValueError(f"Package {pkg.barcode} is expired and cannot be checked out.")

    # Update the transaction status to completed
    tx.status = TransactionStatus.completed
    
    # Go through the transaction lines and deduct the units from the packages
    for line in tx.transaction_lines:
        pkg = line.package
        if getattr(pkg.lot.product, "packages_only", False):
            # For packages-only, the line quantity_change is recorded as 1 per package
            # so consume the whole package
            pkg.units_remaining = 0
        else:
            pkg.units_remaining -= line.quantity_change

        # Clear reservation
        pkg.reserved_by_id = None
        pkg.reserved_at = None

    # Check if any products need reorder alerts
    affected_products = {line.package.lot.product for line in tx.transaction_lines}
    for product in affected_products:
        send_email(["thenigerianchicken@gmail.com"], "Test", "test email to you!")
        notify_low_stock(db, product)

    db.commit()
    db.refresh(tx)

    return tx

# Check-out helpers

def _query_available_packages(db: Session):
    """Base query for packages that are in-stock and not reserved."""
    return (
        db.query(Package)
        .join(Lot, Package.lot_id == Lot.id)
        .filter(
            Package.status == PackageStatus.stock,
            Package.units_remaining > 0,
            Package.reserved_by_id.is_(None),
            # Do not offer expired packages for checkout
            or_(
                Package.expiration_date.is_(None),
                Package.expiration_date >= func.date(func.current_date()) if hasattr(func, 'current_date') else Package.expiration_date >= func.date(func.now())
            ),
        )
    )

# -------------------------------------------------
# Pending / timeout / cancel helpers
# -------------------------------------------------

PENDING_TIMEOUT_MINUTES = 10  # Grace period before pending check-outs expire


def _release_reserved_packages(tx: Transaction):
    """Clear package reservations associated with a *pending* checkout transaction."""
    for line in tx.transaction_lines:
        pkg = line.package
        pkg.reserved_by_id = None
        pkg.reserved_at = None


def expire_stale_checkouts(db: Session, timeout_minutes: int = PENDING_TIMEOUT_MINUTES):
    """Mark pending check-out transactions older than *timeout_minutes* as timed-out.

    Also releases any package reservations held by those transactions.
    Returns the list of transactions that were just timed-out.
    """
    cutoff = datetime.utcnow() - timedelta(minutes=timeout_minutes)

    stale_txs: list[Transaction] = (
        db.query(Transaction)
        .filter(
            Transaction.type == TxType.check_out,
            Transaction.status == TransactionStatus.pending,
            Transaction.created_at <= cutoff,
        )
        .all()
    )

    if not stale_txs:
        return []

    for tx in stale_txs:
        _release_reserved_packages(tx)
        tx.status = TransactionStatus.timeout

    db.commit()
    return stale_txs


def list_user_pending_checkouts(db: Session, user_id: int, timeout_minutes: int = PENDING_TIMEOUT_MINUTES):
    """Return *non-expired* pending check-out transactions for the given user.

    Before fetching, this helper automatically expires stale transactions so the caller
    always receives an up-to-date list.
    """
    # Ensure timeouts applied first
    expire_stale_checkouts(db, timeout_minutes=timeout_minutes)

    pending: list[Transaction] = (
        db.query(Transaction)
        .options(
            joinedload(Transaction.transaction_lines)
            .joinedload(TransactionLine.package)
            .joinedload(Package.lot)
            .joinedload(Lot.product)
        )
        .filter(
            Transaction.type == TxType.check_out,
            Transaction.status == TransactionStatus.pending,
            Transaction.user_id == user_id,
        )
        .order_by(Transaction.created_at.asc())
        .all()
    )
    return pending


def cancel_pending_checkout(db: Session, user: User, checkout_id: int):
    """Cancel a *pending* check-out transaction and release reservations."""
    tx: Transaction | None = db.get(Transaction, checkout_id)
    if not tx or tx.type != TxType.check_out:
        raise ValueError("Checkout not found")
    if tx.user_id != user.id:
        raise ValueError("Checkout belongs to a different user")
    if tx.status != TransactionStatus.pending:
        raise ValueError("Checkout is not pending")

    _release_reserved_packages(tx)
    tx.status = TransactionStatus.cancelled

    db.commit()
    db.refresh(tx)
    return tx

# -------------------------------------------------
# Expiry banner helpers
# -------------------------------------------------

def get_expiry_counts(db: Session, days: int = 7) -> dict:
    """Return counts for expired and expiring (within *days*, default 7) packages.

    Only considers packages that are in stock (status==stock) with units_remaining>0 and
    have a non-null expiration_date.
    Returns dict: {"expired": int, "expiring": int}
    """
    from datetime import date, timedelta
    today = date.today()
    horizon = today + timedelta(days=days)

    # Expired: expiration_date < today
    expired_q = (
        db.query(func.count(Package.id))
        .join(Lot, Package.lot_id == Lot.id)
        .filter(
            Package.status == PackageStatus.stock,
            Package.units_remaining > 0,
            Package.expiration_date.isnot(None),
            Package.expiration_date < today,
        )
    )
    expired = expired_q.scalar() or 0

    # Expiring: today <= expiration_date <= horizon
    expiring_q = (
        db.query(func.count(Package.id))
        .join(Lot, Package.lot_id == Lot.id)
        .filter(
            Package.status == PackageStatus.stock,
            Package.units_remaining > 0,
            Package.expiration_date.isnot(None),
            Package.expiration_date >= today,
            Package.expiration_date <= horizon,
        )
    )
    expiring = expiring_q.scalar() or 0

    return {"expired": expired, "expiring": expiring}


# -------------------------------------------------
# Stability (per withdrawal unit) helpers
# -------------------------------------------------

def get_stability_counts(db: Session) -> dict:
    """Return counts of stability-expiring-today and stability-expired lines.

    Logic: consider only check_out transaction lines whose stability window was set.
    - expiring_today: date portion of stability_expires_at == today
    - stability_expired: stability_expires_at < now (already past)
    We do not double-count: if already expired it is only in expired.
    """
    from datetime import datetime, date
    now = datetime.utcnow()
    today = date.today()

    from sqlalchemy.exc import OperationalError
    try:
        q = (
            db.query(TransactionLine.stability_expires_at)
            .join(Transaction, TransactionLine.transaction_id == Transaction.id)
            .filter(
                Transaction.type == TxType.check_out,
                TransactionLine.stability_expires_at.isnot(None),
                # Exclude items user has cleared from circulation
                getattr(TransactionLine, "stability_cleared_at", None).is_(None) if hasattr(TransactionLine, "stability_cleared_at") else True,
            )
        )

        expiring_today = 0
        expired = 0
        for (stability_expires_at,) in q.all():
            if not stability_expires_at:
                continue
            if stability_expires_at < now:
                if stability_expires_at.date() == today:
                    expired += 1
                else:
                    expired += 1
            elif stability_expires_at.date() == today:
                expiring_today += 1
        return {"stability_expiring_today": expiring_today, "stability_expired": expired}
    except OperationalError:
        # Column probably not migrated yet; fail soft so app still renders.
        return {"stability_expiring_today": 0, "stability_expired": 0}


def list_active_stability_items(db: Session) -> list[dict]:
    """Return lines with stability window active or expired but not cleared.

    Each dict: id, product_name, barcode, expires_at, expired(bool), expiring_today(bool), age_minutes.
    """
    from datetime import datetime, date
    now = datetime.utcnow()
    today = date.today()
    from sqlalchemy.exc import OperationalError
    items: list[dict] = []
    try:
        q = (
            db.query(TransactionLine)
            .join(Transaction, TransactionLine.transaction_id == Transaction.id)
            .join(Package, TransactionLine.package_id == Package.id)
            .join(Lot, Package.lot_id == Lot.id)
            .join(Product, Lot.product_id == Product.id)
            .filter(Transaction.type == TxType.check_out)
            .filter(TransactionLine.stability_expires_at.isnot(None))
            .filter(TransactionLine.stability_cleared_at.is_(None))
        )
        for line in q.all():
            exp = line.stability_expires_at
            expired = exp < now if exp else False
            expiring_today = (not expired) and exp.date() == today if exp else False
            age_minutes = int((now - line.created_at).total_seconds() // 60) if line.created_at else 0
            items.append({
                "id": line.id,
                "product_name": line.package.lot.product.name if line.package and line.package.lot and line.package.lot.product else "",
                "barcode": line.package.barcode if line.package else "",
                "expires_at": exp,
                "expired": expired,
                "expiring_today": expiring_today,
                "age_minutes": age_minutes,
            })
    except OperationalError:
        # Column not yet migrated; return empty to avoid breaking stock page
        return []
    # Sort: expired first, then expiring today, then by nearest expiry
    items.sort(key=lambda r: (not r["expired"], not r["expiring_today"], r["expires_at"]))
    return items


def clear_stability_item(db: Session, line_id: int):
    from datetime import datetime as _dt
    line = db.get(TransactionLine, line_id)
    if not line or not line.stability_expires_at:
        raise ValueError("Stability item not found")
    if line.stability_cleared_at:
        return line
    line.stability_cleared_at = _dt.utcnow()
    db.commit()
    db.refresh(line)
    return line