from datetime import date
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.enums import PackageStatus
from app.models.package import Package
from app.core.utils import send_email
from app.models.product import Product
from app.models.lot import Lot


def _parse_emails(raw: str | None) -> list[str]:
    """Return list of trimmed email addresses from a comma-/newline-separated string."""
    if not raw:
        return []
    parts: list[str] = []
    for token in raw.replace("\n", ",").split(","):
        cleaned = token.strip()
        if cleaned:
            parts.append(cleaned)
    return parts


def notify_expired_lots(db: Session) -> None:
    """Mark expired *packages* as `expired` and send notification emails.

    The function is idempotent: only packages currently in *stock* and whose
    expiry date has passed trigger a notification; once processed they are
    moved to `expired` status so subsequent runs skip them.
    """

    today = date.today()

    # Select packages in stock whose expiry date is today or before.
    expired_pkgs: list[Package] = (
        db.query(Package)
        .filter(Package.status == PackageStatus.stock)
        .filter(Package.expiration_date.is_not(None))
        .filter(Package.expiration_date <= today)
        .all()
    )

    if not expired_pkgs:
        return

    # Group packages by (product, lot) for coherent emails.
    from collections import defaultdict

    grouped: dict[tuple[int, int], list[Package]] = defaultdict(list)
    for pkg in expired_pkgs:
        grouped[(pkg.lot.product_id, pkg.lot_id)].append(pkg)

    for (product_id, lot_id), pkgs in grouped.items():
        product: Product = pkgs[0].lot.product  # shared across group
        lot_serial: str = pkgs[0].lot.serial

        emails: list[str] = []
        if product.department:
            emails = _parse_emails(product.department.email_list)

        if not emails:
            continue  # No recipients configured – skip

        package_lines = "\n".join(p.barcode for p in pkgs)
        subjet_exp = pkgs[0].expiration_date.isoformat() if pkgs[0].expiration_date else "Unknown"
        subject = f"[Inventory] Lot {lot_serial} of {product.name} has expired"
        body = (
            f"Product: {product.name}\n"
            f"Lot: {lot_serial}\n"
            f"Expiry date: {subjet_exp}\n\n"
            f"The following package barcodes are now expired:\n{package_lines}\n\n"
            "Please ensure they are removed from circulation."
        )

        try:
            send_email(emails, subject, body)
        except Exception as exc:
            print(f"Error sending expiry email for lot {lot_id}: {exc}")
            continue

        # Mark processed packages as expired
        for p in pkgs:
            p.status = PackageStatus.expired

    db.commit()


def notify_low_stock(db: Session, product: Product) -> None:
    """Send notification when product stock falls below reorder threshold.
    
    This is called after stock movements that reduce available units.
    """
    if product.reorder_threshold <= 0:
        return  # Skip if threshold not configured

    # Count total available units (unopened packages)
    unopened_count: int = (
        db.query(func.count(Package.id))
        .join(Lot, Package.lot_id == Lot.id)
        .filter(
            Lot.product_id == product.id,
            Package.status == PackageStatus.stock,
            Package.reserved_by_id.is_(None),
            Package.units_remaining == product.units_per_package,
        )
        .scalar()
        or 0
    )

    if unopened_count > product.reorder_threshold:
        return  # Still above threshold

    emails: list[str] = []
    if product.department:
        emails = _parse_emails(product.department.email_list)

    if not emails:
        return  # No recipients configured

    subject = f"[Inventory] Low stock alert for {product.name}"
    body = (
        f"Product: {product.name}\n"
        f"Reference: {product.ref}\n"
        f"Current unopened packages: {unopened_count}\n"
        f"Reorder threshold: {product.reorder_threshold}\n\n"
        "Please reorder this product soon."
    )

    try:
        send_email(emails, subject, body)
    except Exception as exc:
        print(f"Error sending low stock email for product {product.id}: {exc}") 