import sys
import os
from datetime import datetime, timezone
from typing import Any, Optional, Tuple, Dict

import pandas as pd
from pandas import DataFrame
from sqlalchemy import create_engine, func
from sqlalchemy.orm import Session

# Make app package importable when running as a script
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import settings
from app.models.product import Product
from app.models.category import Category
from app.models.unit_of_measure import UnitOfMeasure
from app.models.department import Department

# -----------------------------------------------------------------------------
# Config
# -----------------------------------------------------------------------------
EXCEL_PATH = os.path.join(os.path.dirname(__file__), "Aqua Laboratory Inventory.xls")
DEFAULT_SUPPLIER = "Unknown"
DEFAULT_STORAGE_TEMP = "Room Temperature"

# SQLAlchemy engine
engine = create_engine(settings.sqlite_path, echo=False, future=True)


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------

def _read_excel(path: str) -> DataFrame:
    """Read .xls or .xlsx via pandas.

    Note: .xls requires the 'xlrd' package. If it's missing, we show a clear error.
    """
    try:
        df: DataFrame = pd.read_excel(path)  # type: ignore[no-any-return]
        return df
    except ImportError as ie:
        # Most likely xlrd is missing for .xls files
        raise SystemExit(
            "Reading .xls requires 'xlrd'. Please install it in your virtualenv: pip install xlrd"
        ) from ie


def _first_present_col(df: DataFrame, *candidates: str) -> Optional[str]:
    """Return the first column name present in the DataFrame from a list of candidates."""
    cols_lower = {c.lower(): c for c in df.columns}
    for cand in candidates:
        key = cand.lower()
        if key in cols_lower:
            return cols_lower[key]
    return None


def _coerce_str(val: Any) -> str:
    if pd.isna(val) or val is None:
        return ""
    return str(val).strip()


def _coerce_int(val: Any, default: int = 1) -> int:
    try:
        i = int(float(val))  # support numerics in strings
        return max(1, i)
    except (TypeError, ValueError):
        return default


def _parse_kit_size(kit_size: Any) -> Tuple[int, str]:
    """Basic parser to derive units_per_package and a unit label.

    Falls back to (1, 'piece') if unknown.
    """
    if pd.isna(kit_size) or kit_size is None:
        return (1, "piece")
    s = str(kit_size).strip().lower()
    # Try to find a leading number
    import re
    m = re.search(r"(\d+(?:\.\d+)?)", s)
    qty = 1
    if m:
        try:
            qty = max(1, int(float(m.group(1))))
        except ValueError:
            qty = 1
    # Guess unit label
    unit = "piece"
    if "test" in s or "det" in s:
        unit = "test"
    elif "ml" in s:
        unit = "ml"
    elif s.endswith("l") or " l" in s:
        # liters → convert to ml magnitude as unit label still 'ml'
        unit = "ml"
    elif "strip" in s:
        unit = "strip"
    elif "pcs" in s or "pk" in s:
        unit = "piece"
    return (qty, unit)


def _upsert_category(session: Session, name: str) -> Category:
    name = name.strip() or "uncategorized"
    cat = session.query(Category).filter(func.lower(Category.name) == name.lower()).one_or_none()
    if cat:
        return cat
    cat = Category(name=name)
    session.add(cat)
    session.flush()
    return cat


def _upsert_uom(session: Session, label: str) -> UnitOfMeasure:
    label = label.strip() or "piece"
    uom = session.query(UnitOfMeasure).filter(func.lower(UnitOfMeasure.label) == label.lower()).one_or_none()
    if uom:
        return uom
    uom = UnitOfMeasure(label=label)
    session.add(uom)
    session.flush()
    return uom


def _find_department(session: Session, raw: str | None) -> Optional[Department]:
    if not raw:
        return None
    dep = session.query(Department).filter(func.lower(Department.name) == raw.strip().lower()).one_or_none()
    return dep


def _find_existing_product(session: Session, name: str, ref: str) -> Optional[Product]:
    # Prefer match by ref if present, else by name (case-insensitive)
    if ref:
        prod = session.query(Product).filter(func.lower(Product.ref) == ref.lower()).one_or_none()
        if prod:
            return prod
    if name:
        prod = session.query(Product).filter(func.lower(Product.name) == name.lower()).one_or_none()
        return prod
    return None


# -----------------------------------------------------------------------------
# Main seeding
# -----------------------------------------------------------------------------

