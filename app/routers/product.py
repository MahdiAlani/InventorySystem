from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.sqlite import get_db
from app.schemas.product import ProductRead, ProductUpdate, ProductCreate
from app.services.product import create_product_service, list_products_service, update_product_service

router = APIRouter(prefix="/products", tags=["products"])

# List products
@router.get("", response_model=list[ProductRead])
def list_products(
    name: str | None = None,
    supplier: str | None = None,
    category_id: int | None = None,
    db: Session = Depends(get_db),
):
    return list_products_service(name, supplier, category_id, db)

# Create a product
@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(data: ProductCreate, db: Session = Depends(get_db)):
    return create_product_service(data, db)

# Get a product
@router.get("/{product_id}", response_model=ProductRead)
def get_product(product_id: int, db: Session = Depends(get_db)):
    return list_products_service(product_id, db)

# Update a product
@router.put("/{product_id}", response_model=ProductRead)
def update_product(product_id: int, data: ProductUpdate, db: Session = Depends(get_db)):
    return update_product_service(product_id, data, db)