from datetime import date
from sqlalchemy import (
    String,
    Integer,
    Date,
    Enum,
    ForeignKey,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, PKMixin, TimestampMixin

class Lot(Base, PKMixin, TimestampMixin):
    __tablename__ = "lots"

    # ---- Foreign keys ----
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item = relationship("Item", back_populates="lots")

    transactions = relationship("Transaction", back_populates="lot", cascade="all, delete-orphan")

    # ---- Lot identity ----
    lot_serial: Mapped[int] = mapped_column(Integer, nullable=False)
    barcode_payload: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False
    )

    # ---- Quantities ----
    quantity_received: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_remaining: Mapped[int] = mapped_column(Integer, nullable=False)

    # ---- Dates ----
    expiration_date: Mapped[date] = mapped_column(Date, nullable=False)
    date_received: Mapped[date] = mapped_column(Date, nullable=False)

    # ---- Status ----
    status: Mapped[str] = mapped_column(
        Enum("stock", "in_use", "expired", name="lot_status"),
        nullable=False,
        default="stock",
    )

    # ---- Optional data ----
    invoice_file: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # ---- Constraints ----
    __table_args__ = (
        CheckConstraint(
            "quantity_remaining >= 0 AND quantity_remaining <= quantity_received",
            name="ck_quantity_bounds",
        ),
    )

    # ---- Helper properties ----
    @property
    def is_expired(self) -> bool:
        return date.today() > self.expiration_date

    def __repr__(self) -> str:
        return f"<Lot {self.barcode_payload} ({self.status})>"