from sqlalchemy import Integer, String, ForeignKey, CheckConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, PKMixin


class Package(Base, PKMixin):
    __tablename__ = "packages"

    lot_id:          Mapped[int] = mapped_column(ForeignKey("lots.id", ondelete="RESTRICT"), index=True, nullable=False)
    seq:             Mapped[int] = mapped_column(Integer, nullable=False)
    label_code:      Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    uses_remaining:  Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (
        CheckConstraint("seq >= 1", name="package_seq_positive"),
        CheckConstraint("uses_remaining >= 0", name="package_uses_nonneg"),
        Index("uq_package_lot_seq", "lot_id", "seq", unique=True),
    )

    lot         = relationship("Lot", back_populates="packages")
    transactions = relationship("Transaction", back_populates="package")

    def __repr__(self) -> str:
        return f"<Package {self.label_code}>"
