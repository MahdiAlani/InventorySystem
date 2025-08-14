from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.sqlite import get_db
from app.models.category import Category
from app.schemas.category import CategoryCreate
from sqlalchemy.exc import IntegrityError
from app.schemas.category import CategoryUpdate

def list_categories(db: Session = Depends(get_db)):
    """List categories."""
    query = db.query(Category)
    return query.order_by(Category.name).all()


def get_category_by_id(category_id: int, db: Session = Depends(get_db)) -> Category | None:
    """Get a category by ID."""
    return db.query(Category).filter(Category.id == category_id).first()

def create_category(data: CategoryCreate, db: Session = Depends(get_db)):
    """Create a new category."""

    # Check if the category already exists
    existing = db.query(Category).filter(Category.name == data.name).first()
    if existing:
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

# New: Update existing category
def update_category(category_id: int, data: CategoryUpdate, db: Session = Depends(get_db)):
    """Update an existing category by ID.

    Args:
        category_id: ID of the category to update.
        data: Fields to update.
        db: DB session (DI).

    Raises:
        HTTPException: 404 if category not found.
    """

    category: Category | None = db.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    # If updating name, ensure uniqueness
    if data.name and data.name != category.name:
        exists = db.query(Category).filter(Category.name == data.name).first()
        if exists:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category name already exists")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(category, field, value)

    db.add(category)
    db.commit()
    db.refresh(category)
    return category


def delete_category(category_id: int, db: Session = Depends(get_db)):
    """Delete a category."""
    category: Category | None = db.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    
    # Check if category is being used by any products
    from app.models.product import Product
    product_count = db.query(Product).filter(Product.category_id == category_id).count()
    if product_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete category: {product_count} product(s) are using it"
        )
    
    db.delete(category)
    db.commit()
    return {"message": "Category deleted successfully"}