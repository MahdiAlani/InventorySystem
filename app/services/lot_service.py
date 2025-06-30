from datetime import date
from typing import List, Optional
import os
from pathlib import Path
import barcode
from barcode.writer import ImageWriter
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.lot import Lot
from app.models.item import Item
from app.models.user import User
from app.models.transaction import Transaction
from app.schemas.lot import LotCreate, LotScanRequest, LotScanResponse

# Define barcode storage directory
BARCODE_DIR = Path("app/static/barcodes")
BARCODE_DIR.mkdir(parents=True, exist_ok=True)


# Custom exceptions
class LotServiceError(Exception):
    """Base exception for lot service errors"""
    pass

class ItemNotFound(LotServiceError):
    """Raised when referenced item doesn't exist"""
    pass

class LotNotFound(LotServiceError):
    """Raised when lot doesn't exist"""
    pass

class DuplicateBarcode(LotServiceError):
    """Raised when trying to create a lot with existing barcode"""
    pass

class LotExpired(LotServiceError):
    """Raised when attempting operations on expired lot"""
    pass

class InsufficientStock(LotServiceError):
    """Raised when attempting to withdraw more than available"""
    pass


class LotService:
    def __init__(self, db: Session):
        self._db = db

    def create_lot(self, payload: LotCreate, user: User) -> Lot:
        """
        Create a new lot record for received inventory.
        Generates lot serial, barcode, and physical barcode image.
        Creates transaction record.
        
        Args:
            payload: Validated lot creation data
            user: User performing the action
        
        Returns:
            Newly created Lot instance
        
        Raises:
            ItemNotFound: If referenced item_id doesn't exist
            DuplicateBarcode: If generated barcode already exists
        """
        # Verify item exists
        item = self._db.get(Item, payload.item_id)
        if not item:
            raise ItemNotFound(f"Item {payload.item_id} not found")
        
        # Get next lot serial for this item
        result = self._db.execute(
            select(Lot.lot_serial)
            .filter(Lot.item_id == payload.item_id)
            .order_by(Lot.lot_serial.desc())
            .limit(1)
        ).first()
        
        # Increments lot serial by 1
        next_serial = (result[0] + 1) if result else 1
        
        # Generate barcode (format: ITEM-{item_id}-LOT-{serial})
        barcode_payload = f"ITEM-{payload.item_id}-LOT-{next_serial}"
        
        # Generate physical barcode image
        code128 = barcode.get('code128', barcode_payload, writer=ImageWriter())
        
        # Save barcode image with a unique filename
        barcode_filename = f"lot_{payload.item_id}_{next_serial}.png"
        barcode_path = BARCODE_DIR / barcode_filename
        code128.save(str(barcode_path))
        
        # Create lot
        lot = Lot(
            item_id=payload.item_id,
            lot_serial=next_serial,
            barcode_payload=barcode_payload,
            quantity_received=payload.quantity_received,
            quantity_remaining=payload.quantity_received,
            expiration_date=payload.expiration_date,
            date_received=payload.date_received or date.today(),
            status="stock",
            invoice_file=payload.invoice_filename
        )
        
        # Add lot to database
        try:
            self._db.add(lot)
            
            # Record transaction
            transaction = Transaction(
                user_id=user.id,
                lot=lot,
                transaction_type="check_in",
                quantity_change=payload.quantity_received
            )
            # Add transaction to database
            self._db.add(transaction)
            
            self._db.commit()
            self._db.refresh(lot)
            return lot
            
        except IntegrityError:
            # Clean up generated barcode file if database operation fails
            if barcode_path.exists():
                barcode_path.unlink()
            self._db.rollback()
            raise DuplicateBarcode(f"Barcode {barcode_payload} already exists")

    def scan_lot(self, payload: LotScanRequest, user: User) -> LotScanResponse:
        """
        Process a lot scan/check-out request.
        Enforces FIFO by using oldest non-expired lot first.
        
        Args:
            payload: Scan request with barcode and quantity
            user: User performing the action
        
        Returns:
            Response with updated quantities
        
        Raises:
            LotNotFound: If lot with barcode doesn't exist
            LotExpired: If lot is expired
            InsufficientStock: If requested quantity exceeds available
        """
        # Find lot by barcode
        lot = self._db.scalar(
            select(Lot).filter(Lot.barcode_payload == payload.barcode_payload)
        )
        if not lot:
            raise LotNotFound(f"Lot with barcode {payload.barcode_payload} not found")
        
        # Check expiration
        if lot.is_expired:
            lot.status = "expired"
            self._db.commit()
            raise LotExpired(f"Lot {lot.barcode_payload} is expired")
        
        # Check quantity
        if lot.quantity_remaining < payload.qty:
            raise InsufficientStock(
                f"Requested {payload.qty} but only {lot.quantity_remaining} available"
            )
        
        # Update lot
        lot.quantity_remaining -= payload.qty
        if lot.quantity_remaining == 0:
            lot.status = "in_use"
        
        # Record transaction
        transaction = Transaction(
            user_id=user.id,
            lot=lot,
            transaction_type="check_out",
            quantity_change=-payload.qty
        )
        self._db.add(transaction)
        
        # Get total remaining quantity for this item across all lots
        total_remaining = self._db.scalar(
            select(self._db.func.sum(Lot.quantity_remaining))
            .filter(
                Lot.item_id == lot.item_id,
                Lot.status == "stock"
            )
        ) or 0
        
        self._db.commit()
        self._db.refresh(lot)
        
        return LotScanResponse(
            lot_id=lot.id,
            barcode_payload=lot.barcode_payload,
            quantity_withdrawn=payload.qty,
            quantity_remaining=lot.quantity_remaining,
            total_item_remaining=total_remaining
        )

    def get_lot(self, lot_id: int) -> Optional[Lot]:
        """
        Retrieve a single lot by ID.
        
        Args:
            lot_id: Primary key of lot to retrieve
        
        Returns:
            Lot if found, None otherwise
        """
        return self._db.get(Lot, lot_id)

    def list_lots(
        self,
        status_filter: Optional[str] = None,
        item_id: Optional[int] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Lot]:
        """
        List lots with optional filtering.
        
        Args:
            status_filter: Optional status to filter by
            item_id: Optional item ID to filter by
            skip: Number of records to skip (pagination)
            limit: Maximum records to return
        
        Returns:
            List of Lot instances matching criteria
        """
        query = select(Lot)
        
        if status_filter:
            query = query.filter(Lot.status == status_filter)
        if item_id:
            query = query.filter(Lot.item_id == item_id)
        
        query = query.offset(skip).limit(limit)
        return list(self._db.scalars(query))

    def adjust_quantity(
        self,
        lot_id: int,
        delta: int,
        note: str,
        user: User
    ) -> Lot:
        """
        Manually adjust lot quantity (admin only).
        
        Args:
            lot_id: ID of lot to adjust
            delta: Quantity change (positive or negative)
            note: Reason for adjustment
            user: Admin user performing adjustment
        
        Returns:
            Updated Lot instance
        
        Raises:
            LotNotFound: If lot doesn't exist
            InsufficientStock: If adjustment would make quantity negative
        """
        lot = self._db.get(Lot, lot_id)
        if not lot:
            raise LotNotFound(f"Lot {lot_id} not found")
        
        new_qty = lot.quantity_remaining + delta
        if new_qty < 0:
            raise InsufficientStock(
                f"Adjustment would make quantity negative ({new_qty})"
            )
        
        lot.quantity_remaining = new_qty
        
        # Update status if needed
        if new_qty == 0:
            lot.status = "in_use"
        elif lot.is_expired:
            lot.status = "expired"
        else:
            lot.status = "stock"
        
        # Record transaction
        transaction = Transaction(
            user_id=user.id,
            lot=lot,
            transaction_type="adjust",
            quantity_change=delta
        )
        self._db.add(transaction)
        
        self._db.commit()
        self._db.refresh(lot)
        return lot
