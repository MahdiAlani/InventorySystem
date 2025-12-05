from sqlalchemy import String, Integer, Text, ForeignKey, CheckConstraint, Float, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, PKMixin


class Product(Base, PKMixin, TimestampMixin):
    __tablename__ = "products"

    name:              Mapped[str]        = mapped_column(String(200), nullable=False)
    ref:               Mapped[str]        = mapped_column(String(100), nullable=False)
    category_id:       Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), index=True, nullable=True)
    department_id:     Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"), index=True, nullable=True)
    supplier:          Mapped[str]        = mapped_column(String(100), index=True, nullable=False)
    reorder_threshold: Mapped[int]        = mapped_column(Integer, nullable=False, default=0)
    units_per_package: Mapped[int]        = mapped_column(Integer, nullable=False, default=1)
    uom_id:            Mapped[int]        = mapped_column(ForeignKey("unit_of_measures.id", ondelete="RESTRICT"), nullable=False)
    storage_temp:      Mapped[str]        = mapped_column(String(40), nullable=False)
    description:       Mapped[str | None] = mapped_column(Text, nullable=False)
    price:             Mapped[float]      = mapped_column(Float, nullable=False, default=0)
    product_stability: Mapped[int | None] = mapped_column(Integer)
    # If true, this product is handled strictly as whole packages for operations
    packages_only:     Mapped[bool]       = mapped_column(Boolean, nullable=False, default=False)
    # If false, this product does not use/allow an expiration date
    allow_expiration:  Mapped[bool]       = mapped_column(Boolean, nullable=False, default=True)
    # If true, threshold is based on total units across all packages; if false, based on package count
    per_unit_threshold: Mapped[bool]      = mapped_column(Boolean, nullable=False, default=False)
    # Comma-separated list of email addresses to notify when lots for this product expire
    email_list:        Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint("reorder_threshold >= 0", name="item_reorder_nonneg"),
        CheckConstraint("units_per_package >= 1",   name="item_uses_nonneg"),
    )

    category = relationship("Category", back_populates="products")
    department = relationship("Department")
    uom      = relationship("UnitOfMeasure", back_populates="products")
    lots     = relationship("Lot", back_populates="product", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Product {self.name}>"

