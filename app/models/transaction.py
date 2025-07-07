from sqlalchemy import Text, ForeignKey, Enum, CheckConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, PKMixin, TimestampMixin
from app.models.enums import TxType, TransactionStatus


class Transaction(Base, PKMixin, TimestampMixin):
    __tablename__ = "transactions"

    type:              Mapped[TxType]   = mapped_column(Enum(TxType, name="txn_type"), nullable=False, index=True)
    user_id:           Mapped[int]      = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    note:              Mapped[str | None] = mapped_column(Text)
    status:            Mapped[TransactionStatus] = mapped_column(Enum(TransactionStatus, name="txn_status"), nullable=False, index=True)

    __table_args__ = (
        Index("ix_transaction_created_at", "created_at"),
    )

    user = relationship("User", back_populates="transactions")
    transaction_lines = relationship("TransactionLine", back_populates="transaction", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Transaction {self.type.value} {self.note}>"
