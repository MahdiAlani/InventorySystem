from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.sqlite import get_db
from app.schemas.user import UserCreate, UserUpdate, UserRead
from app.models.enums import UserRole
from app.models.user import User
from app.core.security import get_password_hash


def list_users(db: Session = Depends(get_db)) -> list[User]:
    """Return all users ordered by email."""
    return db.query(User).order_by(User.email).all()


def get_user_by_id(user_id: int, db: Session = Depends(get_db)) -> User | None:
    """Get a user by ID."""
    return db.query(User).filter(User.id == user_id).first()


def create_user(data: UserCreate, db: Session = Depends(get_db)) -> User:
    """Create a new user (admin operation)."""

    if db.query(User).filter(User.email == data.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    user_dict = data.model_dump()
    password_plain = user_dict.pop("password")

    user = User(
        **user_dict,
        password_hash=get_password_hash(password_plain),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(
    user_id: int,
    data: UserUpdate,
    db: Session = Depends(get_db),
    *,
    role: UserRole | None = None,
    password: str | None = None,
) -> tuple[User, bool]:
    """Update user fields and return (user, changed). Only commits when changed."""
    user: User | None = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # If email update, check uniqueness
    if data.email and data.email != user.email:
        if db.query(User).filter(User.email == data.email).first():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    update_dict = data.model_dump(exclude_unset=True)

    changed = False

    # Email uniqueness check only if changing email
    if 'email' in update_dict and update_dict['email'] != user.email:
        if db.query(User).filter(User.email == update_dict['email']).first():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    # Apply core fields only if different
    for field, value in update_dict.items():
        if getattr(user, field) != value:
            setattr(user, field, value)
            changed = True

    # Optional role update
    if role is not None and user.role != role:
        user.role = role
        changed = True

    # Optional password update
    if password:
        user.password_hash = get_password_hash(password)
        changed = True

    if not changed:
        return user, False

    db.add(user)
    db.commit()
    db.refresh(user)
    return user, True

# Additional – update role & password via dedicated helpers
from app.schemas.user import UserRoleUpdate, UserPasswordUpdate


def update_user_role(user_id: int, data: UserRoleUpdate, db: Session = Depends(get_db)) -> User:
    """Update a user's role."""
    user: User | None = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    user.role = data.role
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user_password(user_id: int, data: UserPasswordUpdate, db: Session = Depends(get_db)) -> None:
    """Update a user's password (no return)."""
    user: User | None = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    user.password_hash = get_password_hash(data.password)
    db.add(user)
    db.commit()


def delete_user(user_id: int, db: Session = Depends(get_db)):
    """Delete a user."""
    user: User | None = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    
    # Check if user has any transactions
    from app.models.transaction import Transaction
    transaction_count = db.query(Transaction).filter(Transaction.user_id == user_id).count()
    if transaction_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete user: {transaction_count} transaction(s) are associated with this user"
        )
    
    db.delete(user)
    db.commit()
    return {"message": "User deleted successfully"} 