from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from datetime import date

from app.db.sqlite import get_db
from app.models.transaction import Transaction
from app.schemas.transaction import TransactionCreate
from app.models.enums import TxType
from app.models.user import User
from app.models.transaction_line import TransactionLine
from app.schemas.transaction_line import TransactionLineCreate, TransactionLineRead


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