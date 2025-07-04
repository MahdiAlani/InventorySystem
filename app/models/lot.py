from datetime import date

from sqlalchemy import String, Integer, Date, ForeignKey, CheckConstraint, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, PKMixin


class Lot(Base, PKMixin, TimestampMixin):
    __tablename__ = "lots"

    serial:               Mapped[str]        = mapped_column(String(100), nullable=False)
    product_id:           Mapped[int]        = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), index=True, nullable=False)
    quantity_remaining:   Mapped[int]        = mapped_column(Integer, nullable=False, index=True)
    storage_location_id:  Mapped[int]        = mapped_column(ForeignKey("storage_locations.id", ondelete="RESTRICT"), nullable=False)
    expiration_date:      Mapped[date]       = mapped_column(Date, nullable=False, index=True)

    __table_args__ = (
        CheckConstraint(
            "quantity_remaining >= 0",
            name="lot_quantity_nonneg",
        ),
        UniqueConstraint("product_id", "serial", name="uq_lot_product_serial"),
        Index("ix_lot_exp_date", "expiration_date"),
    )

    product       = relationship("Product", back_populates="lots")
    storage_location = relationship("StorageLocation", back_populates="lots")
    packages      = relationship("Package", back_populates="lot", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Lot {self.serial}>"
