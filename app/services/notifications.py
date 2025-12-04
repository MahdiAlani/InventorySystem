from datetime import date, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.enums import PackageStatus
from app.models.package import Package
from app.core.utils import send_email
from app.models.product import Product
from app.models.lot import Lot
from app.models.department import Department


def _parse_emails(raw: str | list[str] | None) -> list[str]:
    """Normalize department email configuration to a list of email strings.

    Accepts either:
    - a JSON list of emails (preferred storage in Department.email_list), or
    - a comma/newline separated string (legacy), or
    - None/empty.
    """
    if not raw:
        return []

    parts: list[str] = []
    if isinstance(raw, list):
        for token in raw:
            if token is None:
                continue
            cleaned = str(token).strip()
            if cleaned:
                parts.append(cleaned)
        return parts

    # Fallback: parse comma/newline separated string
    for token in raw.replace("\n", ",").split(","):
        cleaned = token.strip()
        if cleaned:
            parts.append(cleaned)
    return parts


def notify_daily_expiry_digest(db: Session) -> None:
    """Send a single 09:00 digest per department for expired and expiring packages.

    - Expired: packages that were still marked stock with expiration_date <= today.
    - Expiring soon: packages in stock with expiration_date in (today, today+30].
    After sending, mark expired packages as PackageStatus.expired to avoid repeats.
    """
    today = date.today()
    soon_cutoff = today + timedelta(days=30)

    # Expired in-stock packages (to be marked expired after notification)
    expired_q = (
        db.query(Package)
        .join(Lot, Package.lot_id == Lot.id)
        .join(Product, Lot.product_id == Product.id)
        .outerjoin(Department, Product.department_id == Department.id)
        .filter(
            Package.status == PackageStatus.stock,
            Package.expiration_date.is_not(None),
            Package.expiration_date <= today,
        )
    )
    expired_pkgs: list[Package] = expired_q.all()

    # Expiring soon in-stock packages
    expiring_q = (
        db.query(Package)
        .join(Lot, Package.lot_id == Lot.id)
        .join(Product, Lot.product_id == Product.id)
        .outerjoin(Department, Product.department_id == Department.id)
        .filter(
            Package.status == PackageStatus.stock,
            Package.units_remaining > 0,
            Package.expiration_date.is_not(None),
            Package.expiration_date > today,
            Package.expiration_date <= soon_cutoff,
        )
    )
    expiring_pkgs: list[Package] = expiring_q.all()

    if not expired_pkgs and not expiring_pkgs:
        return

    # Group per department to send a single email each
    from collections import defaultdict

    def dept_key_for(pkg: Package) -> int | None:
        prod = pkg.lot.product
        return prod.department_id

    by_dept_expired: dict[int | None, list[Package]] = defaultdict(list)
    by_dept_expiring: dict[int | None, list[Package]] = defaultdict(list)
    for p in expired_pkgs:
        by_dept_expired[dept_key_for(p)].append(p)
    for p in expiring_pkgs:
        by_dept_expiring[dept_key_for(p)].append(p)

    processed_expired: list[Package] = []

    for dept_id in set(list(by_dept_expired.keys()) + list(by_dept_expiring.keys())):
        expired_list = by_dept_expired.get(dept_id, [])
        expiring_list = by_dept_expiring.get(dept_id, [])

        # Resolve recipients
        recipients: list[str] = []
        dept = None
        if dept_id is not None:
            dept = db.get(Department, dept_id)
            if dept:
                recipients = _parse_emails(dept.email_list)

        if not recipients:
            continue  # skip departments with no recipients

        # Build body
        dept_name = dept.name if dept else "Unassigned"
        lines: list[str] = []
        
        if expired_list:
            lines.append(f"You have {len(expired_list)} expired package(s):\n")
            # Group by product/lot for readability
            from collections import defaultdict as dd
            grp: dict[tuple[str, str], list[Package]] = dd(list)
            for p in expired_list:
                prod = p.lot.product
                grp[(prod.name, p.lot.serial)].append(p)
            for (prod_name, lot_serial), items in sorted(grp.items()):
                for pkg in items:
                    exp = pkg.expiration_date.isoformat() if pkg.expiration_date else ""
                    lines.append(f"  - {prod_name}, Lot {lot_serial}, Package {pkg.barcode}, Expired {exp}")
            lines.append("")
            
        if expiring_list:
            lines.append(f"You have {len(expiring_list)} package(s) expiring within 30 days:\n")
            from collections import defaultdict as dd
            grp2: dict[tuple[str, str], list[Package]] = dd(list)
            for p in expiring_list:
                prod = p.lot.product
                grp2[(prod.name, p.lot.serial)].append(p)
            for (prod_name, lot_serial), items in sorted(grp2.items()):
                for pkg in items:
                    exp = pkg.expiration_date.isoformat() if pkg.expiration_date else ""
                    lines.append(f"  - {prod_name}, Lot {lot_serial}, Package {pkg.barcode}, Expires {exp}")

        subject = f"[Inventory] Expiration Alert - {dept_name}"
        body = "\n".join(lines)

        try:
            send_email(recipients, subject, body)
        except Exception as exc:
            print(f"Error sending expiry email for department {dept_id}: {exc}")
        else:
            # For successfully sent emails, mark expired packages as expired
            for p in expired_list:
                p.status = PackageStatus.expired
            processed_expired.extend(expired_list)

    if processed_expired:
        db.commit()


def notify_daily_low_stock(db: Session) -> None:
    """Send a single 09:00 digest per department listing products at/below threshold.

    Uses unopened package count (full, unreserved) to compare against reorder_threshold.
    """
    products = db.query(Product).all()

    # Compute unopened counts per product
    unopened_by_product: dict[int, int] = {}
    for product in products:
        if (product.reorder_threshold or 0) <= 0:
            continue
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
        if unopened_count <= (product.reorder_threshold or 0):
            unopened_by_product[product.id] = unopened_count

    if not unopened_by_product:
        return

    # Group per department
    from collections import defaultdict
    dept_products: dict[int | None, list[Product]] = defaultdict(list)
    for p in products:
        if p.id in unopened_by_product:
            dept_products[p.department_id].append(p)

    today = date.today().isoformat()
    for dept_id, prods in dept_products.items():
        recipients: list[str] = []
        dept = None
        if dept_id is not None:
            dept = db.get(Department, dept_id)
            if dept:
                recipients = _parse_emails(dept.email_list)
        if not recipients:
            continue

        dept_name = dept.name if dept else "Unassigned"
        lines: list[str] = []
        lines.append(f"You have {len(prods)} product(s) at or below reorder threshold:\n")
        
        for p in sorted(prods, key=lambda x: x.name.lower()):
            count = unopened_by_product.get(p.id, 0)
            lines.append(f"  - {p.name} (Ref: {p.ref})")
            lines.append(f"    Stock: {count}, Threshold: {p.reorder_threshold}")
            lines.append("")
        
        subject = f"[Inventory] Low Stock Alert - {dept_name}"
        body = "\n".join(lines)
        try:
            send_email(recipients, subject, body)
        except Exception as exc:
            print(f"Error sending low stock email for department {dept_id}: {exc}")