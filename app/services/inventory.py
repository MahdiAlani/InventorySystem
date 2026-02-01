from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload
from datetime import datetime, timedelta, timezone

from app.schemas.check_in import CheckInBatch
from app.schemas.check_out import (
    CheckoutRequest,
    CheckoutConfirmRequest,
    CheckoutScanRequest,
    CheckoutScanResponse,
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

# -------------------------------------------------
# Stock utilities
# -------------------------------------------------

def get_stock_level_for_product(product: Product, db: Session) -> int:
    """Calculate stock level for a product based on its threshold type.
    
    If per_unit_threshold is True: returns total units across all unexpired packages (including partially used)
    If per_unit_threshold is False: returns count of unexpired, unopened packages
    
    Args:
        product: The product to calculate stock for
        db: Database session
        
    Returns:
        Stock level as either unit count or package count depending on product.per_unit_threshold
    """
    if product.per_unit_threshold:
        # Count total units across ALL unexpired packages (including partially used)
        from datetime import date
        today = date.today()
        
        total_units = (
            db.query(func.coalesce(func.sum(Package.units_remaining), 0))
            .join(Lot, Package.lot_id == Lot.id)
            .filter(
                Lot.product_id == product.id,
                Package.status == PackageStatus.stock,
                Package.reserved_by_id.is_(None),
                Package.units_remaining > 0,  # Any package with units remaining
                or_(
                    Package.expiration_date.is_(None),
                    Package.expiration_date > today
                )
            )
            .scalar()
        ) or 0
        return int(total_units)
    else:
        # Count unopened, unexpired packages
        from datetime import date
        today = date.today()
        
        package_count = (
            db.query(func.count(Package.id))
            .join(Lot, Package.lot_id == Lot.id)
            .filter(
                Lot.product_id == product.id,
                Package.status == PackageStatus.stock,
                Package.reserved_by_id.is_(None),
                Package.units_remaining == product.units_per_package,
                or_(
                    Package.expiration_date.is_(None),
                    Package.expiration_date > today
                )
            )
            .scalar()
        ) or 0
        return int(package_count)


def list_product_stock(db: Session) -> list[dict]:
    """Return per-product stock summary.

    Each dict contains:
        id                 – product ID
        name               – product name
        ref                – product reference/SKU
        stock_level        – current stock level (units or packages based on per_unit_threshold)
        units_per_package  – units contained in each package
        reorder_threshold  – configured threshold indicating low stock
        per_unit_threshold – whether threshold is unit-based (True) or package-based (False)
    """

    rows: list[dict] = []

    products = db.query(Product).order_by(Product.name.asc()).all()
    for prod in products:
        stock_level = get_stock_level_for_product(prod, db)

        rows.append(
            {
                "id": prod.id,
                "name": prod.name,
                "ref": prod.ref,
                "units_per_package": prod.units_per_package,
                "reorder_threshold": prod.reorder_threshold,
                "stock_level": stock_level,
                "per_unit_threshold": prod.per_unit_threshold,
                # For backwards compatibility, also include unopened count
                "unopened": stock_level if not prod.per_unit_threshold else (
                    db.query(func.count(Package.id))
                    .join(Lot, Package.lot_id == Lot.id)
                    .filter(
                        Lot.product_id == prod.id,
                        Package.status == PackageStatus.stock,
                        Package.reserved_by_id.is_(None),
                        Package.units_remaining == prod.units_per_package,
                    )
                    .scalar() or 0
                ),
            }
        )

    return rows


def list_stock_by_category(db: Session) -> list[dict]:
    """Group stock by category with per-product summaries and flags for UI.

    Returns list of dicts:
      - category_id
      - category_name
      - products: list of { id, name, ref, stock_level, reorder_threshold, per_unit_threshold, expiring, expired }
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
            # Get stock level based on product's threshold type
            stock_level = get_stock_level_for_product(prod, db)

            # Expiring soon: any in-stock package (with remaining units) has an expiration within 30 days (and in the future)
            # Expired: any in-stock package (with remaining units) has expiration_date <= today
            exp_q = (
                db.query(Package.expiration_date)
                .join(Lot, Package.lot_id == Lot.id)
                .filter(
                    Lot.product_id == prod.id,
                    Package.status == PackageStatus.stock,
                    Package.units_remaining > 0,
                    Package.expiration_date.isnot(None),
                )
            )
            dates = [d[0] for d in exp_q.all() if d[0] is not None]
            today = date.today()
            soon = False
            expired_flag = False
            if dates:
                # Compute earliest future expiration
                future_dates = [d for d in dates if d > today]
                if future_dates:
                    earliest_future = min(future_dates)
                    delta = earliest_future - today
                    soon = 0 < delta.days <= 30
                # Any expired in-stock packages
                expired_flag = any(d <= today for d in dates)

            group_products.append(
                {
                    "id": prod.id,
                    "name": prod.name,
                    "ref": prod.ref,
                    "reorder_threshold": prod.reorder_threshold,
                    "stock_level": stock_level,
                    "per_unit_threshold": prod.per_unit_threshold,
                    # For backwards compatibility
                    "unopened": stock_level if not prod.per_unit_threshold else (
                        db.query(func.count(Package.id))
                        .join(Lot, Package.lot_id == Lot.id)
                        .filter(
                            Lot.product_id == prod.id,
                            Package.status == PackageStatus.stock,
                            Package.reserved_by_id.is_(None),
                            Package.units_remaining == prod.units_per_package,
                        )
                        .scalar() or 0
                    ),
                    "expiring": soon,
                    "expired": expired_flag,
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

    # Add products without a category
    uncategorized_products = db.query(Product).filter(Product.category_id.is_(None)).order_by(Product.name.asc()).all()
    if uncategorized_products:
        group_products: list[dict] = []
        for prod in uncategorized_products:
            # Get stock level based on product's threshold type
            stock_level = get_stock_level_for_product(prod, db)

            # Expiring soon: any in-stock package (with remaining units) has an expiration within 30 days (and in the future)
            # Expired: any in-stock package (with remaining units) has expiration_date <= today
            exp_q = (
                db.query(Package.expiration_date)
                .join(Lot, Package.lot_id == Lot.id)
                .filter(
                    Lot.product_id == prod.id,
                    Package.status == PackageStatus.stock,
                    Package.units_remaining > 0,
                    Package.expiration_date.isnot(None),
                )
            )
            dates = [d[0] for d in exp_q.all() if d[0] is not None]
            today = date.today()
            soon = False
            expired_flag = False
            if dates:
                # Compute earliest future expiration
                future_dates = [d for d in dates if d > today]
                if future_dates:
                    earliest_future = min(future_dates)
                    delta = earliest_future - today
                    soon = 0 < delta.days <= 30
                # Any expired in-stock packages
                expired_flag = any(d <= today for d in dates)

            group_products.append(
                {
                    "id": prod.id,
                    "name": prod.name,
                    "ref": prod.ref,
                    "reorder_threshold": prod.reorder_threshold,
                    "stock_level": stock_level,
                    "per_unit_threshold": prod.per_unit_threshold,
                    # For backwards compatibility
                    "unopened": stock_level if not prod.per_unit_threshold else (
                        db.query(func.count(Package.id))
                        .join(Lot, Package.lot_id == Lot.id)
                        .filter(
                            Lot.product_id == prod.id,
                            Package.status == PackageStatus.stock,
                            Package.reserved_by_id.is_(None),
                            Package.units_remaining == prod.units_per_package,
                        )
                        .scalar() or 0
                    ),
                    "expiring": soon,
                    "expired": expired_flag,
                }
            )

        results.append(
            {
                "category_id": None,
                "category_name": "Uncategorized",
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
            
            # Set tracking fields on package creation
            from datetime import datetime, timezone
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
                last_modified_at=datetime.now(timezone.utc),
                last_modified_by_tx_id=batch.id,
                last_modified_reason=f"check-in: created with {units_per_pkg} units",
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

        if getattr(product, "allow_expiration", True):
            # For expiring products, auto-allocate FIFO (as before)
            base_q = _query_available_packages(db).filter(Lot.product_id == line.product_id)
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
                db.add(
                    TransactionLine(
                        transaction=checkout_tx,
                        package=pkg,
                        quantity_change=1 if getattr(product, "packages_only", False) else take_units,
                    )
                )

            if qty_needed > 0:
                raise ValueError(
                    f"Insufficient stock for {product.name}."
                )
        else:
            # For non-expiring products, create a single flexible placeholder line representing
            # the full requested quantity (packages count for packages_only, units otherwise).
            placeholder_pkg = (
                _query_available_packages(db)
                .filter(Lot.product_id == line.product_id)
                .order_by(Package.seq.asc())
                .first()
            )
            if not placeholder_pkg:
                raise ValueError(f"Insufficient stock for {product.name}.")

            # Do NOT reserve the placeholder package to avoid blocking others; this line will
            # be re-assigned/split upon scanning actual packages.
            db.add(
                TransactionLine(
                    transaction=checkout_tx,
                    package=placeholder_pkg,
                    quantity_change=qty_needed,
                )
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
    
    # This prevents the bug where package changes don't persist due to detached objects
    db.expire_all()
    
    # Safety: prevent finalization if any package is expired for products that use expiration
    from datetime import date as _date
    today = _date.today()
    for line in tx.transaction_lines:
        pkg = line.package
        prod = pkg.lot.product
        if getattr(prod, "allow_expiration", True) and pkg.expiration_date is not None:
            if pkg.expiration_date <= today:
                raise ValueError(
                    f"Package {pkg.barcode} is expired and cannot be checked out. Please restart checkout."
                )

    # Go through the transaction lines and deduct the units from the packages
    # Track original units for validation
    original_units = {}
    for line in tx.transaction_lines:
        pkg = line.package
        original_units[pkg.id] = pkg.units_remaining
        
        if getattr(pkg.lot.product, "packages_only", False):
            # For packages-only, the line quantity_change is recorded as 1 per package
            # so consume the whole package
            pkg.units_remaining = 0
        else:
            pkg.units_remaining -= line.quantity_change
        
        # Validate immediately after decrement
        if pkg.units_remaining < 0:
            db.rollback()
            raise ValueError(
                f"Package {pkg.barcode} would have negative units "
                f"({pkg.units_remaining}). Original: {original_units[pkg.id]}, "
                f"Deduct: {line.quantity_change}"
            )

        # Clear reservation
        pkg.reserved_by_id = None
        pkg.reserved_at = None
        
        # Set tracking fields for debugging
        from datetime import datetime, timezone
        pkg.last_modified_at = datetime.now(timezone.utc)
        pkg.last_modified_by_tx_id = tx.id
        pkg.last_modified_reason = f"checkout: deducted {line.quantity_change} units"
    
    # Flush all package changes to database immediately
    # This ensures changes are written before we update transaction status
    db.flush()

    # Update the transaction status to completed now that mutations succeeded
    tx.status = TransactionStatus.completed
    
    # Flush status change as well
    db.flush()

    # Commit all changes atomically
    db.commit()
    
    # CRITICAL: expire_all() clears the session cache to prevent refresh() from
    # loading stale relationship data that would overwrite our package updates
    db.expire_all()
    
    # Now safely refresh only the transaction object
    db.refresh(tx)
    
    # Post-commit verification: ensure all packages were updated correctly
    import logging
    logger = logging.getLogger(__name__)
    for line in tx.transaction_lines:
        db.refresh(line.package)
        expected = original_units[line.package.id] - line.quantity_change
        if getattr(line.package.lot.product, "packages_only", False):
            expected = 0
        
        if line.package.units_remaining != expected:
            logger.error(
                f"INTEGRITY ERROR in TX #{tx.id}: Package {line.package.barcode} "
                f"has {line.package.units_remaining} units but should have {expected}. "
                f"Original: {original_units[line.package.id]}, Deducted: {line.quantity_change}"
            )
            # This is a critical error that should trigger alerts

    return tx

# Check-out helpers

def _query_available_packages(db: Session):
    """Base query for packages that are in-stock and not reserved."""
    # Exclude expired packages for products that use expiration dates.
    # Allow packages for products that do not use expiration (allow_expiration == False)
    # or where an expiration date is not set.
    # Use local calendar date for comparisons to match other expiry logic
    from datetime import date as _date
    today = _date.today()
    return (
        db.query(Package)
        .join(Lot, Package.lot_id == Lot.id)
        .join(Product, Lot.product_id == Product.id)
        .filter(
            Package.status == PackageStatus.stock,
            Package.units_remaining > 0,
            Package.reserved_by_id.is_(None),
            # Keep only non-expired when expiration is applicable
            or_(
                Product.allow_expiration.is_(False),
                Package.expiration_date.is_(None),
                Package.expiration_date > today,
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
# Dashboard expiry/expiring alerts helpers
# -------------------------------------------------

def get_dashboard_expiry_alerts(db: Session) -> dict:
    """Compute counts for expired and expiring-soon items for dashboard banners.

        Returns dict:
            - expired_stock_count: number of in-stock, non-empty packages whose expiration_date <= today
            - expired_stability_count: number of packages with in-use stability that has expired
            - expiring_stock_count: number of in-stock, non-empty packages expiring within next 7 days
    """
    from datetime import date as _date, timedelta as _timedelta

    today = _date.today()

    # Expired stock packages
    expired_stock_count = (
        db.query(Package)
        .join(Lot, Package.lot_id == Lot.id)
        .join(Product, Lot.product_id == Product.id)
        .filter(Package.status == PackageStatus.stock)
        .filter(Package.units_remaining > 0)
        .filter(Package.expiration_date.isnot(None))
        .filter(Package.expiration_date <= today)
        .count()
    )

    # Expiring soon stock packages (strictly > today, within 7 days)
    expiring_stock_count = (
        db.query(Package)
        .join(Lot, Package.lot_id == Lot.id)
        .join(Product, Lot.product_id == Product.id)
        .filter(Package.status == PackageStatus.stock)
        .filter(Package.units_remaining > 0)
        .filter(Package.expiration_date.isnot(None))
        .filter(Package.expiration_date > today)
        .filter(Package.expiration_date <= (today + _timedelta(days=7)))
        .count()
    )

    # Expired in-use stability: completed checkout lines for products with stability where
    # min(package expiry, checkout_date + stability_days) <= today and not cleared.
    from app.models.enums import TxType, TransactionStatus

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

    expired_stability_pkg_ids: set[int] = set()
    for line, tx, pkg, lot, prod in lines_q.all():
        start_date = tx.created_at.date() if hasattr(tx.created_at, "date") else today
        stability_expires = start_date + _timedelta(days=prod.product_stability or 0)
        if pkg.expiration_date is not None:
            # Earliest of package expiry and computed stability
            stability_expires = min(stability_expires, pkg.expiration_date)
        if stability_expires <= today:
            expired_stability_pkg_ids.add(pkg.id)

    return {
        "expired_stock_count": int(expired_stock_count or 0),
        "expired_stability_count": int(len(expired_stability_pkg_ids)),
        "expiring_stock_count": int(expiring_stock_count or 0),
    }


# -------------------------------------------------
# Scan-based allocation for non-expiring products (and general targeted picking)
# -------------------------------------------------

def apply_scan_to_checkout(db: Session, user: User, req: CheckoutScanRequest) -> CheckoutScanResponse:
    """Allocate units from a specifically scanned package for a pending checkout.

    Rules:
    - Checkout must be pending and belong to the user.
    - Package must belong to the requested product and be available.
    - For packages_only products, a single scan allocates the whole package (as 1 unit at product level).
    - For unit-based products, allocate up to the requested units but not exceeding the package's remaining units
      minus any units already allocated on this checkout from the same package.
    - Creates or updates a TransactionLine on the pending checkout.
    """
    # Validate checkout
    tx: Transaction | None = db.get(Transaction, req.checkout_id)
    if not tx or tx.type != TxType.check_out:
        raise NotFoundError("Checkout not found")
    if tx.status != TransactionStatus.pending:
        raise ValueError("Checkout is not pending")
    if tx.user_id != user.id:
        raise ValueError("Checkout belongs to a different user")

    # Validate product
    product: Product | None = db.get(Product, req.product_id)
    if not product:
        raise NotFoundError("Product not found")

    # Find package by barcode
    pkg: Package | None = db.query(Package).filter(Package.barcode == req.barcode).one_or_none()
    if not pkg:
        raise NotFoundError("Package not found")
    if pkg.lot.product_id != product.id:
        raise ValueError("Scanned package is not for the requested product")

    # Check availability constraints
    from datetime import date as _date
    today = _date.today()
    if pkg.status != PackageStatus.stock:
        raise ValueError("Package not in stock")
    if pkg.units_remaining <= 0:
        raise ValueError("No units remaining in package")
    # Check if package is expired - regardless of product's allow_expiration setting
    if pkg.expiration_date is not None and pkg.expiration_date <= today:
        raise ValueError("Package is expired and cannot be checked out")
    if pkg.reserved_by_id and pkg.reserved_by_id != user.id:
        raise ValueError("Package is reserved by another user")

    # For non-expiring products, keep a flexible placeholder line representing remaining required.
    # On each scan, convert part of that placeholder into a concrete reserved line and reduce the placeholder.
    placeholder_line = None
    if not getattr(product, "allow_expiration", True):
        for ln in tx.transaction_lines:
            if ln.package and ln.package.lot and ln.package.lot.product_id == product.id:
                # Placeholder is identified as an unreserved package reference for a non-expiring product
                if ln.package.reserved_by_id is None:
                    placeholder_line = ln
                    break

    # Determine how many units to allocate for this scan
    packages_only = getattr(product, "packages_only", False)

    # Existing line for this package within the checkout, if any (post placeholder handling)
    existing_line = next((ln for ln in tx.transaction_lines if ln.package_id == pkg.id), None)
    # Identify if the existing_line is just the flexible placeholder (non-expiring, unreserved)
    existing_is_placeholder = False
    if existing_line is not None and not getattr(product, "allow_expiration", True):
        if existing_line.package and existing_line.package.reserved_by_id is None:
            existing_is_placeholder = True

    if packages_only:
        if existing_line is not None and not existing_is_placeholder:
            raise ValueError("This package has already been allocated in this checkout")
        take_units = pkg.units_remaining  # whole package
        qty_change = 1
        # Reserve the scanned package
        pkg.reserved_by_id = user.id
        pkg.reserved_at = datetime.utcnow()

        # Upsert: create a concrete line or repurpose the placeholder
        if existing_line is None:
            db.add(TransactionLine(transaction=tx, package=pkg, quantity_change=qty_change))
            # Reduce or remove the placeholder representing remaining packages to pick
            if not getattr(product, "allow_expiration", True) and placeholder_line is not None:
                if placeholder_line.quantity_change <= 1:
                    db.delete(placeholder_line)
                else:
                    placeholder_line.quantity_change = placeholder_line.quantity_change - 1
        else:
            # existing_is_placeholder must be True here; convert placeholder to concrete for this scan
            if existing_is_placeholder and not getattr(product, "allow_expiration", True):
                original_required = placeholder_line.quantity_change if placeholder_line is not None else 1
                # This placeholder line now represents the scanned package
                if placeholder_line is not None:
                    placeholder_line.quantity_change = 1
                # If there is leftover required, create a new placeholder on another package
                leftover = max(0, original_required - 1)
                if leftover > 0:
                    next_pkg = (
                        _query_available_packages(db)
                        .filter(Lot.product_id == product.id)
                        .filter(Package.id != pkg.id)
                        .order_by(Package.seq.asc())
                        .first()
                    )
                    if not next_pkg:
                        db.rollback()
                        raise ValueError("Insufficient stock to satisfy remaining requirement")
                    db.add(TransactionLine(transaction=tx, package=next_pkg, quantity_change=leftover))
    else:
        # For non-expiring unit-based products, scanning the same package twice is not allowed.
        if existing_line is not None and not existing_is_placeholder:
            raise ValueError("This package has already been allocated in this checkout")
        already_alloc = 0  # we forbid duplicates, so no prior allocation on this package
        can_allocate = max(0, pkg.units_remaining - already_alloc)
        if can_allocate <= 0:
            raise ValueError("No units left to allocate from this package")
        # Also cap by remaining required from the placeholder if present
        remaining_required = placeholder_line.quantity_change if placeholder_line is not None else None
        req_units = max(1, req.requested_units)
        take_units = min(req_units, can_allocate, (remaining_required if remaining_required is not None else req_units))
        qty_change = take_units

        # Reserve package to the user if not already reserved
        pkg.reserved_by_id = user.id
        pkg.reserved_at = datetime.utcnow()

        # Upsert transaction line on checkout
        if existing_line is None:
            # Create a concrete line for this scanned package
            db.add(
                TransactionLine(
                    transaction=tx,
                    package=pkg,
                    quantity_change=qty_change,
                )
            )
        else:
            if existing_is_placeholder:
                # Repurpose the placeholder as the concrete allocation for this scan
                original_required = placeholder_line.quantity_change
                placeholder_line.quantity_change = qty_change
                # Make the placeholder line concrete by pointing it to the scanned package
                placeholder_line.package = pkg
                # For any leftover requirement, create a new placeholder on another available package
                leftover = original_required - qty_change
                if leftover > 0:
                    # find a different available package for this product to attach the placeholder to
                    next_pkg = (
                        _query_available_packages(db)
                        .filter(Lot.product_id == product.id)
                        .filter(Package.id != pkg.id)
                        .order_by(Package.seq.asc())
                        .first()
                    )
                    if not next_pkg:
                        db.rollback()
                        raise ValueError("Insufficient stock to satisfy remaining requirement")
                    db.add(TransactionLine(transaction=tx, package=next_pkg, quantity_change=leftover))
            else:
                # Create a new concrete line
                db.add(TransactionLine(transaction=tx, package=pkg, quantity_change=qty_change))

        # Reduce or remove the placeholder only when we added a separate concrete line.
        if not getattr(product, "allow_expiration", True) and not existing_is_placeholder:
            if placeholder_line is None:
                db.rollback()
                raise ValueError("No remaining units required for this product in this checkout")
            if qty_change >= placeholder_line.quantity_change:
                db.delete(placeholder_line)
            else:
                placeholder_line.quantity_change = placeholder_line.quantity_change - qty_change

    db.commit()
    # Ensure we have fresh view of lines
    db.refresh(tx)

    # Compute total allocated units for this product in this checkout, excluding flexible placeholders
    # Use DB queries to avoid stale relationship cache
    from sqlalchemy import func as _func
    if getattr(product, "packages_only", False) and getattr(product, "allow_expiration", True) is False:
        # Count reserved concrete lines (one per scanned package)
        total_units = (
            db.query(_func.count(TransactionLine.id))
            .join(Package, TransactionLine.package_id == Package.id)
            .join(Lot, Package.lot_id == Lot.id)
            .filter(TransactionLine.transaction_id == tx.id)
            .filter(Lot.product_id == product.id)
            .filter(Package.reserved_by_id == user.id)
            .scalar()
            or 0
        )
    else:
        q = (
            db.query(_func.coalesce(_func.sum(TransactionLine.quantity_change), 0))
            .join(Package, TransactionLine.package_id == Package.id)
            .join(Lot, Package.lot_id == Lot.id)
            .filter(TransactionLine.transaction_id == tx.id)
            .filter(Lot.product_id == product.id)
        )
        if getattr(product, "allow_expiration", True) is False:
            # Exclude placeholders (unreserved)
            q = q.filter(Package.reserved_by_id.isnot(None))
        total_units = int(q.scalar() or 0)

    # Build response
    allocated = {
        "package_id": pkg.id,
        "barcode": pkg.barcode,
        "lot_id": pkg.lot_id,
        "units_to_pick": 1 if packages_only else take_units,
    }
    return CheckoutScanResponse(
        checkout_id=tx.id,
        product_id=product.id,
        allocated=allocated,
        total_units_for_product=total_units,
    )