"""Product management web routes."""
from fastapi import APIRouter, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db.sqlite import get_db
from app.core.security import get_current_user, require_admin
from app.core.toast import toast_response
from app.models.user import User
from app.models.category import Category
from app.models.unit_of_measure import UnitOfMeasure
from app.schemas.product import ProductUpdate, ProductCreate
from app.services.product import get_product, update_product, create_product
from app.web.utils import templates, get_base_template_context


router = APIRouter()


@router.get("/product/{product_id}/detail", response_class=HTMLResponse)
def product_detail(
    request: Request,
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    product = get_product(product_id, db)
    editable = user.role.value == "admin"
    return templates.TemplateResponse(
        "components/product_detail_row.html",
        get_base_template_context(
            user, 
            request=request, 
            product=product, 
            editable=editable
        ),
    )


@router.api_route("/product/{product_id}/update", methods=["POST", "PUT"])
def product_update(
    request: Request,
    product_id: int,
    name: str = Form(...),
    ref: str = Form(...),
    supplier: str = Form(...),
    units_per_package: int = Form(...),
    reorder_threshold: int = Form(...),
    category_id: int = Form(...),
    uom_id: int = Form(...),
    storage_temp: str = Form(...),
    description: str | None = Form(None),
    email_list: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    update_product(
        product_id,
        data=ProductUpdate(
            name=name,
            category_id=category_id,
            reorder_threshold=reorder_threshold,
            uom_id=uom_id,
            storage_temp=storage_temp,
            description=description,
            email_list=email_list,
        ),
        db=db,
    )

    # Return refreshed detail row (form view) with fields disabled
    product = get_product(product_id, db)
    return templates.TemplateResponse(
        "components/product_detail_row.html",
        get_base_template_context(
            user,
            request=request,
            product=product,
            editable=False
        ),
    )


@router.get("/product/new", response_class=HTMLResponse)
def product_new_form(
    request: Request,
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    return templates.TemplateResponse(
        "product_new.html", 
        get_base_template_context(user, request=request)
    )


@router.post("/product/new")
def product_new(
    request: Request,
    name: str = Form(...),
    ref: str = Form(...),
    units_per_package: int = Form(...),
    reorder_threshold: int = Form(...),
    supplier: str = Form(...),
    storage_temp: str = Form(...),
    description: str = Form(...),
    email_list: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(require_admin),
):
    category = db.query(Category).order_by(Category.id).first()
    uom = db.query(UnitOfMeasure).order_by(UnitOfMeasure.id).first()
    if not category or not uom:
        raise HTTPException(status_code=400, detail="Missing reference data (categories/UOMs)")

    payload = ProductCreate(
        name=name,
        ref=ref,
        units_per_package=units_per_package,
        reorder_threshold=reorder_threshold,
        supplier=supplier,
        category_id=category.id,
        uom_id=uom.id,
        storage_temp=storage_temp,
        description=description,
        email_list=email_list,
    )

    create_product(payload, db)
    return toast_response("Product added successfully!", redirect="/stock")


@router.get("/product/{product_id}/panel", response_class=HTMLResponse)
def product_panel(
    request: Request,
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    product = get_product(product_id, db)
    editable = user.role.value == "admin"
    categories = db.query(Category).order_by(Category.name).all()
    uoms = db.query(UnitOfMeasure).order_by(UnitOfMeasure.label).all()
    return templates.TemplateResponse(
        "components/product_panel.html",
        get_base_template_context(
            user,
            request=request,
            product=product,
            editable=editable,
            categories=categories,
            uoms=uoms
        ),
    )