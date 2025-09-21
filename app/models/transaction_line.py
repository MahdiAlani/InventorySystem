from sqlalchemy import Integer, ForeignKey, CheckConstraint
import sqlalchemy as sa
from datetime import datetime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, PKMixin, TimestampMixin


class TransactionLine(Base, PKMixin, TimestampMixin):
    __tablename__ = "transaction_lines"

    transaction_id:   Mapped[int]     = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), index=True, nullable=False)
    package_id:   Mapped[int]     = mapped_column(ForeignKey("packages.id", ondelete="RESTRICT"), index=True, nullable=False)
    quantity_change:  Mapped[int]     = mapped_column(Integer, nullable=False)
    # For check_out lines: if product has product_stability, the withdrawn units
    # are usable until this timestamp. Null means no stability window tracked.
    stability_expires_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    # When user confirms item removed from circulation
    stability_cleared_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("quantity_change <> 0", name="txn_quantity_nonzero"),
    )

    transaction = relationship("Transaction", back_populates="transaction_lines")
    package = relationship("Package", back_populates="transaction_lines")
    
    def __repr__(self) -> str:
        return f"<TransactionLine {self.id}: {self.quantity_change} package={self.package_id}>"