def seed_from_aqua_inventory(path: str = EXCEL_PATH) -> None:
    if not os.path.exists(path):
        raise SystemExit(f"Excel file not found: {path}")

    df = _read_excel(path)

    # Best-effort column mapping
    # Prefer the provided column names, fall back to older variants
    col_name = _first_present_col(df, "name", "Item Name", "Name", "Product", "Product Name")
    col_ref = _first_present_col(df, "ref", "Item Code No.", "Reference", "Ref", "SKU", "Code")
    col_supplier = _first_present_col(df, "supplier", "Supplier")
    col_units_pkg = _first_present_col(df, "units_per_package", "Units per pack", "Units", "Qty", "quantity")
    col_cat = _first_present_col(df, "category_name", "Category", "Product Category", "Type")
    col_dep = _first_present_col(df, "department_name", "Department")
    col_uom = _first_present_col(df, "uom_label", "Unit", "Unit Type", "UoM", "unit_type")
    col_storage = _first_present_col(df, "storage_temp", "Storage Temp", "Storage Temperature")
    col_desc = _first_present_col(df, "description", "Description", "Notes")
    # Optional legacy kit size column as a fallback if units_per_package missing
    col_kit = _first_present_col(df, "Kit Size", "Pack Size")

    if not col_name:
        raise SystemExit("Cannot locate a product name column in the Excel file.")

    now = datetime.now(timezone.utc)

    with Session(engine) as session:
        created = 0
        updated = 0
        for idx, row in df.iterrows():
            name = _coerce_str(row.get(col_name)) if col_name else ""
            if not name:
                continue
            ref = _coerce_str(row.get(col_ref)) if col_ref else ""
            supplier = _coerce_str(row.get(col_supplier)) if col_supplier else DEFAULT_SUPPLIER
            category_raw = _coerce_str(row.get(col_cat)) if col_cat else "uncategorized"
            dep_name = _coerce_str(row.get(col_dep)) if col_dep else ""
            desc = _coerce_str(row.get(col_desc)) if col_desc else ""
            storage_temp = _coerce_str(row.get(col_storage)) if col_storage else DEFAULT_STORAGE_TEMP
            uom_raw = _coerce_str(row.get(col_uom)) if col_uom else ""
            kit_raw = row.get(col_kit) if col_kit else None

            # Derive units_per_package and uom label
            if col_units_pkg:
                units_per_package = _coerce_int(row.get(col_units_pkg), default=1)
                if uom_raw:
                    uom_label = uom_raw
                elif col_kit:
                    _, unit_label = _parse_kit_size(kit_raw)
                    uom_label = unit_label
                else:
                    uom_label = "piece"
            else:
                # Fall back to parsing kit size if present
                if col_kit:
                    qty, unit_label = _parse_kit_size(kit_raw)
                    units_per_package = qty
                    uom_label = uom_raw or unit_label
                else:
                    units_per_package = 1
                    uom_label = uom_raw or "piece"

            # Upsert relateds
            cat = _upsert_category(session, category_raw)
            uom = _upsert_uom(session, uom_label)
            dep = _find_department(session, dep_name)

            # Find existing product (by ref then name)
            existing = _find_existing_product(session, name, ref)
            if existing is None:
                prod = Product(
                    name=name,
                    ref=ref or name,  # keep unique-ish ref if missing
                    category_id=cat.id,
                    department_id=getattr(dep, "id", None),
                    supplier=supplier or DEFAULT_SUPPLIER,
                    reorder_threshold=0,
                    units_per_package=units_per_package,
                    uom_id=uom.id,
                    storage_temp=storage_temp or DEFAULT_STORAGE_TEMP,
                    description=desc or "",
                    created_at=now,
                    updated_at=now,
                )
                session.add(prod)
                created += 1
            else:
                # Update with incoming attributes (replace older data)
                existing.name = name
                existing.ref = ref or existing.ref or name
                existing.category_id = cat.id
                existing.department_id = getattr(dep, "id", None)
                existing.supplier = supplier or DEFAULT_SUPPLIER
                existing.reorder_threshold = 0
                existing.units_per_package = units_per_package
                existing.uom_id = uom.id
                existing.storage_temp = storage_temp or DEFAULT_STORAGE_TEMP
                existing.description = desc or ""
                existing.updated_at = now
                updated += 1

        session.commit()
        print(f"Seed complete from '{os.path.basename(path)}': {created} created, {updated} updated.")


if __name__ == "__main__":
    print(f"Loading '{EXCEL_PATH}' ...")
    seed_from_aqua_inventory(EXCEL_PATH)
