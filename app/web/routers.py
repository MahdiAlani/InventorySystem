from fastapi import APIRouter, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response, RedirectResponse
from fastapi import Cookie
from fastapi.templating import Jinja2Templates
from pathlib import Path
from app.services.auth import login, logout as logout_service
from app.db.sqlite import get_db
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.core.security import verify_token, create_access_token
from app.db.sqlite import get_db
from app.models.transaction_line import TransactionLine
from app.models.transaction import Transaction
from app.models.package import Package
from app.models.lot import Lot
from app.models.product import Product

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")

router = APIRouter()

# home
# ---------------------------------------------------------------------------
# Dashboard - Transactions table
# ---------------------------------------------------------------------------


@router.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    db: Session = Depends(get_db),
    page: int = 1,
    sort: str | None = None,
):
    """Render dashboard with paginated + sortable transactions table."""

    # ---------------------------------------------------------------------
    # Pagination params
    # ---------------------------------------------------------------------
    LIMIT = 10  # rows per page
    page = max(page, 1)
    offset = (page - 1) * LIMIT

    # ---------------------------------------------------------------------
    # Sorting
    # ---------------------------------------------------------------------
    sort_field = "date"
    sort_dir = "desc"

    if sort:
        # Expected format: "field_dir", e.g. "product_asc"
        try:
            sf, sd = sort.split("_")
            if sf in {"product", "lot", "user", "qty", "date"}:
                sort_field = sf
            if sd in {"asc", "desc"}:
                sort_dir = sd
        except ValueError:
            pass  # ignore malformed values

    # Map field to SQLAlchemy column expression
    col_map = {
        "product": Product.name,
        "lot": Lot.serial,
        "user": Transaction.user_id,  # for now order by id; can join to user names
        "qty": TransactionLine.quantity_change,
        "date": Transaction.created_at,
    }

    order_col = col_map.get(sort_field, Transaction.created_at)
    if sort_dir == "desc":
        order_col = order_col.desc()
    else:
        order_col = order_col.asc()

    # ---------------------------------------------------------------------
    # Query transactions with their related data (user and lines → package → lot → product → uom).
    # We purposely eager-load everything so we can aggregate in Python without incurring
    # N + 1 queries.
    # ---------------------------------------------------------------------
    from sqlalchemy.orm import joinedload

    q = (
        db.query(Transaction)
        .options(
            joinedload(Transaction.user),
            joinedload(Transaction.transaction_lines)
            .joinedload(TransactionLine.package)
            .joinedload(Package.lot)
            .joinedload(Lot.product)
            .joinedload(Product.uom),
        )
    )

    # ------------------------------------------------------------------
    # Build Python list so that each *transaction* becomes one row.
    # We aggregate the quantity across all its lines and, for display
    # purposes, take the first product/lot. If a transaction spans
    # multiple products/lots we label the field as “Multiple”.
    # ------------------------------------------------------------------
    txs = q.all()

    rows: list[dict] = []
    for tx in txs:
        lines = tx.transaction_lines
        if not lines:
            continue  # should not happen, but guard anyway

        # Aggregate quantity as number of *packages* involved, not unit count
        total_packages = len(lines)

        # Derive representative product / lot (or mark as multiple)
        first_line = lines[0]
        first_product = first_line.package.lot.product
        first_lot = first_line.package.lot

        multi_products = any(l.package.lot.product.id != first_product.id for l in lines)
        multi_lots = any(l.package.lot.id != first_lot.id for l in lines)

        product_name = "Multiple" if multi_products else first_product.name
        lot_code = "Multiple" if multi_lots else first_lot.serial

        # Build line summaries for UI expansion
        line_summaries: list[dict] = []
        for l in lines:
            p = l.package.lot.product
            line_summaries.append(
                {
                    "product_name": p.name,
                    "lot_code": l.package.lot.serial,
                    "package_barcode": l.package.barcode,
                    "units": abs(l.quantity_change),
                    "uom": p.uom.label,
                }
            )

        rows.append(
            {
                "id": tx.id,
                "type": tx.type.value,
                "created_at": tx.created_at,
                "product": {"name": product_name},
                "lot": {"code": lot_code},
                "user": {
                    "first_name": getattr(tx.user, "first_name", ""),
                    "last_name": getattr(tx.user, "last_name", ""),
                },
                "quantity": total_packages,
                "unit_of_measure": {"symbol": ""},
                "lines": line_summaries,
            }
        )

    # ------------------------------------------------------------------
    # Sorting (performed in Python since we now have aggregated rows)
    # ------------------------------------------------------------------
    def sort_key(r):
        match sort_field:
            case "product":
                return r["product"]["name"].lower()
            case "lot":
                return r["lot"]["code"].lower()
            case "user":
                return f"{r['user']['first_name']} {r['user']['last_name']}".lower()
            case "qty":
                return r["quantity"]
            case _:
                return r["created_at"]

    rows.sort(key=sort_key, reverse=(sort_dir == "desc"))

    total = len(rows)
    rows = rows[offset : offset + LIMIT]

    data = {
        "transactions": rows,
        "total": total,
        "offset": offset,
        "limit": LIMIT,
    }

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "data": data,
            "sort_field": sort_field,
            "sort_dir": sort_dir,
        },
    )

@router.get("/login", response_class=HTMLResponse)
def login_get(request: Request, access: str = Cookie(None, alias="access_token"), refresh: str = Cookie(None, alias="refresh_token")):
    if access:
        try:
            verify_token(access, "access")
            return RedirectResponse("/")
        except HTTPException:
            pass

    if refresh:
        try:
            user_id = verify_token(refresh, "refresh")
            resp = RedirectResponse("/")
            resp.set_cookie("access_token", create_access_token(user_id), httponly=True)
            return resp
        except HTTPException:
            pass

    return templates.TemplateResponse("login.html", {"request": request})

@router.post("/login")
async def login_submit(
    request: Request,
    db: Session = Depends(get_db),
    username: str = Form(...),
    password: str = Form(...)
):
    form_data = OAuth2PasswordRequestForm(
        username=username,
        password=password,
        scope="",
        grant_type="password",
        client_id=None,
        client_secret=None
    )
    
    resp = HTMLResponse(status_code=200)

    try:
        login(
            response=resp,
            form_data=form_data,
            db=db,
        )
    except HTTPException:
        return HTMLResponse(
            "<p class='text-red-600 text-sm'>Invalid credentials</p>",
            status_code=401,
        )

    resp.headers["HX-Redirect"] = "/"
    return resp

@router.post("/logout")
def logout(resp: Response):
    """Clear access and refresh tokens."""
    response = RedirectResponse("/login", status_code=303)
    logout_service(response)  # Clear cookies on the redirect response
    return response
    