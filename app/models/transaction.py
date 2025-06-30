from datetime import datetime

from sqlalchemy import Integer, Text, DateTime, ForeignKey, Enum, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.models.base import Base, PKMixin
from app.models.enums import TxType


class Transaction(Base, PKMixin):
    __tablename__ = "transactions"

    timestamp:         Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    user_id:           Mapped[int]      = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    lot_id:            Mapped[int]      = mapped_column(ForeignKey("lots.id",  ondelete="RESTRICT"), index=True, nullable=False)
    package_id:        Mapped[int | None]= mapped_column(ForeignKey("packages.id", ondelete="RESTRICT"))
    location_id:       Mapped[int]      = mapped_column(ForeignKey("storage_locations.id", ondelete="RESTRICT"), nullable=False)

    type:              Mapped[TxType]   = mapped_column(Enum(TxType, name="txn_type"), nullable=False, index=True)
    quantity_change:   Mapped[int]      = mapped_column(Integer, nullable=False)
    note:              Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint("quantity_change <> 0", name="txn_quantity_nonzero"),
    )

    user      = relationship("User", back_populates="transactions")
    lot       = relationship("Lot", back_populates="transactions")
    package   = relationship("Package", back_populates="transactions")
    location  = relationship("StorageLocation", back_populates="transactions")

    def __repr__(self) -> str:
        return f"<Txn {self.type.value} {self.quantity_change}>"
