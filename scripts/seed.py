import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pandas as pd
from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.storage_location import StorageLocation
from app.models.category import Category
from app.models.product import Product
from app.models.unit_of_measure import UnitOfMeasure

# Create a new engine and base just for seeding
engine = create_engine(settings.sqlite_path, echo=False)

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
                cat = Category(name=category, email_list="")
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
            temperature="25"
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

