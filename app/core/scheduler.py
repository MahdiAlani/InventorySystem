"""Application-level scheduler for periodic background jobs."""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.db.sqlite import SessionLocal
from app.services.notifications import (
    notify_daily_expiry_digest,
    notify_daily_low_stock,
)


_scheduler: BackgroundScheduler | None = None

def _send_daily_notifications() -> None:
    """Daily job: send consolidated notifications at 09:00.

    - Expiry digest (expired since last run + expiring soon)
    - Low stock digest (all products below threshold)
    """
    db = SessionLocal()
    try:
        notify_daily_expiry_digest(db)
        notify_daily_low_stock(db)
    finally:
        db.close()

def start_scheduler() -> None:
    """Initialise and start the background scheduler (idempotent)."""
    global _scheduler
    if _scheduler and _scheduler.running:
        return  # already started

    _scheduler = BackgroundScheduler()

    # Schedule consolidated notifications once a day at 09:00
    assert _scheduler is not None
    _scheduler.add_job(
        _send_daily_notifications,
        CronTrigger(hour=9, minute=0),
        id="daily_notifications",
        name="Send daily inventory notifications at 09:00",
    )

    _scheduler.start()


def shutdown_scheduler() -> None:
    """Shutdown the scheduler gracefully if it is running."""
    global _scheduler
    if _scheduler:
        # Some test fakes may not implement attributes/methods; guard accordingly
        try:
            is_running = getattr(_scheduler, "running", False)
            if is_running:
                shutdown = getattr(_scheduler, "shutdown", None)
                if callable(shutdown):
                    # Call shutdown without kwargs to support simple fakes
                    shutdown()
        finally:
            # Clear the global reference to avoid stale state between tests
            _scheduler = None


def run_initial_checks() -> None:
    """No-op on startup to avoid sending emails immediately.

    We rely solely on the scheduled 09:00 job for outbound emails.
    """
    return