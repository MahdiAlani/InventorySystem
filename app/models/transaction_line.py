from sqlalchemy import Integer, ForeignKey, CheckConstraint, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, PKMixin, TimestampMixin


class TransactionLine(Base, PKMixin, TimestampMixin):
    __tablename__ = "transaction_lines"

    transaction_id:   Mapped[int]     = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), index=True, nullable=False)
    package_id:   Mapped[int]     = mapped_column(ForeignKey("packages.id", ondelete="RESTRICT"), index=True, nullable=False)
    quantity_change:  Mapped[int]     = mapped_column(Integer, nullable=False)
    # When set, this checkout line no longer contributes to the Stability view
    stability_cleared_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("quantity_change <> 0", name="txn_quantity_nonzero"),
    )

    transaction = relationship("Transaction", back_populates="transaction_lines")
    package = relationship("Package", back_populates="transaction_lines")
    
    def __repr__(self) -> str:
        return f"<TransactionLine {self.id}: {self.quantity_change} package={self.package_id}>"
