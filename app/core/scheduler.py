"""Application-level scheduler for periodic background jobs."""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.db.sqlite import SessionLocal
from app.services.notifications import notify_expired_lots, notify_low_stock
from app.models.product import Product


_scheduler: BackgroundScheduler | None = None

def _check_expired_lots() -> None:
    """Daily job: mark expired lots & send notifications."""
    db = SessionLocal()
    try:
        notify_expired_lots(db)
    finally:
        db.close()

def _check_low_stock_all() -> None:
    """Daily job: scan all products for low-stock and send alerts once a day."""
    db = SessionLocal()
    try:
        products = db.query(Product).all()
        for product in products:
            notify_low_stock(db, product)
    finally:
        db.close()

def start_scheduler() -> None:
    """Initialise and start the background scheduler (idempotent)."""
    global _scheduler
    if _scheduler and _scheduler.running:
        return  # already started

    _scheduler = BackgroundScheduler()

    # Schedule jobs once a day at 08:00
    assert _scheduler is not None
    _scheduler.add_job(
        _check_expired_lots,
        CronTrigger(hour=8, minute=0),
        id="check_expired_lots",
        name="Check expired lots daily at 08:00",
    )

    _scheduler.add_job(
        _check_low_stock_all,
        CronTrigger(hour=8, minute=5),
        id="check_low_stock",
        name="Check low stock daily at 08:05",
    )

    _scheduler.start()


def shutdown_scheduler() -> None:
    """Shutdown the scheduler gracefully if it is running."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown()


def run_initial_checks() -> None:
    """Run both checks immediately (on application startup)."""
    _check_expired_lots()
    _check_low_stock_all() 