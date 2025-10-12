import pytest
from datetime import date, timedelta

from app.core.scheduler import start_scheduler, _send_daily_notifications
from app.services.notifications import notify_daily_expiry_digest, notify_daily_low_stock
from app.models import Product, Lot, Package, Department
from app.models.enums import PackageStatus


def test_notify_daily_expiry_digest_marks_expired_and_uses_departments(db, monkeypatch, seed_test_data):
    """
    How it should work:
    - Gathers expired (<= today) and expiring soon (0<days<=30) in-stock packages.
    - Groups by department and sends one email per department.
    - Marks expired packages as PackageStatus.expired after a successful send.
    """
    sent_emails = []

    def fake_send_email(to, subject, body):
        sent_emails.append((tuple(to), subject, body))

    monkeypatch.setattr("app.services.notifications.send_email", fake_send_email)

    # Create two departments
    d1 = Department(name="Chem", email_list=["chem@example.com"])  # recipients present
    d2 = Department(name="Bio", email_list=["bio@example.com"])    # recipients present
    db.add_all([d1, d2]); db.commit()

    # Create products in departments
    p1 = Product(name="P1", ref="P1", category_id=seed_test_data["category_id"], supplier="S", reorder_threshold=0, units_per_package=10, uom_id=seed_test_data["uom_id"], storage_temp="RT", description="", department_id=d1.id, allow_expiration=True)
    p2 = Product(name="P2", ref="P2", category_id=seed_test_data["category_id"], supplier="S", reorder_threshold=0, units_per_package=10, uom_id=seed_test_data["uom_id"], storage_temp="RT", description="", department_id=d2.id, allow_expiration=True)
    db.add_all([p1, p2]); db.flush()

    # Make expired in d1, expiring soon in d2
    l1 = Lot(serial="L1", product_id=p1.id, storage_location_id=seed_test_data["location_id"])
    l2 = Lot(serial="L2", product_id=p2.id, storage_location_id=seed_test_data["location_id"])
    db.add_all([l1, l2]); db.flush()
    pkg_expired = Package(lot_id=l1.id, seq=1, barcode=f"{p1.id}-L1-01", units_remaining=5, storage_location_id=seed_test_data["location_id"], status=PackageStatus.stock, expiration_date=date.today())
    pkg_soon = Package(lot_id=l2.id, seq=1, barcode=f"{p2.id}-L2-01", units_remaining=5, storage_location_id=seed_test_data["location_id"], status=PackageStatus.stock, expiration_date=date.today()+timedelta(days=7))
    db.add_all([pkg_expired, pkg_soon]); db.commit()

    notify_daily_expiry_digest(db)

    # Two emails, one per department
    assert len(sent_emails) == 2
    # Expired package must be marked expired
    db.refresh(pkg_expired)
    assert pkg_expired.status == PackageStatus.expired


def test_notify_daily_low_stock_sends_when_below_threshold(db, monkeypatch, seed_test_data):
    """
    How it should work:
    - Counts unopened, unreserved packages per product.
    - Sends a digest per department for products at/below threshold.
    """
    sent_emails = []
    monkeypatch.setattr("app.services.notifications.send_email", lambda to, subject, body: sent_emails.append((tuple(to), subject)))

    # Dept and product
    d = Department(name="Chem", email_list=["chem@example.com"]) 
    db.add(d); db.flush()
    p = Product(name="LP", ref="LP", category_id=seed_test_data["category_id"], supplier="S", reorder_threshold=2, units_per_package=10, uom_id=seed_test_data["uom_id"], storage_temp="RT", description="", department_id=d.id, allow_expiration=True)
    db.add(p); db.flush()
    l = Lot(serial="LS", product_id=p.id, storage_location_id=seed_test_data["location_id"])
    db.add(l); db.flush()
    # 2 unopened packages => at threshold
    for i in range(1, 3):
        db.add(Package(lot_id=l.id, seq=i, barcode=f"{p.id}-LS-{i:02}", units_remaining=10, storage_location_id=seed_test_data["location_id"], status=PackageStatus.stock))
    db.commit()

    notify_daily_low_stock(db)
    assert len(sent_emails) == 1


def test_scheduler_sets_daily_job(monkeypatch):
    """
    How it should work:
    - start_scheduler is idempotent and registers a daily 09:00 job named 'daily_notifications'.
    """
    created = {}
    class FakeScheduler:
        running = False
        def add_job(self, func, trigger, id, name):
            created["id"] = id
            created["name"] = name
            created["trigger"] = trigger
        def start(self):
            self.running = True
        def shutdown(self):
            self.running = False

    monkeypatch.setattr("app.core.scheduler.BackgroundScheduler", lambda: FakeScheduler())

    # Call start twice; second should be a no-op
    from app.core.scheduler import _scheduler
    # Reset singleton for test isolation
    import app.core.scheduler as sch
    sch._scheduler = None
    start_scheduler()
    start_scheduler()

    assert created.get("id") == "daily_notifications"
    assert "09:00" in created.get("name")
