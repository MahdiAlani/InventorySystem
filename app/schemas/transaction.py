from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from app.schemas.item import ItemRead
from app.schemas.lot import LotRead
from app.schemas.user import UserRead


# ---------- read ----------
class TransactionRead(BaseModel):
    id: int
    timestamp: datetime
    transaction_type: str                       # check_in, check_out, adjust
    quantity_change: int

    user: Optional[UserRead]
    lot: LotRead
    item: ItemRead

    class Config:
        orm_mode = True
