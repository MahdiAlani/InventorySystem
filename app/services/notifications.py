from datetime import date
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.lot import Lot
from app.models.enums import PackageStatus
from app.models.package import Package
from app.core.utils import send_email
from app.models.product import Product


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
    """Mark packages of expired lots as *expired* and send notification emails.

    This function is idempotent — each *Lot* is only notified once thanks to the
    `notified` flag. Packages belonging to the lot are also marked as expired so
    they no longer appear in stock queries.
    """

    today = date.today()

    expired_lots: list[Lot] = (
        db.query(Lot)
        .filter(Lot.expiration_date <= today)
        .filter(Lot.notified == False)  # type: ignore
        .all()
    )

    for lot in expired_lots:
        product = lot.product
        emails = _parse_emails(getattr(product, "email_list", None))
        if not emails:
            continue  # No recipients configured – skip

        # Gather affected package barcodes that are still in stock
        active_packages: list[Package] = [
            p for p in lot.packages if p.status == PackageStatus.stock
        ]
        if not active_packages:
            lot.notified = True  # Nothing to notify — mark as done
            continue

        package_lines = "\n".join(p.barcode for p in active_packages)
        subject = f"[Inventory] Lot {lot.serial} of {product.name} has expired"
        body = (
            f"Product: {product.name}\n"
            f"Lot: {lot.serial}\n"
            f"Expiry date: {lot.expiration_date}\n\n"
            f"The following package barcodes are now expired:\n{package_lines}\n\n"
            "Please ensure they are removed from circulation."
        )

        try:
            send_email(emails, subject, body)
        except Exception as exc:
            # Log and skip — we don't retry here to avoid infinite loops
            print(f"Error sending expiry email for lot {lot.id}: {exc}")
            continue

        # Mark packages + lot as expired/notified
        for pkg in active_packages:
            pkg.status = PackageStatus.expired
        lot.notified = True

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

    emails = _parse_emails(product.email_list)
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