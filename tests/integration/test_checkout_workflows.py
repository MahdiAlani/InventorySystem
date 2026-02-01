"""
Integration tests for complete checkout workflows

These tests simulate complete user workflows from check-in through checkout,
testing the interaction between multiple services and database operations.
"""

import pytest
from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.services.inventory import receive_batch, prepare_checkout, finalize_checkout
from app.schemas.check_in import CheckInBatch, CheckInLine
from app.schemas.check_out import CheckoutRequest, CheckoutLine, CheckoutConfirmRequest
from app.models import Product, Package, Transaction, User
from app.models.enums import TxType, TransactionStatus


class TestCompleteCheckoutWorkflow:
    """Test end-to-end checkout workflows"""
    
    def test_complete_checkout_flow_expiring_product(self, db: Session, seed_test_data):
        """
        Full workflow: Check in product -> Prepare checkout -> Finalize
        Verify units are tracked correctly through entire process
        """
        # Setup: Create product
        product = Product(
            name="Test Product",
            ref="INT001",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",            description="Test product description",
            reorder_threshold=5,
            allow_expiration=True,
            per_unit_threshold=True,
        )
        db.add(product)
        db.flush()
        
        user = User(email="test@test.com", first_name="Test", last_name="User", password_hash="hash")
        db.add(user)
        db.commit()
        
        # Step 1: Check in 3 packages (30 units total)
        checkin_payload = CheckInBatch(
            note="Initial stock",
            lines=[
                CheckInLine(
                    product_id=product.id,
                    lot_number="LOT001",
                    quantity=3,  # 3 packages
                    storage_location_id=seed_test_data["location_id"],
                    expiration=date.today() + timedelta(days=30),
                )
            ]
        )
        
        tx_checkin = receive_batch(db, user, checkin_payload)
        assert tx_checkin.status == TransactionStatus.completed
        
        # Verify: 3 packages created with 10 units each
        packages = db.query(Package).all()
        assert len(packages) == 3
        assert all(pkg.units_remaining == 10 for pkg in packages)
        
        # Verify: Stock level is 30 units
        from app.services.inventory import get_stock_level_for_product
        stock = get_stock_level_for_product(product, db)
        assert stock == 30
        
        # Step 2: Prepare checkout for 15 units
        checkout_payload = CheckoutRequest(
            note="Test checkout",
            lines=[CheckoutLine(product_id=product.id, quantity=15)]
        )
        
        tx_checkout, picked = prepare_checkout(db, user, checkout_payload)
        assert tx_checkout.status == TransactionStatus.pending
        
        # Verify: 2 packages reserved (10 + 5 units)
        assert len(picked) == 2
        assert sum(units for _, units in picked) == 15
        
        # Verify: Stock level reflects reservation (still 30 in this implementation)
        # Reserved packages might or might not count depending on implementation
        
        # Step 3: Finalize checkout
        confirm_payload = CheckoutConfirmRequest(checkout_id=tx_checkout.id)
        tx_final = finalize_checkout(db, user, confirm_payload)
        assert tx_final.status == TransactionStatus.completed
        
        # Verify: Units deducted correctly
        db.expire_all()  # Clear session cache
        packages = db.query(Package).order_by(Package.seq).all()
        assert packages[0].units_remaining == 0  # First package fully used
        assert packages[1].units_remaining == 5  # Second package partially used
        assert packages[2].units_remaining == 10  # Third package untouched
        
        # Verify: Final stock level is 15 units
        stock = get_stock_level_for_product(product, db)
        assert stock == 15
        
        # Verify: Transaction lines recorded correctly
        assert len(tx_final.transaction_lines) == 2
        assert sum(line.quantity_change for line in tx_final.transaction_lines) == 15
    
    def test_multiple_sequential_checkouts(self, db: Session, seed_test_data):
        """
        Test multiple checkouts from same initial stock.
        Verify FIFO allocation and accurate unit tracking.
        """
        # Setup
        product = Product(
            name="Test Product",
            ref="INT002",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",            description="Test product description",
            reorder_threshold=5,
            allow_expiration=True,
            per_unit_threshold=True,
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
                lot_number="LOT",
                quantity=2,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        receive_batch(db, user, checkin)
        
        # First checkout: 6 units
        tx1, _ = prepare_checkout(db, user, CheckoutRequest(
            note="Checkout 1",
            lines=[CheckoutLine(product_id=product.id, quantity=6)]
        ))
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx1.id))
        
        # Verify: First package has 4 units left
        db.expire_all()
        packages = db.query(Package).order_by(Package.seq).all()
        assert packages[0].units_remaining == 4
        assert packages[1].units_remaining == 10
        
        # Second checkout: 8 units
        tx2, _ = prepare_checkout(db, user, CheckoutRequest(
            note="Checkout 2",
            lines=[CheckoutLine(product_id=product.id, quantity=8)]
        ))
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx2.id))
        
        # Verify: First package depleted, second has 6 units left
        db.expire_all()
        packages = db.query(Package).order_by(Package.seq).all()
        assert packages[0].units_remaining == 0
        assert packages[1].units_remaining == 6
        
        # Verify: Total stock is 6 units
        from app.services.inventory import get_stock_level_for_product
        assert get_stock_level_for_product(product, db) == 6
    
    def test_checkout_then_revert_restores_state(self, db: Session, seed_test_data):
        """
        Test that reverting a checkout correctly restores system state
        """
        # Setup
        product = Product(
            name="Test Product",
            ref="INT003",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",            description="Test product description",
            reorder_threshold=5,
            allow_expiration=True,
            per_unit_threshold=True,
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
                lot_number="LOT",
                quantity=1,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        receive_batch(db, user, checkin)
        
        # Initial state
        from app.services.inventory import get_stock_level_for_product
        initial_stock = get_stock_level_for_product(product, db)
        assert initial_stock == 10
        
        # Checkout 7 units
        tx, _ = prepare_checkout(db, user, CheckoutRequest(
            note="Checkout",
            lines=[CheckoutLine(product_id=product.id, quantity=7)]
        ))
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx.id))
        
        # Verify checkout reduced stock
        stock_after = get_stock_level_for_product(product, db)
        assert stock_after == 3
        
        # Revert checkout
        from app.services.transactions import revert_transaction
        revert_transaction(tx.id, db)
        
        # Verify: Stock restored to original
        db.expire_all()
        stock_restored = get_stock_level_for_product(product, db)
        assert stock_restored == initial_stock
    
    def test_concurrent_checkout_reservations(self, db: Session, seed_test_data):
        """
        Simulate two users attempting concurrent checkouts.
        Verify that reservations prevent conflicts.
        """
        # Setup
        product = Product(
            name="Test Product",
            ref="INT004",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",            description="Test product description",
            reorder_threshold=5,
            allow_expiration=True,
        )
        db.add(product)
        db.flush()
        
        user1 = User(email="user1@test.com", first_name="User", last_name="One", password_hash="hash")
        user2 = User(email="user2@test.com", first_name="User", last_name="Two", password_hash="hash")
        db.add_all([user1, user2])
        db.commit()
        
        # Check in 1 package (10 units)
        checkin = CheckInBatch(
            note="Stock",
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="LOT",
                quantity=1,
                storage_location_id=seed_test_data["location_id"],
                expiration=date.today() + timedelta(days=30),
            )]
        )
        receive_batch(db, user1, checkin)
        
        # User 1 prepares checkout for 8 units
        tx1, _ = prepare_checkout(db, user1, CheckoutRequest(
            note="User1 checkout",
            lines=[CheckoutLine(product_id=product.id, quantity=8)]
        ))
        
        # Package is now reserved to user1
        pkg = db.query(Package).first()
        assert pkg.reserved_by_id == user1.id
        
        # User 2 tries to prepare checkout for 5 units
        # Should fail because only 10 units exist and 8 are reserved
        with pytest.raises(ValueError, match="Insufficient stock"):
            prepare_checkout(db, user2, CheckoutRequest(
                note="User2 checkout",
                lines=[CheckoutLine(product_id=product.id, quantity=5)]
            ))


