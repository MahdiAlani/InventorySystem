from sqlalchemy import String, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, PKMixin

class Item(Base, PKMixin, TimestampMixin):        # ← renamed
    __tablename__ = "items"

    item_code: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(
        String(128), nullable=False
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    supplier: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    reorder_threshold: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    storage_temperature: Mapped[str | None] = mapped_column(
        String(16), nullable=True
    )

    lots = relationship("Lot", back_populates="item", cascade="all, delete-orphan")


    def __repr__(self) -> str:
        return f"<Item {self.item_code} ({self.name})>"
