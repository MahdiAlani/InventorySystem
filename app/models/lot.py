from datetime import date

from sqlalchemy import String, Integer, Date, ForeignKey, Enum, CheckConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, PKMixin
from app.models.enums import LotStatus


class Lot(Base, PKMixin, TimestampMixin):
    __tablename__ = "lots"

    serial:               Mapped[str]        = mapped_column(String(100), nullable=False)
    product_id:           Mapped[int]        = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), index=True, nullable=False)
    location_id:          Mapped[int]        = mapped_column(ForeignKey("storage_locations.id", ondelete="RESTRICT"), index=True, nullable=False)
    package_received:     Mapped[int]        = mapped_column(Integer, nullable=False)
    package_remaining:    Mapped[int]        = mapped_column(Integer, nullable=False, index=True)
    date_received:        Mapped[date]       = mapped_column(Date, nullable=False)
    expiration_date:      Mapped[date]       = mapped_column(Date, nullable=False, index=True)
    status:               Mapped[LotStatus]  = mapped_column(Enum(LotStatus, name="lot_status"), nullable=False, default=LotStatus.stock)
    invoice_file:         Mapped[str | None] = mapped_column(String(400))

    __table_args__ = (
        CheckConstraint(
            "package_received >= 0 AND package_remaining >= 0 AND package_remaining <= package_received",
            name="lot_package_bounds",
        ),
        Index("uq_lot_product_serial", "product_id", "serial", unique=True),
        Index("ix_lot_exp_status", "expiration_date", "status"),
    )

    product       = relationship("Product", back_populates="lots")
    location      = relationship("StorageLocation", back_populates="lots")
    packages      = relationship("Package", back_populates="lot", cascade="all, delete-orphan")
    transactions  = relationship("Transaction", back_populates="lot")

    def __repr__(self) -> str:
        return f"<Lot {self.serial}>"
