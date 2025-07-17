from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, PKMixin

class Category(Base, PKMixin):
    __tablename__ = "categories"

    name: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    email_list: Mapped[list[str]] = mapped_column(String(255), nullable=False)

    products = relationship("Product", back_populates="category")

    def __repr__(self) -> str:
        return f"<Category {self.name}>"
