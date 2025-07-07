import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pandas as pd
from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base
from app.core.config import settings
from app.models.storage_location import StorageLocation

# Create a new engine and base just for seeding
engine = create_engine(settings.sqlite_path, echo=False)
Base = declarative_base()

# Define minimal models for seeding
class UnitOfMeasure(Base):
    __tablename__ = "unit_of_measures"
    
    from sqlalchemy import Integer, String
    from sqlalchemy.orm import Mapped, mapped_column
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    label: Mapped[str] = mapped_column(String(40), nullable=False)

class Category(Base):
    __tablename__ = "categories"
    
    from sqlalchemy import Integer, String
    from sqlalchemy.orm import Mapped, mapped_column
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)

class Product(Base):
    __tablename__ = "products"
    
    from sqlalchemy import Integer, String, Text, ForeignKey, DateTime
    from sqlalchemy.orm import Mapped, mapped_column
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    ref: Mapped[str] = mapped_column(String(100), nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), index=True, nullable=False)
    supplier: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    reorder_threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    units_per_package: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    uom_id: Mapped[int] = mapped_column(ForeignKey("unit_of_measures.id", ondelete="RESTRICT"), nullable=False)
    storage_temp: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

# Read the transformed data
df = pd.read_excel("scripts/transformed_data.xlsx")

def seed_database():
        
    with Session(engine) as session:
        # Create Unit of Measures
        print("\nCreating Units of Measure...")
        uoms = {}
        for unit_type in df['unit_type'].unique():
            if pd.notna(unit_type):
                uom = UnitOfMeasure(label=unit_type)

                session.add(uom)
                session.flush()  # Get the ID
                uoms[unit_type] = uom
                print(f"  Created UOM: {unit_type}")

        # Create Categories
        print("\nCreating Categories...")
        categories = {}
        for category in df['standardized_category'].unique():
            if pd.notna(category):
                cat = Category(name=category)
                session.add(cat)
                session.flush()  # Get the ID
                categories[category] = cat
                print(f"  Created Category: {category}")

        # Create Products
        print("\nCreating Products...")
        now = datetime.now(timezone.utc)
        products = {}
        for _, row in df.iterrows():

            if row['cleaned_name'] in products:
                print(f"  Product already exists: {row['cleaned_name']}")
                continue

            product = Product(
                name=row['cleaned_name'],
                ref=row['reference'],
                category_id=categories[row['standardized_category']].id,
                supplier="Unknown",  # Default supplier since it's not in Excel
                reorder_threshold=0,  # Default threshold
                units_per_package=int(row['quantity']),
                uom_id=uoms[row['unit_type']].id,
                storage_temp="Room Temperature",  # Default storage temp
                description=row['description'],
                created_at=now,
                updated_at=now
            )
            session.add(product)
            products[row['cleaned_name']] = product
            print(f"  Created Product: {product}")
        
        # Create a fake Storage Locations
        print("\nCreating Storage Locations...")
        storage_location = StorageLocation(
            name="Fake Storage Location",
            temperature="Room Temperature",
            description="Fake Storage Location",
            created_at=now,
            updated_at=now
        )
        session.add(storage_location)
        session.flush()
        print(f"  Created Storage Location: {storage_location}")

        # Commit all changes
        print("\nCommitting changes to database...")
        session.commit()
        print("Database seeding completed successfully!")

if __name__ == "__main__":
    # Confirm with user
    print("This will seed the database with:")
    print(f"- {len(df['unit_type'].unique())} Units of Measure")
    print(f"- {len(df['standardized_category'].unique())} Categories")
    print(f"- {len(df)} Products")
    
    seed_database()

