from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.sqlite import get_db
from app.models.product import Product
from app.schemas.product import ProductCreate, ProductRead, ProductUpdate
from app.models.category import Category
from app.models.unit_of_measure import UnitOfMeasure

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=list[ProductRead])
def list_products(
    name: str | None = None,
    supplier: str | None = None,
    category_id: int | None = None,
    db: Session = Depends(get_db),
):
    """List products with optional filters by *name* (partial, ILIKE), *supplier* or *category_id*."""
    query = db.query(Product)
    if name:
        query = query.filter(Product.name.ilike(f"%{name}%"))
    if supplier:
        query = query.filter(Product.supplier.ilike(f"%{supplier}%"))
    if category_id:
        query = query.filter(Product.category_id == category_id)
    return query.order_by(Product.name).all()


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(data: ProductCreate, db: Session = Depends(get_db)):
    """Create a new product."""

    # Check if the category exists
    category = db.get(Category, data.category_id)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    # Check if the uom exists
    uom = db.get(UnitOfMeasure, data.uom_id)
    if not uom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="UOM not found")

    # Check if the product already exists
    if db.get(Product, data.name):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Product already exists")

    product = Product(**data.model_dump())
    db.add(product)
    try:
        db.commit()
        db.refresh(product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product already exists",
        )
    return product


@router.get("/{product_id}", response_model=ProductRead)
def get_product(product_id: int, db: Session = Depends(get_db)):
    """Retrieve a product by ID."""
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


@router.put("/{product_id}", response_model=ProductRead)
def update_product(product_id: int, data: ProductUpdate, db: Session = Depends(get_db)):
    """Update a product."""
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    # Check if the category exists
    if data.category_id:
        category = db.get(Category, data.category_id)
        if not category:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    
    # Check if the uom exists
    if data.uom_id:
        uom = db.get(UnitOfMeasure, data.uom_id)
        if not uom:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="UOM not found")

    # Check if the product already exists
    if data.name:
        if db.get(Product, data.name):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Product already exists")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(product, field, value)

    try:
        db.commit()
        db.refresh(product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product already exists",
        )
    return product


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: int, db: Session = Depends(get_db)):
    """Delete a product."""
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    db.delete(product)
    db.commit() 