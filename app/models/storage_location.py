from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, PKMixin

class StorageLocation(Base, PKMixin):
    __tablename__ = "storage_locations"

    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(100), nullable=False)

    lots = relationship("Lot", back_populates="location")
    transactions = relationship("Transaction", back_populates="location")

    def __repr__(self) -> str:
        return f"<Location {self.code}>"