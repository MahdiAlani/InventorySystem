# Testing Documentation

## Test Structure

This project has comprehensive unit and integration tests organized as follows:

```
tests/
├── unit/                          # Unit tests (service layer, business logic)
│   ├── conftest.py               # Unit test fixtures
│   ├── test_inventory_service.py # Core inventory logic tests
│   ├── test_transaction_service.py # Transaction reversal tests
│   └── test_edge_cases.py        # Edge cases and bug scenarios
├── integration/                   # Integration tests (full workflows)
│   ├── conftest.py               # Integration test fixtures
│   └── test_checkout_workflows.py # End-to-end checkout flows
├── test_*.py                      # Existing endpoint tests
└── conftest.py                    # Shared fixtures
```

## Test Categories

### Unit Tests (`tests/unit/`)

**Purpose**: Test individual service functions in isolation without HTTP layer.

#### `test_inventory_service.py`
- **Stock Level Calculations**: Tests for per-unit vs per-package threshold logic
- **Check-In Operations**: Package creation, barcode generation, lot management
- **Checkout Preparation**: FIFO allocation, reservation logic, stock validation
- **Checkout Finalization**: Unit deduction, reservation clearing
- **Helper Functions**: Available package queries, expiration handling

#### `test_transaction_service.py`
- **Transaction Reversal**: Revert check-ins, checkouts, adjustments
- **State Restoration**: Package unit restoration, reservation clearing
- **Validation**: Preventing reversion with subsequent activity

#### `test_edge_cases.py`
- **Duplicate Transaction Lines**: Testing the bug scenario where multiple lines point to same package
- **Placeholder Behavior**: Non-expiring product placeholder logic
- **Zero Units**: Packages with 0 units
- **Packages-Only Products**: Whole package consumption
- **Expiration Edge Cases**: Same-day expiration, non-expiring products with dates

### Integration Tests (`tests/integration/`)

**Purpose**: Test complete workflows across multiple services and database operations.

#### `test_checkout_workflows.py`
- **Complete Checkout Flow**: Check-in → Prepare → Finalize
- **Multiple Sequential Checkouts**: Verify FIFO and accurate tracking
- **Transaction Reversal**: Full state restoration
- **Concurrent Checkouts**: Reservation conflict handling
- **Multi-Lot Check-Ins**: Multiple lots in single transaction

## Running Tests

### Run All Tests
```bash
pytest
```

### Run Unit Tests Only
```bash
pytest tests/unit/ -v
```

### Run Integration Tests Only
```bash
pytest tests/integration/ -v
```

### Run Specific Test File
```bash
pytest tests/unit/test_inventory_service.py -v
```

### Run Specific Test Class or Function
```bash
pytest tests/unit/test_inventory_service.py::TestStockLevelCalculation -v
pytest tests/unit/test_inventory_service.py::TestStockLevelCalculation::test_per_unit_threshold_counts_all_units -v
```

### Run with Coverage Report
```bash
pytest --cov=app --cov-report=html
```

### Run in Parallel (faster)
```bash
pytest -n auto
```

## Test Coverage Goals

### Critical Business Logic (Must have 100% coverage)
-  Stock level calculations
-  Check-in package creation
-  Checkout FIFO allocation
-  Checkout finalization unit deduction
-  Transaction reversal
-  Expiration date filtering
-  Reservation logic

### Edge Cases (Must be explicitly tested)
-  Duplicate transaction lines (bug scenario)
-  Placeholder lines not converted before finalize
-  Zero unit packages
-  Expired packages
-  Same-day expiration
-  Non-expiring products with expiration dates
-  Packages-only products
-  Concurrent reservations

### Current Coverage Areas
1. **Stock Calculations**: 6 tests
2. **Check-In Operations**: 5 tests
3. **Checkout Preparation**: 6 tests
4. **Checkout Finalization**: 4 tests
5. **Transaction Reversal**: 4 tests
6. **Edge Cases**: 9 tests
7. **Integration Workflows**: 5 tests

## Known Issues to Test

### Bug: Duplicate Transaction Lines
**File**: `tests/unit/test_edge_cases.py::TestDuplicateTransactionLines::test_duplicate_lines_same_package_deduct_twice_bug`

**Description**: If multiple transaction lines point to the same package, `finalize_checkout` might deduct units multiple times.

**Questions for user**:
1. Is this scenario possible in normal flow?
2. Should finalize aggregate by package?
3. Should duplicate lines be prevented during creation?

### Bug: Placeholder Finalization
**File**: `tests/unit/test_edge_cases.py::TestDuplicateTransactionLines::test_placeholder_not_converted_before_finalize`

**Description**: For non-expiring products, if finalize is called before all placeholders are scanned, it deducts from unreserved packages.

**Questions for user**:
1. Should finalize be blocked if unreserved placeholders remain?
2. Should only reserved packages be processed during finalize?

## Test Data Patterns

### Minimal Product Setup
```python
product = Product(
    name="Test Product",
    ref="TP001",
    category_id=seed_test_data["category_id"],
    supplier="Test Supplier",
    units_per_package=10,
    uom_id=seed_test_data["uom_id"],
    storage_temp="RT",
    reorder_threshold=5,
)
```

### Check-In Pattern
```python
checkin = CheckInBatch(
    note="Test",
    lines=[CheckInLine(
        product_id=product.id,
        lot_number="LOT001",
        quantity=2,  # Number of packages
        storage_location_id=location_id,
        expiration=date.today() + timedelta(days=30),
    )]
)
tx = receive_batch(db, user, checkin)
```

### Checkout Pattern
```python
# Prepare
tx, picked = prepare_checkout(db, user, CheckoutRequest(
    note="Test",
    lines=[CheckoutLine(product_id=product.id, quantity=15)]
))

# Finalize
tx_final = finalize_checkout(db, user, 
    CheckoutConfirmRequest(checkout_id=tx.id)
)
```

## Debugging Tests

### View Test Output
```bash
pytest -v -s  # -s shows print statements
```

### Run Single Test with Debug
```bash
pytest tests/unit/test_inventory_service.py::TestStockLevelCalculation::test_per_unit_threshold_counts_all_units -v -s --pdb
```

### Check Database State During Test
Add breakpoint or print in test:
```python
print(f"Packages: {db.query(Package).all()}")
import pdb; pdb.set_trace()
```

## Next Steps

1. **Answer clarifying questions** about expected behavior
2. **Run tests** to identify failures
3. **Fix bugs** revealed by failing tests
4. **Add missing test cases** for any uncovered scenarios
5. **Achieve 100% coverage** for critical business logic
