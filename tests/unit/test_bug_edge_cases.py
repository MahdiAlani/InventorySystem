"""
Additional edge case tests to trigger the unit counting bug

Testing scenarios that might cause:
- Units being added when they shouldn't
- More units deducted than exist
"""

import pytest
from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.services.inventory import receive_batch, prepare_checkout, finalize_checkout
from app.services.transactions import revert_transaction
from app.schemas.check_in import CheckInBatch, CheckInLine
from app.schemas.check_out import CheckoutRequest, CheckoutLine, CheckoutConfirmRequest
from app.models import Product, Lot, Package, Transaction, TransactionLine, User
from app.models.enums import PackageStatus, TxType, TransactionStatus


class TestBugScenarios:
    """Try to recreate the reported bugs"""
    
    def test_checkout_then_cancel_then_checkout_again(self, db: Session, seed_test_data):
        """
        Scenario: Prepare checkout → Cancel → Prepare again
        Potential bug: Units might get double-reserved or incorrectly tracked
        """
        product = Product(
            name="Test Product",
            ref="BUG001",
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
        
        # Check in 2 packages
        checkin = CheckInBatch(
            note="Stock",
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="LOT001",
                quantity=2,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        receive_batch(db, user, checkin)
        
        print("\n=== INITIAL STATE ===")
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
        for pkg in packages:
            print(f"{pkg.barcode}: {pkg.units_remaining} units, reserved_by={pkg.reserved_by_id}")
        
        # First checkout attempt
        req = CheckoutRequest(
            note="First attempt",
            lines=[CheckoutLine(product_id=product.id, quantity=5)]
        )
        tx1, _ = prepare_checkout(db, user, req)
        
        print("\n=== AFTER FIRST PREPARE ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
        for pkg in packages:
            print(f"{pkg.barcode}: {pkg.units_remaining} units, reserved_by={pkg.reserved_by_id}")
        
        # Cancel it (delete transaction)
        from app.services.inventory import cancel_pending_checkout
        cancel_pending_checkout(db, user, tx1.id)
        
        print("\n=== AFTER CANCEL ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
        for pkg in packages:
            print(f"{pkg.barcode}: {pkg.units_remaining} units, reserved_by={pkg.reserved_by_id}")
        
        # Second checkout attempt
        req2 = CheckoutRequest(
            note="Second attempt",
            lines=[CheckoutLine(product_id=product.id, quantity=12)]
        )
        tx2, picked = prepare_checkout(db, user, req2)
        
        print("\n=== AFTER SECOND PREPARE ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
        for pkg in packages:
            print(f"{pkg.barcode}: {pkg.units_remaining} units, reserved_by={pkg.reserved_by_id}")
        
        # Finalize
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx2.id))
        
        print("\n=== AFTER FINALIZE ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
        for pkg in packages:
            print(f"{pkg.barcode}: {pkg.units_remaining} units, reserved_by={pkg.reserved_by_id}")
        
        # Should have 8 units remaining (20 - 12)
        total = sum(pkg.units_remaining for pkg in packages)
        assert total == 8, f"Expected 8 units remaining, got {total}"
    
    def test_checkout_revert_checkout_again(self, db: Session, seed_test_data):
        """
        Scenario: Complete checkout → Revert → Checkout again
        Bug potential: Units might not restore correctly
        """
        product = Product(
            name="Test Product",
            ref="BUG002",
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
        
        # Check in 3 packages (30 units)
        checkin = CheckInBatch(
            note="Stock",
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="LOT001",
                quantity=3,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        receive_batch(db, user, checkin)
        
        # Checkout 15 units
        req = CheckoutRequest(
            note="First checkout",
            lines=[CheckoutLine(product_id=product.id, quantity=15)]
        )
        tx, _ = prepare_checkout(db, user, req)
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx.id))
        
        print("\n=== AFTER FIRST CHECKOUT ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).order_by(Package.seq).all()
        for pkg in packages:
            print(f"{pkg.barcode}: {pkg.units_remaining} units")
        total_after_checkout = sum(pkg.units_remaining for pkg in packages)
        print(f"Total: {total_after_checkout}")
        
        assert total_after_checkout == 15, f"After checkout, expected 15 units, got {total_after_checkout}"
        
        # Revert the checkout
        revert_transaction(tx.id, db)
        
        print("\n=== AFTER REVERT ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).order_by(Package.seq).all()
        for pkg in packages:
            print(f"{pkg.barcode}: {pkg.units_remaining} units")
        total_after_revert = sum(pkg.units_remaining for pkg in packages)
        print(f"Total: {total_after_revert}")
        
        assert total_after_revert == 30, f"After revert, expected 30 units, got {total_after_revert}"
        
        # Do another checkout
        req2 = CheckoutRequest(
            note="Second checkout",
            lines=[CheckoutLine(product_id=product.id, quantity=8)]
        )
        tx2, _ = prepare_checkout(db, user, req2)
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx2.id))
        
        print("\n=== AFTER SECOND CHECKOUT ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).order_by(Package.seq).all()
        for pkg in packages:
            print(f"{pkg.barcode}: {pkg.units_remaining} units")
        total_final = sum(pkg.units_remaining for pkg in packages)
        print(f"Total: {total_final}")
        
        assert total_final == 22, f"Final total should be 22 units, got {total_final}"
    
    def test_partial_package_usage_accumulation(self, db: Session, seed_test_data):
        """
        Scenario: Multiple small checkouts that partially use packages
        Bug potential: Rounding errors or accumulation bugs
        """
        product = Product(
            name="Test Product",
            ref="BUG003",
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
        
        # Check in 1 package (10 units)
        checkin = CheckInBatch(
            note="Stock",
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="LOT001",
                quantity=1,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        receive_batch(db, user, checkin)
        
        # Do 9 checkouts of 1 unit each
        for i in range(1, 10):
            print(f"\n=== Checkout {i}: 1 unit ===")
            
            db.expire_all()
            pkg = db.query(Package).join(Lot).filter(Lot.product_id == product.id).first()
            before = pkg.units_remaining
            print(f"Before: {before} units")
            
            req = CheckoutRequest(
                note=f"Checkout {i}",
                lines=[CheckoutLine(product_id=product.id, quantity=1)]
            )
            tx, _ = prepare_checkout(db, user, req)
            finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx.id))
            
            db.expire_all()
            pkg = db.query(Package).join(Lot).filter(Lot.product_id == product.id).first()
            after = pkg.units_remaining
            print(f"After: {after} units")
            
            expected = 10 - i
            assert after == expected, f"After {i} checkouts, expected {expected} units, got {after}"
        
        # Final package should have exactly 1 unit
        db.expire_all()
        pkg = db.query(Package).join(Lot).filter(Lot.product_id == product.id).first()
        assert pkg.units_remaining == 1, f"Final units should be 1, got {pkg.units_remaining}"
    
    def test_database_constraint_violation_check(self, db: Session, seed_test_data):
        """
        Check if units_remaining can go negative (should be prevented)
        """
        product = Product(
            name="Test Product",
            ref="BUG004",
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
        
        # Check in 1 package
        checkin = CheckInBatch(
            note="Stock",
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="LOT001",
                quantity=1,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        receive_batch(db, user, checkin)
        
        # Try to checkout more than available (should fail)
        req = CheckoutRequest(
            note="Over checkout",
            lines=[CheckoutLine(product_id=product.id, quantity=15)]  # Only 10 available
        )
        
        with pytest.raises(ValueError, match="Insufficient stock"):
            prepare_checkout(db, user, req)
        
        # Verify package still has 10 units
        pkg = db.query(Package).join(Lot).filter(Lot.product_id == product.id).first()
        assert pkg.units_remaining == 10


class TestRevertScenarios:
    """Test transaction reverting for expiration-only products"""
    
    def test_revert_checkin_removes_packages(self, db: Session, seed_test_data):
        """
        Revert a check-in - packages should be deleted
        Bug potential: Units might linger or get corrupted
        """
        product = Product(
            name="Test Product",
            ref="REV001",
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
        
        # Check in 3 packages
        checkin = CheckInBatch(
            note="Stock",
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="LOT001",
                quantity=3,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        tx = receive_batch(db, user, checkin)
        
        print("\n=== AFTER CHECK-IN ===")
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
        print(f"Packages: {len(packages)}")
        for pkg in packages:
            print(f"  {pkg.barcode}: {pkg.units_remaining} units")
        
        assert len(packages) == 3
        total = sum(pkg.units_remaining for pkg in packages)
        assert total == 30
        
        # Revert the check-in
        revert_transaction(tx.id, db)
        
        print("\n=== AFTER REVERT ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
        print(f"Packages: {len(packages)}")
        
        assert len(packages) == 0, f"All packages should be deleted, found {len(packages)}"
        
        # Transaction should be gone
        reverted_tx = db.query(Transaction).filter(Transaction.id == tx.id).first()
        assert reverted_tx is None, "Transaction should be deleted"
    
    def test_revert_checkout_restores_units(self, db: Session, seed_test_data):
        """
        Revert a checkout - units should be restored
        Bug potential: Units might not restore correctly
        """
        product = Product(
            name="Test Product",
            ref="REV002",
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
        
        # Check in 3 packages
        checkin = CheckInBatch(
            note="Stock",
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="LOT001",
                quantity=3,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        receive_batch(db, user, checkin)
        
        # Checkout 22 units (will span all 3 packages: 10 + 10 + 2)
        req = CheckoutRequest(
            note="Test checkout",
            lines=[CheckoutLine(product_id=product.id, quantity=22)]
        )
        tx, _ = prepare_checkout(db, user, req)
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx.id))
        
        print("\n=== AFTER CHECKOUT ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).order_by(Package.seq).all()
        for i, pkg in enumerate(packages, 1):
            print(f"Package {i}: {pkg.units_remaining} units")
        
        before_revert = [pkg.units_remaining for pkg in packages]
        assert before_revert == [0, 0, 8], f"Expected [0, 0, 8], got {before_revert}"
        
        # Revert the checkout
        print("\n=== REVERTING ===")
        revert_transaction(tx.id, db)
        
        print("\n=== AFTER REVERT ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).order_by(Package.seq).all()
        for i, pkg in enumerate(packages, 1):
            print(f"Package {i}: {pkg.units_remaining} units")
        
        after_revert = [pkg.units_remaining for pkg in packages]
        assert after_revert == [10, 10, 10], f"Expected [10, 10, 10], got {after_revert}"
        
        total = sum(pkg.units_remaining for pkg in packages)
        assert total == 30, f"Total should be restored to 30, got {total}"
    
    def test_revert_multiple_times(self, db: Session, seed_test_data):
        """
        Check in → Checkout → Revert checkout → Checkout again → Revert again
        Bug potential: Multiple reverts might cause accumulation errors
        """
        product = Product(
            name="Test Product",
            ref="REV003",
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
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="LOT001",
                quantity=2,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        receive_batch(db, user, checkin)
        
        for cycle in range(1, 4):
            print(f"\n=== CYCLE {cycle} ===")
            
            # Checkout
            req = CheckoutRequest(
                note=f"Checkout {cycle}",
                lines=[CheckoutLine(product_id=product.id, quantity=7)]
            )
            tx, _ = prepare_checkout(db, user, req)
            finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx.id))
            
            db.expire_all()
            packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).order_by(Package.seq).all()
            after_checkout = sum(pkg.units_remaining for pkg in packages)
            print(f"After checkout: {after_checkout} units (expected 13)")
            assert after_checkout == 13, f"After checkout, expected 13 units, got {after_checkout}"
            
            # Revert
            revert_transaction(tx.id, db)
            
            db.expire_all()
            packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).order_by(Package.seq).all()
            after_revert = sum(pkg.units_remaining for pkg in packages)
            print(f"After revert: {after_revert} units (expected 20)")
            assert after_revert == 20, f"After revert, expected 20 units, got {after_revert}"


class TestCancelledAndTimedOutTransactions:
    """Test cancelled and expired/stale transactions"""
    
    def test_cancel_pending_checkout_clears_reservations(self, db: Session, seed_test_data):
        """
        Cancel a pending checkout - reservations should be cleared
        Bug potential: Reserved packages might stay locked
        """
        product = Product(
            name="Test Product",
            ref="CAN001",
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
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="LOT001",
                quantity=2,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        receive_batch(db, user, checkin)
        
        # Prepare checkout (creates reservations)
        req = CheckoutRequest(
            note="Test checkout",
            lines=[CheckoutLine(product_id=product.id, quantity=12)]
        )
        tx, _ = prepare_checkout(db, user, req)
        
        print("\n=== AFTER PREPARE ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).order_by(Package.seq).all()
        for pkg in packages:
            print(f"{pkg.barcode}: reserved_by={pkg.reserved_by_id}, units={pkg.units_remaining}")
        
        # Both packages should be reserved
        assert all(pkg.reserved_by_id == user.id for pkg in packages), "Packages should be reserved"
        assert all(pkg.units_remaining == 10 for pkg in packages), "Units should still be 10 each"
        
        # Cancel the checkout
        from app.services.inventory import cancel_pending_checkout
        cancel_pending_checkout(db, user, tx.id)
        
        print("\n=== AFTER CANCEL ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).order_by(Package.seq).all()
        for pkg in packages:
            print(f"{pkg.barcode}: reserved_by={pkg.reserved_by_id}, units={pkg.units_remaining}")
        
        # Reservations should be cleared
        assert all(pkg.reserved_by_id is None for pkg in packages), "Reservations should be cleared"
        assert all(pkg.reserved_at is None for pkg in packages), "Reserved_at should be cleared"
        assert all(pkg.units_remaining == 10 for pkg in packages), "Units should still be 10 each"
        
        # Transaction status should be updated or transaction might still exist
        # (Implementation detail - main thing is reservations are cleared)
        print("Checkout cancelled successfully")
    
    def test_expire_stale_checkouts(self, db: Session, seed_test_data):
        """
        Test automatic expiration of stale checkouts
        Bug potential: Stale reservations might not clear properly
        """
        product = Product(
            name="Test Product",
            ref="EXP001",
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
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="LOT001",
                quantity=2,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        receive_batch(db, user, checkin)
        
        # Create a pending checkout
        req = CheckoutRequest(
            note="Stale checkout",
            lines=[CheckoutLine(product_id=product.id, quantity=8)]
        )
        tx, _ = prepare_checkout(db, user, req)
        
        print("\n=== BEFORE EXPIRE ===")
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
        reserved_count = sum(1 for pkg in packages if pkg.reserved_by_id is not None)
        print(f"Reserved packages: {reserved_count}")
        assert reserved_count == 1, "Should have 1 reserved package"
        
        # Manually age the transaction by updating created_at
        from datetime import datetime
        old_time = datetime.utcnow() - timedelta(hours=25)  # 25 hours ago
        tx.created_at = old_time
        db.commit()
        
        # Run expire stale checkouts
        from app.services.inventory import expire_stale_checkouts
        expire_stale_checkouts(db)
        
        print("\n=== AFTER EXPIRE ===")
        
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
        for pkg in packages:
            print(f"{pkg.barcode}: reserved_by={pkg.reserved_by_id}")
        
        # All reservations should be cleared
        reserved_after = sum(1 for pkg in packages if pkg.reserved_by_id is not None)
        assert reserved_after == 0, f"All reservations should be cleared, found {reserved_after}"
        
        # Transaction might still exist but should be marked as cancelled or removed
        # (depending on implementation - just check reservations are cleared)
        print("Stale checkout processed successfully")
    
    def test_cancel_then_immediate_checkout(self, db: Session, seed_test_data):
        """
        Cancel checkout → Immediately checkout again
        Bug potential: Race condition or stale reservation data
        """
        product = Product(
            name="Test Product",
            ref="CAN002",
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
        
        # Check in 3 packages
        checkin = CheckInBatch(
            note="Stock",
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="LOT001",
                quantity=3,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        receive_batch(db, user, checkin)
        
        # Prepare and cancel 5 times in a row
        from app.services.inventory import cancel_pending_checkout
        
        for i in range(1, 6):
            print(f"\n=== ITERATION {i} ===")
            
            # Prepare
            req = CheckoutRequest(
                note=f"Attempt {i}",
                lines=[CheckoutLine(product_id=product.id, quantity=15)]
            )
            tx, _ = prepare_checkout(db, user, req)
            
            # Immediately cancel
            cancel_pending_checkout(db, user, tx.id)
            
            # Verify state is clean
            db.expire_all()
            packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
            
            reserved = [pkg for pkg in packages if pkg.reserved_by_id is not None]
            print(f"Reserved packages after cancel: {len(reserved)}")
            assert len(reserved) == 0, f"Iteration {i}: Found {len(reserved)} reserved packages after cancel"
            
            total = sum(pkg.units_remaining for pkg in packages)
            assert total == 30, f"Iteration {i}: Total should be 30, got {total}"
        
        # Final successful checkout
        print("\n=== FINAL CHECKOUT ===")
        req = CheckoutRequest(
            note="Final",
            lines=[CheckoutLine(product_id=product.id, quantity=18)]
        )
        tx, _ = prepare_checkout(db, user, req)
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx.id))
        
        db.expire_all()
        packages = db.query(Package).join(Lot).filter(Lot.product_id == product.id).all()
        final_total = sum(pkg.units_remaining for pkg in packages)
        print(f"Final total: {final_total} (expected 12)")
        assert final_total == 12, f"Expected 12 units remaining, got {final_total}"
