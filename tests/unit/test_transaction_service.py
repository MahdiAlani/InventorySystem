"""
Unit tests for app.services.transactions module

Tests cover:
- Transaction creation and validation
- Transaction reversal (check-in, check-out, adjust)
- Transaction line management
- Package state restoration during revert
- Edge cases (reverting transactions with subsequent activity)
"""

import pytest
from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.services.transactions import (
    revert_transaction,
    create_transaction,
    delete_transaction,
)
from app.models import Product, Lot, Package, Transaction, TransactionLine, User
from app.models.enums import PackageStatus, TxType, TransactionStatus
from app.schemas.transaction import TransactionCreate


class TestTransactionReversal:
    """Test revert_transaction function for different transaction types"""
    
    def test_revert_checkin_deletes_packages(self, db: Session, seed_test_data):
        """Reverting check-in should delete packages that were created"""
        # Setup: Create check-in transaction
        product = Product(
            name="Test Product",
            ref="TP020",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",            description="Test product description",
            reorder_threshold=5,
        )
        db.add(product)
        db.flush()
        
        user = User(email="test@test.com", first_name="Test", last_name="User", password_hash="hash")
        db.add(user)
        db.flush()
        
        lot = Lot(product_id=product.id, serial="LOT1", storage_location_id=seed_test_data["location_id"])
        db.add(lot)
        db.flush()
        
        # Create packages via check-in
        pkg1 = Package(lot_id=lot.id, seq=1, barcode="PKG1", units_remaining=10,
                      storage_location_id=seed_test_data["location_id"], status=PackageStatus.stock)
        pkg2 = Package(lot_id=lot.id, seq=2, barcode="PKG2", units_remaining=10,
                      storage_location_id=seed_test_data["location_id"], status=PackageStatus.stock)
        db.add_all([pkg1, pkg2])
        db.flush()
        
        # Create check-in transaction
        tx = Transaction(user_id=user.id, type=TxType.check_in, note="Test", status=TransactionStatus.completed)
        db.add(tx)
        db.flush()
        
        line1 = TransactionLine(transaction_id=tx.id, package_id=pkg1.id, quantity_change=10)
        line2 = TransactionLine(transaction_id=tx.id, package_id=pkg2.id, quantity_change=10)
        db.add_all([line1, line2])
        db.commit()
        
        # Test: Revert transaction
        result = revert_transaction(tx.id, db)
        
        # Verify: Packages should be deleted
        assert db.query(Package).count() == 0
        
        # Verify: Transaction should be deleted
        assert db.query(Transaction).filter(Transaction.id == tx.id).count() == 0
        
        # Verify: Result indicates success
        assert result["ok"] is True
        assert result["reverted"] is True
    
    def test_revert_checkin_fails_if_package_has_activity(self, db: Session, seed_test_data):
        """Reverting check-in should fail if packages have been used in other transactions"""
        # Setup
        product = Product(
            name="Test Product",
            ref="TP021",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",            description="Test product description",
            reorder_threshold=5,
        )
        db.add(product)
        db.flush()
        
        user = User(email="test@test.com", first_name="Test", last_name="User", password_hash="hash")
        db.add(user)
        db.flush()
        
        lot = Lot(product_id=product.id, serial="LOT1", storage_location_id=seed_test_data["location_id"])
        db.add(lot)
        db.flush()
        
        pkg = Package(lot_id=lot.id, seq=1, barcode="PKG1", units_remaining=10,
                     storage_location_id=seed_test_data["location_id"], status=PackageStatus.stock)
        db.add(pkg)
        db.flush()
        
        # Create check-in transaction
        tx_checkin = Transaction(user_id=user.id, type=TxType.check_in, note="Check-in", 
                                status=TransactionStatus.completed)
        db.add(tx_checkin)
        db.flush()
        
        line_checkin = TransactionLine(transaction_id=tx_checkin.id, package_id=pkg.id, quantity_change=10)
        db.add(line_checkin)
        db.flush()
        
        # Create subsequent checkout transaction using same package
        tx_checkout = Transaction(user_id=user.id, type=TxType.check_out, note="Checkout",
                                 status=TransactionStatus.completed)
        db.add(tx_checkout)
        db.flush()
        
        line_checkout = TransactionLine(transaction_id=tx_checkout.id, package_id=pkg.id, quantity_change=5)
        db.add(line_checkout)
        db.commit()
        
        # Test: Try to revert check-in
        from fastapi import HTTPException
        with pytest.raises(HTTPException, match="subsequent activity"):
            revert_transaction(tx_checkin.id, db)
    
    def test_revert_checkout_restores_units(self, db: Session, seed_test_data):
        """Reverting checkout should restore units to packages"""
        # Setup
        product = Product(
            name="Test Product",
            ref="TP022",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",            description="Test product description",
            reorder_threshold=5,
        )
        db.add(product)
        db.flush()
        
        user = User(email="test@test.com", first_name="Test", last_name="User", password_hash="hash")
        db.add(user)
        db.flush()
        
        lot = Lot(product_id=product.id, serial="LOT1", storage_location_id=seed_test_data["location_id"])
        db.add(lot)
        db.flush()
        
        pkg = Package(lot_id=lot.id, seq=1, barcode="PKG1", units_remaining=3,  # After checkout
                     storage_location_id=seed_test_data["location_id"], status=PackageStatus.stock)
        db.add(pkg)
        db.flush()
        
        # Create checkout transaction (took 7 units)
        tx = Transaction(user_id=user.id, type=TxType.check_out, note="Checkout", 
                        status=TransactionStatus.completed)
        db.add(tx)
        db.flush()
        
        line = TransactionLine(transaction_id=tx.id, package_id=pkg.id, quantity_change=7)
        db.add(line)
        db.commit()
        
        # Test: Revert checkout
        result = revert_transaction(tx.id, db)
        
        # Verify: Units should be restored (3 + 7 = 10)
        db.refresh(pkg)
        assert pkg.units_remaining == 10
        
        # Verify: Reservation should be cleared
        assert pkg.reserved_by_id is None
        assert pkg.reserved_at is None
        
        # Verify: Transaction deleted
        assert db.query(Transaction).filter(Transaction.id == tx.id).count() == 0
    
    def test_revert_checkout_handles_multiple_packages(self, db: Session, seed_test_data):
        """Reverting checkout should restore units to all affected packages"""
        # Setup
        product = Product(
            name="Test Product",
            ref="TP023",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",            description="Test product description",
            reorder_threshold=5,
        )
        db.add(product)
        db.flush()
        
        user = User(email="test@test.com", first_name="Test", last_name="User", password_hash="hash")
        db.add(user)
        db.flush()
        
        lot = Lot(product_id=product.id, serial="LOT1", storage_location_id=seed_test_data["location_id"])
        db.add(lot)
        db.flush()
        
        pkg1 = Package(lot_id=lot.id, seq=1, barcode="PKG1", units_remaining=2,
                      storage_location_id=seed_test_data["location_id"], status=PackageStatus.stock)
        pkg2 = Package(lot_id=lot.id, seq=2, barcode="PKG2", units_remaining=5,
                      storage_location_id=seed_test_data["location_id"], status=PackageStatus.stock)
        db.add_all([pkg1, pkg2])
        db.flush()
        
        tx = Transaction(user_id=user.id, type=TxType.check_out, note="Checkout",
                        status=TransactionStatus.completed)
        db.add(tx)
        db.flush()
        
        line1 = TransactionLine(transaction_id=tx.id, package_id=pkg1.id, quantity_change=8)
        line2 = TransactionLine(transaction_id=tx.id, package_id=pkg2.id, quantity_change=5)
        db.add_all([line1, line2])
        db.commit()
        
        # Test: Revert
        result = revert_transaction(tx.id, db)
        
        # Verify: Both packages restored
        db.refresh(pkg1)
        db.refresh(pkg2)
        assert pkg1.units_remaining == 10
        assert pkg2.units_remaining == 10

    def test_revert_non_completed_transaction_fails(self, db: Session, seed_test_data):
        """Reverting non-completed transactions (pending/in-progress) should fail"""
        from fastapi import HTTPException
        
        # Setup
        product = Product(
            name="Test Product",
            ref="TP025",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",
            description="Test product description",
            reorder_threshold=5,
        )
        db.add(product)
        db.flush()
        
        user = User(email="test@test.com", first_name="Test", last_name="User", password_hash="hash")
        db.add(user)
        db.flush()
        
        lot = Lot(product_id=product.id, serial="LOT1", storage_location_id=seed_test_data["location_id"])
        db.add(lot)
        db.flush()
        
        pkg = Package(lot_id=lot.id, seq=1, barcode="PKG1", units_remaining=10,
                     storage_location_id=seed_test_data["location_id"], status=PackageStatus.stock)
        db.add(pkg)
        db.flush()
        
        # Create pending check-out transaction
        tx_pending = Transaction(user_id=user.id, type=TxType.check_out, note="Pending checkout",
                                status=TransactionStatus.pending)
        db.add(tx_pending)
        db.flush()
        
        line = TransactionLine(transaction_id=tx_pending.id, package_id=pkg.id, quantity_change=5)
        db.add(line)
        db.commit()
        
        # Test: Try to revert pending transaction
        with pytest.raises(HTTPException, match="Cannot revert: only completed transactions can be reverted"):
            revert_transaction(tx_pending.id, db)
        
        # Verify: Transaction still exists
        assert db.query(Transaction).filter(Transaction.id == tx_pending.id).count() == 1
        
        # Create cancelled check-out transaction
        tx_cancelled = Transaction(user_id=user.id, type=TxType.check_out, note="Cancelled checkout",
                                    status=TransactionStatus.cancelled)
        db.add(tx_cancelled)
        db.flush()
        
        line2 = TransactionLine(transaction_id=tx_cancelled.id, package_id=pkg.id, quantity_change=3)
        db.add(line2)
        db.commit()
        
        # Test: Try to revert cancelled transaction
        with pytest.raises(HTTPException, match="Cannot revert: only completed transactions can be reverted"):
            revert_transaction(tx_cancelled.id, db)
        
        # Verify: Transaction still exists
        assert db.query(Transaction).filter(Transaction.id == tx_cancelled.id).count() == 1


class TestTransactionCreation:
    """Test transaction creation validation"""
    
    def test_create_transaction_requires_valid_user(self, db: Session, seed_test_data):
        """Creating transaction should fail if user doesn't exist"""
        from fastapi import HTTPException
        
        # Test: Try to create transaction with non-existent user
        data = TransactionCreate(
            user_id=99999,  # Non-existent
            type=TxType.check_in,
            note="Test",
            status=TransactionStatus.pending,
        )
        
        # Verify: Should raise HTTPException
        with pytest.raises(HTTPException, match="User not found"):
            create_transaction(data, db)
