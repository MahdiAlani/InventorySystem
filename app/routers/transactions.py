from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import date
from zoneinfo import ZoneInfo

from app.db.sqlite import get_db
from app.schemas.transaction import TransactionRead
from app.models.enums import TxType
from app.services.transactions import list_transactions as list_transactions_service, get_transaction as get_transaction_service
from app.models.transaction import Transaction

router = APIRouter(prefix="/transactions", tags=["transactions"])

# ---------------------------------------------------------------------------
# List transactions
# ---------------------------------------------------------------------------

# NOTE: The original lightweight endpoint returned basic TransactionRead models.
# For the dashboard we need richer information (product, lot, user, qty, uom, etc.).
# Instead of creating a brand-new endpoint, we extend this one with an optional
# *detailed* flag. When *detailed* is true the endpoint returns a list of
# dictionaries ready for consumption by the web dashboard table. Otherwise we
# fall back to the original behaviour to avoid breaking existing API clients.


@router.get("")
def list_transactions(
    user_id: int | None = None,
    type: TxType | None = None,
    before: date | None = None,
    after: date | None = None,
    detailed: bool = False,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """List transactions.

    Optional query parameters:
    - **user_id**, **type**, **before**, **after**: filtering (unchanged)
    - **detailed**: when true, return enriched objects used by the dashboard
    - **limit/offset**: simple pagination support (applies to detailed mode)
    """

    # Fast path – original behaviour
    if not detailed:
        return list_transactions_service(user_id, type, before, after, db)[
            offset : offset + limit
        ]

    # ---------------------------------------------------------------------
    # Detailed mode
    # ---------------------------------------------------------------------

    from sqlalchemy.orm import joinedload
    from app.models.transaction_line import TransactionLine
    from app.models.package import Package
    from app.models.lot import Lot
    from app.models.product import Product

    q = db.query(Transaction).options(
        joinedload(Transaction.user),
        joinedload(Transaction.transaction_lines)
        .joinedload(TransactionLine.package)
        .joinedload(Package.lot)
        .joinedload(Lot.product)
        .joinedload(Product.uom),
    )

    if user_id:
        q = q.filter(Transaction.user_id == user_id)
    if type:
        q = q.filter(Transaction.type == type)
    if before:
        q = q.filter(Transaction.created_at <= before)
    if after:
        q = q.filter(Transaction.created_at >= after)

    total = q.count()

    # Order by newest first
    q = q.order_by(Transaction.created_at.desc())

    # Pagination
    q = q.offset(offset).limit(limit)

    txs = q.all()

    rows: list[dict] = []

    for tx in txs:
        # We flatten each *transaction line* into its own row so quantities are
        # explicit. Alternatively aggregate, but the front-end expects per-line.
        for line in tx.transaction_lines:
            pkg = line.package
            lot = pkg.lot
            product = lot.product
            rows.append(
                {
                    "id": tx.id,
                    "type": tx.type.value,
                    "created_at": tx.created_at.astimezone(ZoneInfo("Europe/London")),
                    "product": {
                        "name": product.name,
                    },
                    "lot": {
                        "code": lot.serial,
                    },
                    "user": {
                        "first_name": tx.user.first_name if hasattr(tx.user, "first_name") else "",
                        "last_name": tx.user.last_name if hasattr(tx.user, "last_name") else "",
                    },
                    "quantity": abs(line.quantity_change),
                    "unit_of_measure": {
                        "label": product.uom.label,
                    },
                }
            )

    return {
        "transactions": rows,
        "total": total,
        "offset": offset,
        "limit": limit,
    }

# Get a transaction
@router.get("/{transaction_id}", response_model=TransactionRead)
def get_transaction(transaction_id: int, db: Session = Depends(get_db)):
    return get_transaction_service(transaction_id, db)
