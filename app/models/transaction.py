from sqlalchemy import (
    Integer,
    Enum,
    ForeignKey,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, PKMixin, TimestampMixin

class Transaction(Base, PKMixin, TimestampMixin):
    __tablename__ = "transactions"

    # ---- Foreign keys ----
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lot_id: Mapped[int] = mapped_column(
        ForeignKey("lots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    user = relationship("User", back_populates="transactions")
    lot = relationship("Lot", back_populates="transactions")

    transaction_type: Mapped[str] = mapped_column(
        Enum("check_in", "check_out", "adjust", name="transaction_type"),
        nullable=False,
    )
    quantity_change: Mapped[int] = mapped_column(Integer, nullable=False)

    def __repr__(self) -> str:
        return (
            f"<Transaction {self.transaction_type} {self.quantity_change} "
            f"on lot {self.lot_id} by user {self.user_id}>"
        )