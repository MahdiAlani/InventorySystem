from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from datetime import date

from app.db.sqlite import get_db
from app.models.transaction import Transaction
from app.schemas.transaction import TransactionCreate, TransactionUpdate
from app.models.enums import TransactionStatus, TxType
from app.models.user import User
from app.models.transaction_line import TransactionLine
from app.schemas.transaction_line import TransactionLineCreate, TransactionLineRead
from app.models.package import Package
from app.models.lot import Lot


def list_transactions(
    user_id: int | None = None,
    type: TxType | None = None,
    before: date | None = None,
    after: date | None = None,
    db: Session = Depends(get_db),
):
    """List transactions with optional filters by *user_id* or *type*."""
    query = db.query(Transaction)
    if user_id:
        query = query.filter(Transaction.user_id == user_id)
    if type:
        query = query.filter(Transaction.type == type)
    if before:
        query = query.filter(Transaction.created_at <= before)
    if after:
        query = query.filter(Transaction.created_at >= after)
    return query.order_by(Transaction.created_at).all()


def create_transaction(data: TransactionCreate, db: Session = Depends(get_db)):
    """Create a new transaction."""

    # Check if the user exists
    user = db.get(User, data.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    transaction = Transaction(**data.model_dump())
    db.add(transaction)
    try:
        db.commit()
        db.refresh(transaction)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transaction already exists",
        )
    return transaction


def get_transaction(transaction_id: int, db: Session = Depends(get_db)):
    transaction = db.get(Transaction, transaction_id)
    if not transaction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return transaction


def update_transaction(transaction_id: int, data: TransactionUpdate, db: Session = Depends(get_db)):
    """Update a transaction's fields."""
    tx: Transaction | None = db.get(Transaction, transaction_id)
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    payload = data.model_dump(exclude_unset=True)
    for key, value in payload.items():
        setattr(tx, key, value)

    db.commit()
    db.refresh(tx)
    return tx


def delete_transaction(transaction_id: int, db: Session = Depends(get_db)):
    """Delete a transaction and its lines."""
    tx: Transaction | None = db.get(Transaction, transaction_id)
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    db.delete(tx)
    db.commit()
    return {"ok": True}


def revert_transaction(transaction_id: int, db: Session = Depends(get_db)):
    """Revert a transaction's effects and remove it entirely.

    - For check-in: delete packages created by this transaction (only if no later activity), then delete tx
    - For check-out: restore units to packages, then delete tx
    - For adjust: invert quantity changes on packages, then delete tx
    """
    tx: Transaction | None = db.get(Transaction, transaction_id)
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    # Only completed transactions can be reverted (except check_in has special handling)
    if tx.type != TxType.check_in and tx.status != TransactionStatus.completed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot revert: only completed transactions can be reverted",
        )

    if tx.type == TxType.check_in:
        # Ensure packages referenced by this tx have no other lines
        affected_lot_ids: set[int] = set()
        packages_to_delete: list[Package] = []
        for line in tx.transaction_lines:
            pkg: Package = line.package
            other_lines = [l for l in pkg.transaction_lines if l.transaction_id != tx.id]
            if other_lines:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot revert: package {pkg.barcode} has subsequent activity",
                )
            packages_to_delete.append(pkg)
            affected_lot_ids.add(pkg.lot_id)

        db.delete(tx)
        db.flush()

        # Now it's safe to delete the packages that were created by this tx
        for pkg in packages_to_delete:
            db.delete(pkg)

        # Optionally delete now-empty lots
        for lot_id in affected_lot_ids:
            lot = db.get(Lot, lot_id)
            if lot and not lot.packages:
                db.delete(lot)

        db.commit()
        return {"ok": True, "reverted": True}
    
    elif tx.type == TxType.check_out:
        from datetime import datetime, timezone
        for line in tx.transaction_lines:
            pkg: Package = line.package
            pkg.units_remaining += line.quantity_change
            pkg.reserved_by_id = None
            pkg.reserved_at = None
            # Track revert in package history
            pkg.last_modified_at = datetime.now(timezone.utc)
            pkg.last_modified_by_tx_id = tx.id
            pkg.last_modified_reason = f"revert checkout: restored {line.quantity_change} units"
        db.delete(tx)
        db.commit()
        return {"ok": True, "reverted": True}

    else:
        # invert the quantity change
        from datetime import datetime, timezone
        for line in tx.transaction_lines:
            pkg: Package = line.package
            pkg.units_remaining -= line.quantity_change
            # Track revert in package history
            pkg.last_modified_at = datetime.now(timezone.utc)
            pkg.last_modified_by_tx_id = tx.id
            pkg.last_modified_reason = f"revert transaction: adjusted by {-line.quantity_change} units"
        db.delete(tx)
        db.commit()
        return {"ok": True, "reverted": True}

def create_transaction_line(data: TransactionLineCreate, db: Session = Depends(get_db)):
    """Create a new transaction line."""

    # Check if the transaction exists
    transaction = db.get(Transaction, data.transaction_id)
    if not transaction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    transaction_line = TransactionLine(**data.model_dump())
    db.add(transaction_line)
    try:
        db.commit()
        db.refresh(transaction_line)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transaction line already exists",
        )
    return transaction_line

def list_transaction_lines(
    transaction_id: int | None = None,
    package_id: int | None = None,
    before: date | None = None,
    after: date | None = None,
    db: Session = Depends(get_db),
):
    """List transaction lines with optional filters by *transaction_id* or *package_id*."""
    query = db.query(TransactionLine)
    if transaction_id:
        query = query.filter(TransactionLine.transaction_id == transaction_id)
    if package_id:
        query = query.filter(TransactionLine.package_id == package_id)
    if before:
        query = query.filter(TransactionLine.created_at <= before)
    if after:
        query = query.filter(TransactionLine.created_at >= after)
    return query.order_by(TransactionLine.created_at).all()