from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.engine import Engine
from sqlite3 import Connection as SQLite3Connection
from typing import Any, Generator
from app.core.config import settings
from app.models.base import Base
from sqlalchemy import text


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    if isinstance(dbapi_connection, SQLite3Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def _ensure_column(conn, table: str, column: str, ddl: str) -> None:
    """Add *column* to *table* if it doesn't already exist (SQLite only).

    Parameters
    ----------
    conn : sqlalchemy.engine.Connection
        Active DB connection.
    table : str
        Table name.
    column : str
        Column to verify.
    ddl : str
        SQL fragment for column definition used in ALTER TABLE command,
        e.g. "BOOLEAN NOT NULL DEFAULT 0".
    """

    cur = conn.execute(text(f"PRAGMA table_info({table})"))
    cols = {row[1] for row in cur.fetchall()}
    if column not in cols:
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))


engine = create_engine(
    settings.sqlite_path,
    echo=False,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)

    # ------------------------------------------------------------------
    # Lightweight migrations – add new columns if missing (SQLite only)
    # ------------------------------------------------------------------
    with engine.begin() as conn:
        # lots.notified BOOLEAN NOT NULL DEFAULT 0
        _ensure_column(conn, "lots", "notified", "BOOLEAN NOT NULL DEFAULT 0")
        # products.email_list TEXT NULL
        _ensure_column(conn, "products", "email_list", "TEXT")
        # products.packages_only BOOLEAN NOT NULL DEFAULT 0
        _ensure_column(conn, "products", "packages_only", "BOOLEAN NOT NULL DEFAULT 0")
        # products.department_id INTEGER NULL REFERENCES departments(id) ON DELETE SET NULL
        _ensure_column(conn, "products", "department_id", "INTEGER REFERENCES departments(id) ON DELETE SET NULL")
        # categories timestamps
        _ensure_column(conn, "categories", "created_at", "DATETIME NOT NULL DEFAULT (CURRENT_TIMESTAMP)")
        _ensure_column(conn, "categories", "updated_at", "DATETIME NOT NULL DEFAULT (CURRENT_TIMESTAMP)")
        # departments timestamps
        _ensure_column(conn, "departments", "created_at", "DATETIME NOT NULL DEFAULT (CURRENT_TIMESTAMP)")
        _ensure_column(conn, "departments", "updated_at", "DATETIME NOT NULL DEFAULT (CURRENT_TIMESTAMP)")
        # storage_locations timestamps
        _ensure_column(conn, "storage_locations", "created_at", "DATETIME NOT NULL DEFAULT (CURRENT_TIMESTAMP)")
        _ensure_column(conn, "storage_locations", "updated_at", "DATETIME NOT NULL DEFAULT (CURRENT_TIMESTAMP)")
        # unit_of_measures timestamps
        _ensure_column(conn, "unit_of_measures", "created_at", "DATETIME NOT NULL DEFAULT (CURRENT_TIMESTAMP)")
        _ensure_column(conn, "unit_of_measures", "updated_at", "DATETIME NOT NULL DEFAULT (CURRENT_TIMESTAMP)")


def get_db() -> Generator[Session, Any, Any]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
