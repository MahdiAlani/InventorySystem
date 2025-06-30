from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, PKMixin

class UnitOfMeasure(Base, PKMixin):
    __tablename__ = "unit_of_measures"

    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    label: Mapped[str] = mapped_column(String(40), nullable=False)

    products = relationship("Product", back_populates="uom")

    def __repr__(self) -> str:
        return f"<UOM {self.code}>"