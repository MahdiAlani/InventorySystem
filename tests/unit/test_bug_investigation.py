"""
Tests to investigate unit counting bugs

Focus: Products with ONLY allow_expiration=True
(per_unit_threshold=False, packages_only=False)

Bug symptoms:
1. Units getting added to packages when they shouldn't
2. More units used than exist in package
"""

import pytest
from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session

from app.services.inventory import (
    receive_batch,
    prepare_checkout,
    finalize_checkout,
    get_stock_level_for_product,
)
from app.schemas.check_in import CheckInBatch, CheckInLine
from app.schemas.check_out import CheckoutRequest, CheckoutLine, CheckoutConfirmRequest
from app.models import Product, Lot, Package, Transaction, TransactionLine, User
from app.models.enums import PackageStatus, TxType, TransactionStatus


class TestExpirationOnlyProducts:
    """Products with allow_expiration=True, per_unit_threshold=False, packages_only=False"""
    
    def test_simple_checkin_checkout_cycle(self, db: Session, seed_test_data):
        """
        Simplest possible test: Check in → Check out → Verify units
        Configuration: expiration only, default threshold (package-based)
        """
        # Create product with ONLY expiration enabled
        product = Product(
            name="Expiry Only Product",
            ref="EXP001",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",
            description="Test product",
            reorder_threshold=5,
            allow_expiration=True,      # ON
            per_unit_threshold=False,   # OFF - counts by packages
            packages_only=False,        # OFF - can use partial packages
        )
        db.add(product)
        db.flush()
        
        user = User(email="test@test.com", first_name="Test", last_name="User", password_hash="hash")
        db.add(user)
        db.commit()
        
        print(f"\n=== BEFORE CHECK-IN ===")
        print(f"Product: {product.name} (id={product.id})")
        print(f"Units per package: {product.units_per_package}")
        
        # Check in 2 packages (20 units total)
        checkin = CheckInBatch(
            note="Initial stock",
            lines=[
                CheckInLine(
                    product_id=product.id,
                    lot_number="LOT001",
                    quantity=2,  # 2 packages
                    storage_location_id=seed_test_data["location_id"],
                    expiration=date.today() + timedelta(days=30),
                )
            ]
        )
        
        tx_in = receive_batch(db, user, checkin)
        db.refresh(tx_in)
        
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
        print(f"\n=== AFTER CHECK-IN ===")
        print(f"Packages created: {len(packages)}")
        for pkg in packages:
            print(f"  - {pkg.barcode}: {pkg.units_remaining} units")
        
        total_units = sum(pkg.units_remaining for pkg in packages)
        print(f"Total units: {total_units}")
        
        # ASSERTION 1: Should have exactly 2 packages with 10 units each
        assert len(packages) == 2, f"Expected 2 packages, got {len(packages)}"
        assert all(pkg.units_remaining == 10 for pkg in packages), \
            f"Expected all packages to have 10 units, got: {[pkg.units_remaining for pkg in packages]}"
        assert total_units == 20, f"Expected 20 total units, got {total_units}"
        
        # Check out 15 units (should use both packages: 10 + 5)
        checkout_req = CheckoutRequest(
            note="Test checkout",
            lines=[CheckoutLine(product_id=product.id, quantity=15)]
        )
        
        tx_out, picked = prepare_checkout(db, user, checkout_req)
        
        print(f"\n=== AFTER PREPARE CHECKOUT ===")
        print(f"Picked packages: {len(picked)}")
        for pkg, units in picked:
            print(f"  - {pkg.barcode}: allocating {units} units (has {pkg.units_remaining})")
        
        # ASSERTION 2: Should pick exactly 2 packages
        assert len(picked) == 2, f"Expected to pick 2 packages, got {len(picked)}"
        assert sum(units for _, units in picked) == 15, \
            f"Expected total allocation of 15 units, got {sum(units for _, units in picked)}"
        
        # Finalize
        confirm = CheckoutConfirmRequest(checkout_id=tx_out.id)
        tx_final = finalize_checkout(db, user, confirm)
        
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).order_by(Package.seq).all()
        
        print(f"\n=== AFTER FINALIZE CHECKOUT ===")
        for pkg in packages:
            print(f"  - {pkg.barcode}: {pkg.units_remaining} units remaining")
        
        remaining_units = sum(pkg.units_remaining for pkg in packages)
        print(f"Total remaining units: {remaining_units}")
        
        # ASSERTION 3: Units should be deducted correctly
        assert packages[0].units_remaining == 0, \
            f"Package 1 should have 0 units, got {packages[0].units_remaining}"
        assert packages[1].units_remaining == 5, \
            f"Package 2 should have 5 units, got {packages[1].units_remaining}"
        assert remaining_units == 5, \
            f"Expected 5 total remaining units (20-15), got {remaining_units}"
        
        # CRITICAL: Check transaction lines
        print(f"\n=== TRANSACTION LINES ===")
        for line in tx_final.transaction_lines:
            pkg = line.package
            print(f"  - Line {line.id}: Package {pkg.barcode}, quantity_change={line.quantity_change}")
        
        # ASSERTION 4: No duplicate lines for same package
        package_ids = [line.package_id for line in tx_final.transaction_lines]
        assert len(package_ids) == len(set(package_ids)), \
            f"DUPLICATE LINES DETECTED! Package IDs in transaction: {package_ids}"
    
    def test_multiple_checkouts_same_product(self, db: Session, seed_test_data):
        """
        Multiple sequential checkouts from same stock
        Look for units mysteriously appearing or disappearing
        """
        product = Product(
            name="Expiry Only Product",
            ref="EXP002",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",
            description="Test product",
            reorder_threshold=5,
            allow_expiration=True,
            per_unit_threshold=False,
            packages_only=False,
        )
        db.add(product)
        db.flush()
        
        user = User(email="test@test.com", first_name="Test", last_name="User", password_hash="hash")
        db.add(user)
        db.commit()
        
        # Check in 5 packages (50 units)
        checkin = CheckInBatch(
            note="Initial stock",
            lines=[
                CheckInLine(
                    product_id=product.id,
                    lot_number="LOT001",
                    quantity=5,
                    storage_location_id=seed_test_data["location_id"],
                    expiration=date.today() + timedelta(days=30),
                )
            ]
        )
        receive_batch(db, user, checkin)
        
        print(f"\n=== INITIAL STATE ===")
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
        initial_total = sum(pkg.units_remaining for pkg in packages)
        print(f"Total units: {initial_total}")
        
        # Perform 3 checkouts
        checkouts = [
            ("Checkout 1", 7),
            ("Checkout 2", 15),
            ("Checkout 3", 8),
        ]
        
        total_checked_out = 0
        
        for note, quantity in checkouts:
            print(f"\n=== {note}: {quantity} units ===")
            
            # Get current state
            db.expire_all()
            packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
            before_units = sum(pkg.units_remaining for pkg in packages)
            print(f"Before: {before_units} units available")
            
            # Checkout
            req = CheckoutRequest(
                note=note,
                lines=[CheckoutLine(product_id=product.id, quantity=quantity)]
            )
            tx, picked = prepare_checkout(db, user, req)
            finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx.id))
            
            # Check after
            db.expire_all()
            packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
            after_units = sum(pkg.units_remaining for pkg in packages)
            print(f"After: {after_units} units remaining")
            
            actual_deducted = before_units - after_units
            print(f"Deducted: {actual_deducted} units (expected {quantity})")
            
            # CRITICAL ASSERTION: Deduction should match requested quantity
            assert actual_deducted == quantity, \
                f"ERROR: Requested {quantity} units but {actual_deducted} were deducted!"
            
            total_checked_out += quantity
            
            # INVARIANT: Total remaining should equal initial minus all checkouts
            expected_remaining = initial_total - total_checked_out
            assert after_units == expected_remaining, \
                f"ERROR: Expected {expected_remaining} units remaining but found {after_units}!"
        
        print(f"\n=== FINAL STATE ===")
        print(f"Initial: {initial_total} units")
        print(f"Total checked out: {total_checked_out} units")
        print(f"Expected remaining: {initial_total - total_checked_out} units")
        print(f"Actual remaining: {after_units} units")
    
    def test_check_transaction_line_integrity(self, db: Session, seed_test_data):
        """
        Focus on transaction lines - look for the duplicate line bug
        """
        product = Product(
            name="Expiry Only Product",
            ref="EXP003",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",
            description="Test product",
            reorder_threshold=5,
            allow_expiration=True,
            per_unit_threshold=False,
            packages_only=False,
        )
        db.add(product)
        db.flush()
        
        user = User(email="test@test.com", first_name="Test", last_name="User", password_hash="hash")
        db.add(user)
        db.commit()
        
        # Check in
        checkin = CheckInBatch(
            note="Stock",
            lines=[
                CheckInLine(
                    product_id=product.id,
                    lot_number="LOT001",
                    quantity=3,
                    storage_location_id=seed_test_data["location_id"],
                    expiration=date.today() + timedelta(days=30),
                )
            ]
        )
        receive_batch(db, user, checkin)
        
        # Checkout 22 units (will span all 3 packages: 10 + 10 + 2)
        req = CheckoutRequest(
            note="Big checkout",
            lines=[CheckoutLine(product_id=product.id, quantity=22)]
        )
        
        tx, picked = prepare_checkout(db, user, req)
        
        print(f"\n=== TRANSACTION LINES AFTER PREPARE ===")
        db.refresh(tx)
        for line in tx.transaction_lines:
            pkg = db.query(Package).get(line.package_id)
            print(f"Line {line.id}: Package {pkg.barcode} (id={pkg.id}), qty={line.quantity_change}")
        
        # Check for duplicates
        package_ids = [line.package_id for line in tx.transaction_lines]
        print(f"\nPackage IDs in transaction: {package_ids}")
        print(f"Unique package IDs: {set(package_ids)}")
        
        assert len(package_ids) == len(set(package_ids)), \
            f"DUPLICATE PACKAGE IDS IN TRANSACTION LINES: {package_ids}"
        
        # Finalize and check again
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx.id))
        
        print(f"\n=== AFTER FINALIZE ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).order_by(Package.seq).all()
        
        for i, pkg in enumerate(packages, 1):
            print(f"Package {i}: {pkg.units_remaining} units")
            
            # Find transaction lines for this package
            lines_for_pkg = [l for l in tx.transaction_lines if l.package_id == pkg.id]
            print(f"  Transaction lines: {len(lines_for_pkg)}")
            for line in lines_for_pkg:
                print(f"    - Line {line.id}: quantity_change={line.quantity_change}")
        
        # ASSERTIONS
        assert packages[0].units_remaining == 0, "Package 1 should be empty"
        assert packages[1].units_remaining == 0, "Package 2 should be empty"
        assert packages[2].units_remaining == 8, f"Package 3 should have 8 units, got {packages[2].units_remaining}"
