from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, PKMixin, TimestampMixin

class StorageLocation(Base, PKMixin, TimestampMixin):
    __tablename__ = "storage_locations"

    name: Mapped[str]   = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=True)

    __table_args__ = (UniqueConstraint("name", name="uq_storage_location_name"),)

    packages = relationship("Package", back_populates="storage_location")
    lots = relationship("Lot", back_populates="storage_location")
    
    def __repr__(self) -> str:
        return f"<Location {self.name}>"