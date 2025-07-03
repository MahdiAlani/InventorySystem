from datetime import datetime
from sqlalchemy import Integer, String, ForeignKey, CheckConstraint, UniqueConstraint, Enum, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, PKMixin, TimestampMixin
from app.models.enums import PackageStatus


class Package(Base, PKMixin, TimestampMixin):
    __tablename__ = "packages"

    code:                Mapped[str]             = mapped_column(String(150), nullable=False)
    units_remaining:     Mapped[int]             = mapped_column(Integer, nullable=False)
    lot_id:              Mapped[int]             = mapped_column(ForeignKey("lots.id", ondelete="RESTRICT"), index=True, nullable=False)
    storage_location_id: Mapped[int]             = mapped_column(ForeignKey("storage_locations.id", ondelete="RESTRICT"), nullable=False)
    status:              Mapped[PackageStatus]   = mapped_column(Enum(PackageStatus, name="package_status"), nullable=False, default=PackageStatus.stock)
    reserved_by_id:      Mapped[int|None]        = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    reserved_at:         Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    
    __table_args__ = (
        CheckConstraint("units_remaining >= 0", name="package_units_nonneg"),
        UniqueConstraint("lot_id", "code", name="uq_package_lot_code"),
        Index("ix_pkg_status_reserved", "status", "reserved_by_id")
    )

    lot               = relationship("Lot", back_populates="packages")
    transaction_lines = relationship("TransactionLine", back_populates="package")
    reserved_by       = relationship("User", back_populates="packages")
    storage_location  = relationship("StorageLocation", back_populates="packages")

    def __repr__(self) -> str:
        return f"<Package {self.code}>"