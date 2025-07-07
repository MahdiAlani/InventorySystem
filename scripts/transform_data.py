import pandas as pd
import re
from collections import defaultdict

# Path to the Excel file
EXCEL_PATH = "scripts/STOCK MANAGEMENT.xlsx"

def extract_unit_and_quantity(kit_size):
    """
    Extract quantity and unit from kit size string.
    Returns (quantity, unit_type, original)
    """
    if pd.isna(kit_size):
        return (1, 'piece', str(kit_size))
    
    original = str(kit_size).strip()
    kit_size = original.lower()
    
    # Handle "X x Y" format (e.g., "2 x 100 tests")
    if 'x' in kit_size:
        parts = kit_size.split('x')
        try:
            multiplier = float(re.search(r'(\d+\.?\d*)', parts[0]).group(1))
            quantity = float(re.search(r'(\d+\.?\d*)', parts[1]).group(1))
            # Try to extract unit type from the second part
            unit_match = re.search(r'([a-z]+)', parts[1].strip())
            unit_type = unit_match.group(1) if unit_match else 'piece'
            if 'test' in kit_size or 'det' in kit_size:
                unit_type = 'test'
            elif 'ml' in kit_size:
                unit_type = 'ml'
            elif 'l' in kit_size:
                unit_type = 'l'
            qty = max(1, int(multiplier * quantity))  # Ensure minimum of 1
            return (qty, unit_type, original)
        except (AttributeError, ValueError, IndexError):
            return (1, 'piece', original)
    
    # Handle piece counts
    if 'pcs' in kit_size or 'pk' in kit_size:
        try:
            qty = int(re.search(r'(\d+)', kit_size).group(1))
            return (max(1, qty), 'piece', original)
        except (AttributeError, ValueError):
            return (1, 'piece', original)
    
    # Handle test counts
    if 'test' in kit_size or 'det' in kit_size:
        try:
            qty = int(re.search(r'(\d+)', kit_size).group(1))
            return (max(1, qty), 'test', original)
        except (AttributeError, ValueError):
            return (1, 'test', original)
    
    # Handle volume measurements
    if 'ml' in kit_size:
        try:
            qty = float(re.search(r'(\d+\.?\d*)', kit_size).group(1))
            return (max(1, int(qty)), 'ml', original)
        except (AttributeError, ValueError):
            return (1, 'ml', original)
    elif 'l' in kit_size:
        try:
            qty = float(re.search(r'(\d+\.?\d*)', kit_size).group(1))
            # Convert liters to milliliters for better precision
            ml_qty = int(qty * 1000)
            return (max(1, ml_qty), 'ml', original)
        except (AttributeError, ValueError):
            return (1, 'l', original)
    
    # Handle strip counts
    if 'strip' in kit_size:
        try:
            qty = int(re.search(r'(\d+)', kit_size).group(1))
            return (max(1, qty), 'strip', original)
        except (AttributeError, ValueError):
            return (1, 'strip', original)
    
    # If we can't parse it, try to extract any number
    try:
        qty = int(re.search(r'(\d+)', kit_size).group(1))
        return (max(1, qty), 'piece', original)
    except (AttributeError, ValueError, TypeError):
        return (1, 'piece', original)

def standardize_category(category):
    """Standardize category names"""
    if pd.isna(category):
        return 'uncategorized'
    
    category = str(category).strip().lower()
    
    # Map similar categories
    category_map = {
        'consumable': 'consumable',
        'consumables': 'consumable',
        'reagent': 'reagent',
        'control': 'control',
        'calibrator': 'calibrator',
        'buffer': 'buffer',
        'supply': 'supply'
    }
    
    return category_map.get(category, category)

def clean_product_name(name):
    """Clean and standardize product names"""
    if pd.isna(name):
        return 'Unknown Product'
    
    name = str(name).strip()
    # Remove common prefixes like "FP," 
    name = re.sub(r'^FP,\s*', '', name)
    # Remove duplicate spaces
    name = re.sub(r'\s+', ' ', name)
    return name

# Read the Excel file
df = pd.read_excel(EXCEL_PATH)

# Transform the data
transformed_data = []
unique_units = set()
unique_categories = set()

for _, row in df.iterrows():
    # Extract and parse kit size
    quantity, unit_type, original_kit_size = extract_unit_and_quantity(row['Kit Size'])

    if quantity < 1:
        quantity = 1
    
    # Clean and standardize data
    category = standardize_category(row['Category'])
    product_name = clean_product_name(row['Item Name'])
    
    # Track unique values
    unique_units.add(unit_type)
    unique_categories.add(category)
    
    transformed_data.append({
        'original_name': row['Item Name'],
        'cleaned_name': product_name,
        'reference': row['Item Code No.'],
        'original_category': row['Category'],
        'standardized_category': category,
        'original_kit_size': original_kit_size,
        'quantity': quantity,
        'unit_type': unit_type,
        'description': row['Description'] if not pd.isna(row['Description']) else ''
    })

# Print analysis
print("\nUnique Units of Measure:")
for unit in sorted(unique_units):
    print(f"  - {unit}")

print("\nUnique Categories (after standardization):")
for cat in sorted(unique_categories):
    print(f"  - {cat}")

print("\nSample Transformations (first 5 items):")
for item in transformed_data[:5]:
    print("\nItem:")
    print(f"  Original Name: {item['original_name']}")
    print(f"  Cleaned Name: {item['cleaned_name']}")
    print(f"  Category: {item['standardized_category']}")
    print(f"  Kit Size: {item['original_kit_size']}")
    print(f"  → Quantity: {item['quantity']} {item['unit_type']}")

# Save transformed data for review
df_transformed = pd.DataFrame(transformed_data)
df_transformed = df_transformed.dropna(subset=['reference'])
df_transformed.to_excel("scripts/transformed_data.xlsx", index=False)
print("\nTransformed data saved to 'scripts/transformed_data.xlsx' for review") 