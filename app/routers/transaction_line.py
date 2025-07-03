from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from datetime import date

from app.db.sqlite import get_db
from app.models.transaction_line import TransactionLine
from app.schemas.transaction_line import TransactionLineCreate, TransactionLineRead, TransactionLineUpdate
from app.models.transaction import Transaction
from app.models.package import Package

router = APIRouter(prefix="/transaction_lines", tags=["transaction_lines"])


@router.get("", response_model=list[TransactionLineRead])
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


@router.post("", response_model=TransactionLineRead, status_code=status.HTTP_201_CREATED)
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


@router.get("/{transaction_line_id}", response_model=TransactionLineRead)
def get_transaction_line(transaction_line_id: int, db: Session = Depends(get_db)):
    transaction_line = db.get(TransactionLine, transaction_line_id)
    if not transaction_line:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction line not found")
    return transaction_line


@router.put("/{transaction_line_id}", response_model=TransactionLineRead)
def update_transaction_line(transaction_line_id: int, data: TransactionLineUpdate, db: Session = Depends(get_db)):
    transaction_line = db.get(TransactionLine, transaction_line_id)
    if not transaction_line:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction line not found")

    # Check if the transaction exists
    if data.transaction_id:
        transaction = db.get(Transaction, data.transaction_id)
        if not transaction:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    
    # Check if the package exists
    if data.package_id:
        package = db.get(Package, data.package_id)
        if not package:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(transaction_line, field, value)

    try:
        db.commit()
        db.refresh(transaction_line)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Transaction line update conflict")
    return transaction_line


@router.delete("/{transaction_line_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction_line(transaction_line_id: int, db: Session = Depends(get_db)):
    transaction_line = db.get(TransactionLine, transaction_line_id)
    if not transaction_line:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction line not found")
    db.delete(transaction_line)
    db.commit() 