from datetime import datetime, date
from sqlalchemy import (
    Integer,
    String,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
    Enum,
    DateTime,
    Index,
    Date,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, PKMixin, TimestampMixin
from app.models.enums import PackageStatus


class Package(Base, PKMixin, TimestampMixin):
    __tablename__ = "packages"

    lot_id:             Mapped[int]            = mapped_column(ForeignKey("lots.id", ondelete="RESTRICT"), index=True, nullable=False,)
    seq:                Mapped[int]            = mapped_column(Integer, nullable=False,)
    barcode:            Mapped[str]            = mapped_column(String(150), nullable=False, unique=True, index=True,)
    units_remaining:    Mapped[int]            = mapped_column(Integer, nullable=False)
    storage_location_id:Mapped[int]            = mapped_column(ForeignKey("storage_locations.id", ondelete="RESTRICT"), nullable=False)
    temp_on_arrival:    Mapped[str | None]     = mapped_column(String(40))
    expiration_date:    Mapped[date | None]    = mapped_column(Date, nullable=True, index=True)
    status:             Mapped[PackageStatus]  = mapped_column(Enum(PackageStatus, name="package_status"), nullable=False, default=PackageStatus.stock)
    reserved_by_id:     Mapped[int | None]     = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    reserved_at:        Mapped[datetime | None]= mapped_column(DateTime(timezone=True))
    received_by_id:     Mapped[int | None]     = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    
    last_modified_at:   Mapped[datetime | None]= mapped_column(DateTime(timezone=True), nullable=True, index=True)
    last_modified_by_tx_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL"), nullable=True, index=True)
    last_modified_reason: Mapped[str | None]   = mapped_column(String(200), nullable=True)

    __table_args__ = (
        CheckConstraint("units_remaining >= 0", name="package_units_nonneg"),
        UniqueConstraint("lot_id", "seq", name="uq_package_lot_seq"),
        Index("ix_pkg_status_reserved", "status", "reserved_by_id"),
    )

    lot               = relationship("Lot", back_populates="packages")
    reserved_by       = relationship("User", back_populates="packages", foreign_keys=[reserved_by_id])
    received_by       = relationship("User", foreign_keys=[received_by_id])
    storage_location  = relationship("StorageLocation", back_populates="packages")
    transaction_lines = relationship("TransactionLine", back_populates="package")
    last_modified_by_tx = relationship("Transaction", foreign_keys=[last_modified_by_tx_id])
    
    def __repr__(self) -> str:
        return f"<Package {self.barcode} (Lot {self.lot_id} Seq {self.seq})>"
