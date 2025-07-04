from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.sqlite import get_db
from app.models.category import Category
from app.schemas.category import CategoryCreate
from sqlalchemy.exc import IntegrityError

def list_categories(db: Session = Depends(get_db)):
    """List categories."""
    query = db.query(Category)
    return query.order_by(Category.name).all()

def create_category(data: CategoryCreate, db: Session = Depends(get_db)):
    """Create a new category."""

    # Check if the category already exists
    if db.get(Category, data.name):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category already exists")

    category = Category(**data.model_dump())
    db.add(category)
    try:
        db.commit()
        db.refresh(category)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Category already exists",
        )
    return category