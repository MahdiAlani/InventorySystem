from sqlalchemy import String, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, PKMixin

class User(Base, PKMixin, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    first_name: Mapped[str] = mapped_column(
        String(64), nullable=False
    )
    last_name: Mapped[str] = mapped_column(
        String(64), nullable=False
    )
    password_hash: Mapped[str] = mapped_column(
        String(128), nullable=False
    )
    role: Mapped[str] = mapped_column(
        Enum("admin", "user", name="user_roles"),
        nullable=False,
        default="user"
    )

    def __repr__(self) -> str:
        return f"<User {self.email}>"
    
    # relationships
    transactions = relationship(
    "Transaction",
    back_populates="user"
    )
