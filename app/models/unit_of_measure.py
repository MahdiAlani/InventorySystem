from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, PKMixin, TimestampMixin

class UnitOfMeasure(Base, PKMixin, TimestampMixin):
    __tablename__ = "unit_of_measures"

    label: Mapped[str] = mapped_column(String(40), nullable=False)

    __table_args__ = (UniqueConstraint("label", name="uq_uom_label"),)

    products = relationship("Product", back_populates="uom")

    def __repr__(self) -> str:
        return f"<UOM {self.label}>"