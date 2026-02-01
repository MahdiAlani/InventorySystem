"""
Test to recreate the exact Access hFSH bug scenario

Product: Access hFSH (SKU 33520)
Configuration: Expiration enabled, Packages-only disabled, Per-unit threshold disabled
Units per package: 2

This test recreates the EXACT transaction history from the bug report.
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
from app.services.transactions import revert_transaction
from app.schemas.check_in import CheckInBatch, CheckInLine
from app.schemas.check_out import CheckoutRequest, CheckoutLine, CheckoutConfirmRequest
from app.models import Product, Lot, Package, Transaction, TransactionLine, User
from app.models.enums import PackageStatus, TxType, TransactionStatus


class TestAccessHFSHBugScenario:
    """Recreate the exact Access hFSH transaction history"""
    
    def test_exact_access_hfsh_scenario(self, db: Session, seed_test_data):
        """
        Recreate the EXACT scenario from the bug report.
        
        Key observations:
        - Lot 572177 has MANY reverted checkouts
        - Each revert should restore units, but maybe they don't?
        - Multiple reverts on same package might cause accumulation
        """
        
        # ===== SETUP PRODUCT =====
        product = Product(
            name="Access hFSH",
            ref="33520",
            category_id=seed_test_data["category_id"],
            supplier="Glenbio/Cardimed",
            units_per_package=2,  # CRITICAL: 2 units per package
            uom_id=seed_test_data["uom_id"],
            storage_temp="2-8°C",
            description="Immunology reagent",
            reorder_threshold=2,
            product_stability=28,  # 28 days
            allow_expiration=True,      # ENABLED
            per_unit_threshold=False,   # DISABLED - package-based counting
            packages_only=False,        # DISABLED - can use partial packages
        )
        db.add(product)
        db.flush()
        
        user = User(email="arub.khan@lab.com", first_name="Arub", last_name="Khan", password_hash="hash")
        db.add(user)
        db.commit()
        
        print(f"\n{'='*80}")
        print(f"PRODUCT: {product.name} (SKU: {product.ref})")
        print(f"Units per package: {product.units_per_package}")
        print(f"Configuration: Expiration=ON, Per-unit=OFF, Packages-only=OFF")
        print(f"{'='*80}\n")
        
        # ===== 1. INITIAL STOCKING - LOT 572177 =====
        # Note: Based on the barcode pattern, 572177 was checked in AFTER 572225 (16:36 vs 16:18)
        # But in timeline, let's do 572225 first to match FIFO
        
        # ===== 2. LOT 572225 ACTIVITY =====
        print("=== 2025-12-04 16:18: Check In Lot 572225 (1 pkg) ===")
        checkin_572225_1 = CheckInBatch(
            note="Lot 572225 - initial",
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="572225",
                quantity=1,
                storage_location_id=seed_test_data["location_id"],
                expiration=date(2026, 2, 5),  # Expires Feb 5 (far in future)
            )]
        )
        receive_batch(db, user, checkin_572225_1)
        
        pkg_572225_01 = db.query(Package).join(Lot).filter(
            Lot.serial == "572225", Package.seq == 1
        ).first()
        print(f"Created: {pkg_572225_01.barcode}")
        print(f"Units: {pkg_572225_01.units_remaining}")
        
        # NOW check in Lot 572177 (later in time, but expires earlier)
        print("\n=== 2025-12-04 16:36: Check In Lot 572177 (1 pkg) ===")
        checkin_572177 = CheckInBatch(
            note="Initial stock - Lot 572177",
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="572177",
                quantity=1,  # 1 package = 2 units
                storage_location_id=seed_test_data["location_id"],
                expiration=date(2026, 2, 1),  # Expires Feb 1 (earlier than 572225 by 4 days)
            )]
        )
        tx1 = receive_batch(db, user, checkin_572177)
        
        pkg_572177_01 = db.query(Package).join(Lot).filter(
            Lot.serial == "572177", Package.seq == 1
        ).first()
        
        print(f"Created: {pkg_572177_01.barcode}")
        print(f"Units: {pkg_572177_01.units_remaining}")
        assert pkg_572177_01.units_remaining == 2, "Should have 2 units"

        
        # Checkout 1 unit - FIFO should pick 572177 (expires Jan 1, earliest)
        # But transaction history shows it came from 572225... 
        # Let's see what happens
        print("\n=== 2025-12-04 16:18: Check Out 1 unit (should use FIFO) ===")
        co1 = CheckoutRequest(
            note="Use 1 unit",
            lines=[CheckoutLine(product_id=product.id, quantity=1)]
        )
        tx_co1, picked = prepare_checkout(db, user, co1)
        print(f"FIFO picked from: {picked[0][0].barcode}")
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx_co1.id))
        
        picked_pkg = picked[0][0]
        db.refresh(picked_pkg)
        print(f"After checkout: {picked_pkg.barcode} has {picked_pkg.units_remaining} units")
        
        # Checkout final unit from same package
        print("\n=== 2025-12-11 14:16: Check Out 1 more unit ===")
        co2 = CheckoutRequest(
            note="Use another unit",
            lines=[CheckoutLine(product_id=product.id, quantity=1)]
        )
        tx_co2, picked2 = prepare_checkout(db, user, co2)
        print(f"FIFO picked from: {picked2[0][0].barcode}")
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx_co2.id))
        
        db.refresh(picked_pkg)
        print(f"After 2nd checkout: {picked_pkg.barcode} has {picked_pkg.units_remaining} units")

        
        # Check in 3 more packages to 572225
        print("\n=== 2025-12-19 11:29: Check In 3 more pkgs to Lot 572225 ===")
        checkin_572225_2 = CheckInBatch(
            note="Lot 572225 - restock",
            lines=[CheckInLine(
                product_id=product.id,
                lot_number="572225",
                quantity=3,
                storage_location_id=seed_test_data["location_id"],
                expiration=date(2026, 2, 16),  # Expires Feb 16
            )]
        )
        receive_batch(db, user, checkin_572225_2)
        
        pkgs_572225_new = db.query(Package).join(Lot).filter(
            Lot.serial == "572225", Package.seq > 1
        ).order_by(Package.seq).all()
        
        print(f"Created packages:")
        for pkg in pkgs_572225_new:
            print(f"  {pkg.barcode}: {pkg.units_remaining} units")
        
        # ===== 3. THE PROBLEM: MULTIPLE REVERTED CHECKOUTS ON LOT 572177 =====
        print(f"\n{'='*80}")
        print("CRITICAL SECTION: Multiple Reverted Checkouts on Lot 572177")
        print(f"{'='*80}\n")
        
        # Check state before the reverted checkouts
        db.refresh(pkg_572177_01)
        print(f"Lot 572177-01 before reverted checkouts: {pkg_572177_01.units_remaining} units")
        
        # 2026-01-06 12:03: Checkout 1 unit → REVERT
        print("\n=== 2026-01-06 12:03: Checkout 1 unit → REVERT ===")
        co3 = CheckoutRequest(note="Attempt 1", lines=[CheckoutLine(product_id=product.id, quantity=1)])
        tx_co3, _ = prepare_checkout(db, user, co3)
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx_co3.id))
        db.refresh(pkg_572177_01)
        print(f"After checkout: {pkg_572177_01.units_remaining} units")
        
        # REVERT IT
        revert_transaction(tx_co3.id, db)
        db.refresh(pkg_572177_01)
        print(f"After REVERT: {pkg_572177_01.units_remaining} units")
        assert pkg_572177_01.units_remaining == 2, f"After revert, should have 2 units, got {pkg_572177_01.units_remaining}"
        
        # 2026-01-06 12:05: Checkout 1 unit → REVERT
        print("\n=== 2026-01-06 12:05: Checkout 1 unit → REVERT ===")
        co4 = CheckoutRequest(note="Attempt 2", lines=[CheckoutLine(product_id=product.id, quantity=1)])
        tx_co4, _ = prepare_checkout(db, user, co4)
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx_co4.id))
        db.refresh(pkg_572177_01)
        print(f"After checkout: {pkg_572177_01.units_remaining} units")
        
        revert_transaction(tx_co4.id, db)
        db.refresh(pkg_572177_01)
        print(f"After REVERT: {pkg_572177_01.units_remaining} units")
        assert pkg_572177_01.units_remaining == 2, f"After 2nd revert, should have 2 units, got {pkg_572177_01.units_remaining}"
        
        # 2026-01-06 14:07: Checkout 1 unit → REVERT
        print("\n=== 2026-01-06 14:07: Checkout 1 unit → REVERT ===")
        co5 = CheckoutRequest(note="Attempt 3", lines=[CheckoutLine(product_id=product.id, quantity=1)])
        tx_co5, _ = prepare_checkout(db, user, co5)
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx_co5.id))
        db.refresh(pkg_572177_01)
        print(f"After checkout: {pkg_572177_01.units_remaining} units")
        
        revert_transaction(tx_co5.id, db)
        db.refresh(pkg_572177_01)
        print(f"After REVERT: {pkg_572177_01.units_remaining} units")
        assert pkg_572177_01.units_remaining == 2, f"After 3rd revert, should have 2 units, got {pkg_572177_01.units_remaining}"
        
        # 2026-01-09 16:47: Checkout 1 unit → REVERT
        print("\n=== 2026-01-09 16:47: Checkout 1 unit → REVERT ===")
        co6 = CheckoutRequest(note="Attempt 4", lines=[CheckoutLine(product_id=product.id, quantity=1)])
        tx_co6, _ = prepare_checkout(db, user, co6)
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx_co6.id))
        db.refresh(pkg_572177_01)
        print(f"After checkout: {pkg_572177_01.units_remaining} units")
        
        revert_transaction(tx_co6.id, db)
        db.refresh(pkg_572177_01)
        print(f"After REVERT: {pkg_572177_01.units_remaining} units")
        assert pkg_572177_01.units_remaining == 2, f"After 4th revert, should have 2 units, got {pkg_572177_01.units_remaining}"
        
        # 2026-01-09 16:49: SUCCESS - Checkout 1 unit from 572225-04
        print("\n=== 2026-01-09 16:49: SUCCESS - Checkout 1 unit from 572225-04 ===")
        # This should pick from lot 572225
        co7 = CheckoutRequest(note="Success from 572225", lines=[CheckoutLine(product_id=product.id, quantity=1)])
        tx_co7, picked = prepare_checkout(db, user, co7)
        print(f"Picked from: {picked[0][0].barcode}")
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx_co7.id))
        
        # 2026-01-09 16:51: Checkout 1 unit from 572225-04 → REVERT
        print("\n=== 2026-01-09 16:51: Checkout 1 unit from 572225-04 → REVERT ===")
        co8 = CheckoutRequest(note="From 572225 revert", lines=[CheckoutLine(product_id=product.id, quantity=1)])
        tx_co8, picked = prepare_checkout(db, user, co8)
        print(f"Picked from: {picked[0][0].barcode}")
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx_co8.id))
        
        pkg_picked = picked[0][0]
        units_before_revert = pkg_picked.units_remaining
        db.refresh(pkg_picked)
        print(f"Before revert: {pkg_picked.units_remaining} units")
        
        revert_transaction(tx_co8.id, db)
        db.refresh(pkg_picked)
        print(f"After revert: {pkg_picked.units_remaining} units")
        
        # MORE REVERTS ON 572177
        print("\n=== 2026-01-21 11:01: Checkout 1 unit → REVERT ===")
        co9 = CheckoutRequest(note="Attempt 5", lines=[CheckoutLine(product_id=product.id, quantity=1)])
        tx_co9, _ = prepare_checkout(db, user, co9)
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx_co9.id))
        db.refresh(pkg_572177_01)
        print(f"After checkout: {pkg_572177_01.units_remaining} units")
        
        revert_transaction(tx_co9.id, db)
        db.refresh(pkg_572177_01)
        print(f"After REVERT: {pkg_572177_01.units_remaining} units")
        
        print("\n=== 2026-01-21 11:06: Checkout 1 unit → REVERT ===")
        co10 = CheckoutRequest(note="Attempt 6", lines=[CheckoutLine(product_id=product.id, quantity=1)])
        tx_co10, _ = prepare_checkout(db, user, co10)
        finalize_checkout(db, user, CheckoutConfirmRequest(checkout_id=tx_co10.id))
        db.refresh(pkg_572177_01)
        print(f"After checkout: {pkg_572177_01.units_remaining} units")
        
        revert_transaction(tx_co10.id, db)
        db.refresh(pkg_572177_01)
        print(f"After REVERT: {pkg_572177_01.units_remaining} units")
        
        # FINAL STATE CHECK
        print(f"\n{'='*80}")
        print("FINAL STATE CHECK")
        print(f"{'='*80}\n")
        
        db.expire_all()
        all_packages = db.query(Package).join(Lot).filter(
            Lot.product_id == product.id
        ).order_by(Lot.serial, Package.seq).all()
        
        print("All packages:")
        total_units = 0
        for pkg in all_packages:
            print(f"  {pkg.barcode}: {pkg.units_remaining} units (reserved_by={pkg.reserved_by_id})")
            total_units += pkg.units_remaining
        
        print(f"\nTotal units across all packages: {total_units}")
        
        # CRITICAL ASSERTION
        # Started with: 2 (572177-01) + 2 (572225-01) = 4 units
        # Used from 572225-01: -2 units (now 0)
        # Added 572225 restock: +6 units (3 packages × 2)
        # Used from 572225 (successful): -1 unit
        # All reverts should net to ZERO change
        # Expected: 4 - 2 + 6 - 1 = 7 units
        
        expected_total = 7
        print(f"\nExpected total: {expected_total} units")
        print(f"Actual total: {total_units} units")
        
        if total_units != expected_total:
            print(f"\n🐛 BUG DETECTED! Units don't match!")
            print(f"Difference: {total_units - expected_total} units")
            
            # Check for specific issues
            db.refresh(pkg_572177_01)
            if pkg_572177_01.units_remaining != 2:
                print(f"❌ Lot 572177-01 has {pkg_572177_01.units_remaining} units (should be 2)")
                print("   This package had 6 reverted checkouts - reverting may be buggy!")
        
        assert total_units == expected_total, \
            f"Total units should be {expected_total}, got {total_units}. " \
            f"Multiple reverts may be causing unit accumulation!"