class TestCheckInEdgeCases:
    """Integration tests for check-in edge cases"""
    
    def test_checkin_to_multiple_lots(self, db: Session, seed_test_data):
        """Test checking in multiple lots in single transaction"""
        # Setup
        product = Product(
            name="Test Product",
            ref="INT005",
            category_id=seed_test_data["category_id"],
            supplier="Test Supplier",
            units_per_package=10,
            uom_id=seed_test_data["uom_id"],
            storage_temp="RT",            description="Test product description",
            reorder_threshold=5,
        )
        db.add(product)
        db.commit()
        
        user = User(email="test@test.com", first_name="Test", last_name="User", password_hash="hash")
        db.add(user)
        db.commit()
        
        # Check in 2 different lots
        checkin = CheckInBatch(
            note="Multi-lot checkin",
            lines=[
                CheckInLine(
                    product_id=product.id,
                    lot_number="LOT_A",
                    quantity=2,
                    storage_location_id=seed_test_data["location_id"],
                    expiration=date.today() + timedelta(days=30),
                ),
                CheckInLine(
                    product_id=product.id,
                    lot_number="LOT_B",
                    quantity=3,
                    storage_location_id=seed_test_data["location_id"],
                    expiration=date.today() + timedelta(days=60),
                ),
            ]
        )
        
        tx = receive_batch(db, user, checkin)
        
        # Verify: 5 total packages created
        packages = db.query(Package).all()
        assert len(packages) == 5
        
        # Verify: Packages distributed across 2 lots
        from app.models import Lot
        lots = db.query(Lot).all()
        assert len(lots) == 2
        
        lot_a = next(lot for lot in lots if lot.serial == "LOT_A")
        lot_b = next(lot for lot in lots if lot.serial == "LOT_B")
        
        assert len(lot_a.packages) == 2
        assert len(lot_b.packages) == 3
