from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import date

from app.db.sqlite import get_db
from app.schemas.transaction import TransactionRead
from app.models.enums import TxType
from app.services.transactions import list_transactions as list_transactions_service, get_transaction as get_transaction_service

router = APIRouter(prefix="/transactions", tags=["transactions"])

# List transactions
@router.get("", response_model=list[TransactionRead])
def list_transactions(
    user_id: int | None = None,
    type: TxType | None = None,
    before: date | None = None,
    after: date | None = None,
    db: Session = Depends(get_db),
):
    return list_transactions_service(user_id, type, before, after, db)

# Get a transaction
@router.get("/{transaction_id}", response_model=TransactionRead)
def get_transaction(transaction_id: int, db: Session = Depends(get_db)):
    return get_transaction_service(transaction_id, db)
