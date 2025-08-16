import sys
import os
from datetime import datetime, timezone
from typing import Dict, Set, List, Optional, Any, cast

import pandas as pd
from pandas import DataFrame
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# Local imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app.core.config import settings
from app.models.storage_location import StorageLocation
from app.models.category import Category
from app.models.product import Product
from app.models.unit_of_measure import UnitOfMeasure
from app.models.department import Department

# ---------- Config ----------
TRANSFORMED_XLSX = os.path.join(os.path.dirname(__file__), "transformed_data.xlsx")
LOC_XLSX = os.path.join(os.path.dirname(__file__), "AML STORAGE NAMES & LOCATIONS.xlsx")
DEFAULT_TEMP = "25"

# ---------- Engine ----------
engine = create_engine(settings.sqlite_path, echo=False, future=True)


def load_products_frame(path: str) -> DataFrame:
    df: DataFrame = pd.read_excel(path)  # type: ignore[no-any-return]
    return df


def load_locations_frame(path: str) -> DataFrame:
    raw: DataFrame = pd.read_excel(path, header=None)  # type: ignore[no-any-return]
    # keep rows that have the three required parts
    loc_rows: DataFrame = raw.dropna(subset=[0, 1, 2]).copy()

    # enforce string dtype and strip
    for col in [0, 1, 2]:
        loc_rows[col] = loc_rows[col].astype("string[python]").str.strip()

    has_desc: bool = 6 in loc_rows.columns
    if has_desc:
        loc_rows[6] = loc_rows[6].astype("string[python]").fillna("").str.strip()

    # build standardized name column
    loc_rows["name"] = loc_rows[0] + "-" + loc_rows[1] + "-" + loc_rows[2]

    # dedupe names to avoid integrity errors
    loc_rows = loc_rows.drop_duplicates(subset=["name"])

    if has_desc:
        loc_rows.rename(columns={6: "description"}, inplace=True)
        result: DataFrame = loc_rows[["name", "description"]]  # type: ignore[no-any-return]
    else:
        result = loc_rows[["name"]]  # type: ignore[no-any-return]

    return cast(DataFrame, result)


def create_units(session: Session, df: DataFrame) -> Dict[str, UnitOfMeasure]:
    print("\nCreating Units of Measure...")
    uoms: Dict[str, UnitOfMeasure] = {}
    for unit_type in df["unit_type"].dropna().unique().tolist():
        key = str(unit_type)
        uom = UnitOfMeasure(label=key)
        session.add(uom)
        session.flush()
        uoms[key] = uom
        print(f"  Created UOM: {key}")
    return uoms


def create_categories(session: Session, df: DataFrame) -> Dict[str, Category]:
    print("\nCreating Categories...")
    cats: Dict[str, Category] = {}
    for category in df["standardized_category"].dropna().unique().tolist():
        key = str(category)
        cat = Category(name=key)
        session.add(cat)
        session.flush()
        cats[key] = cat
        print(f"  Created Category: {key}")
    return cats


def create_departments(session: Session, names: List[str]) -> Dict[str, Department]:
    print("\nCreating Departments...")
    deps: Dict[str, Department] = {}
    existing: Set[str] = {n for (n,) in session.query(Department.name).all()}
    for raw_name in names:
        key = str(raw_name).strip()
        if not key:
            continue
        if key in existing:
            print(f"  Skipping existing Department: {key}")
            continue
        dep = Department(name=key, email_list=[])
        session.add(dep)
        session.flush()
        deps[key] = dep
        print(f"  Created Department: {key}")
    return deps


def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def create_products(session: Session, df: DataFrame, uoms: Dict[str, UnitOfMeasure], cats: Dict[str, Category]) -> None:
    print("\nCreating Products...")
    now = datetime.now(timezone.utc)
    seen: Set[str] = set()
    for row in df.itertuples(index=False):
        pname = cast(str, getattr(row, "cleaned_name"))
        if pname in seen:
            print(f"  Skipping duplicate Product: {pname}")
            continue
        seen.add(pname)
        uom_key = cast(str, getattr(row, "unit_type"))
        cat_key = cast(str, getattr(row, "standardized_category"))
        qty = safe_int(getattr(row, "quantity", 0))
        # Attempt to map department if present in the dataframe
        dep_name = cast(str, getattr(row, "department", "")).strip() if hasattr(row, "department") else ""
        dep_obj = None
        if dep_name:
            dep_obj = session.query(Department).filter(Department.name.ilike(dep_name)).first()
        product = Product(
            name=pname,
            ref=getattr(row, "reference", None),
            category_id=cats[cat_key].id,
            department_id=getattr(dep_obj, 'id', None),
            supplier="Unknown",
            reorder_threshold=0,
            units_per_package=qty,
            uom_id=uoms[uom_key].id,
            storage_temp="Room Temperature",
            description=getattr(row, "description", None),
            created_at=now,
            updated_at=now,
        )
        session.add(product)
        print(f"  Created Product: {pname}")


def create_locations(session: Session, loc_df: DataFrame) -> None:
    print("\nCreating Storage Locations...\n")
    existing: Set[str] = {n for (n,) in session.query(StorageLocation.name).all()}
    count = 0
    for row in loc_df.itertuples(index=False):
        name = cast(str, getattr(row, "name"))
        if name in existing:
            print(f"  Skipping existing Storage Location: {name}")
            continue
        desc: Optional[str] = None
        if hasattr(row, 'description'):
            raw_desc = getattr(row, 'description', None)
            if isinstance(raw_desc, str) and raw_desc.strip():
                desc = raw_desc.strip()
        sl = StorageLocation(name=name, description=desc)
        session.add(sl)
        try:
            session.flush()
            print(f"  Created Storage Location: {name}")
            count += 1
        except IntegrityError:
            session.rollback()
            print(f"  Duplicate on insert (skipped): {name}")
    print(f"Total locations created: {count}")


def seed_database() -> None:
    products_df = load_products_frame(TRANSFORMED_XLSX)
    loc_df = load_locations_frame(LOC_XLSX)
    with Session(engine) as session:
        # Seed departments first (static list)
        create_departments(session, [
            "biochemistry",
            "Hematology",
            "Immunology",
            "General",
        ])
        uoms = create_units(session, products_df)
        cats = create_categories(session, products_df)
        create_products(session, products_df, uoms, cats)
        create_locations(session, loc_df)
        print("\nCommitting changes to database...")
        session.commit()
        print("Database seeding completed successfully!")


if __name__ == "__main__":
    products_df = load_products_frame(TRANSFORMED_XLSX)
    print("This will seed the database with:")
    print(f"- {products_df['unit_type'].dropna().nunique()} Units of Measure")
    print(f"- {products_df['standardized_category'].dropna().nunique()} Categories")
    print(f"- {len(products_df)} Products")
    loc_df = load_locations_frame(LOC_XLSX)
    print(f"- {len(loc_df)} Storage Locations")
    seed_database()
