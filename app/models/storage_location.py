from sqlalchemy import String, Float, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, PKMixin

class StorageLocation(Base, PKMixin):
    __tablename__ = "storage_locations"

    name: Mapped[str]   = mapped_column(String(100), nullable=False)
    temperature: Mapped[float] = mapped_column(Float, nullable=False)

    __table_args__ = (UniqueConstraint("name", name="uq_storage_location_name"),)

    packages = relationship("Package", back_populates="storage_location")
    lots = relationship("Lot", back_populates="storage_location")
    
    def __repr__(self) -> str:
        return f"<Location {self.name}>"