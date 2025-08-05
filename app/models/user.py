from sqlalchemy import String, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, PKMixin
from app.models.enums import UserRole

class User(Base, PKMixin, TimestampMixin):
    __tablename__ = "users"

    email:           Mapped[str]      = mapped_column(String(255), unique=True, index=True, nullable=False)
    first_name:      Mapped[str]      = mapped_column(String(64), nullable=False)
    last_name:       Mapped[str]      = mapped_column(String(64), nullable=False)
    password_hash:   Mapped[str]      = mapped_column(String(255), nullable=False)
    role:            Mapped[UserRole] = mapped_column(Enum(UserRole, name="user_roles"), nullable=False, default=UserRole.user)

    transactions = relationship("Transaction", back_populates="user")
    packages = relationship("Package", back_populates="reserved_by", foreign_keys="[Package.reserved_by_id]")

    def __repr__(self) -> str:
        return f"<User {self.email}>"
    
    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"