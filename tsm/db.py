#!/usr/bin/env python
# @Date    : 2026-02-03 06:54:54
# @Author  : Tom Brandherm (https://github.com/tombo92)
# @Link    : https://github.com/tombo92/TireStorageManager
"""
DB
"""
# ========================================================
# IMPORTS
# ========================================================
import logging
import os
import sqlite3
from datetime import datetime

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import scoped_session, sessionmaker

# --------------------------------------------------------
# Local Imports
# --------------------------------------------------------
from config import BACKUP_DIR, DB_PATH
from tsm.models import AuditLog, Base, Settings  # ensure models import happens before create_all

# ========================================================
# GLOBALS
# ========================================================
DATABASE_URL = f"sqlite:///{DB_PATH}"
engine = create_engine(
    DATABASE_URL,
    echo=False,
    future=True,
    connect_args={"check_same_thread": False},
)

SessionLocal = scoped_session(sessionmaker(bind=engine, autoflush=False,
                                           autocommit=False))


# ========================================================
# EVENT LISTENER
# ========================================================
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    # Override SQLite's ASCII-only lower() with Python's Unicode-aware version
    # so that ilike/LIKE queries work correctly with German umlauts etc.
    dbapi_connection.create_function(
        "lower", 1,
        lambda s: s.lower() if isinstance(s, str) else s
    )
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.execute("PRAGMA secure_delete=ON;")
    finally:
        cursor.close()


# ========================================================
# Schema migrations
#
# The schema version is stored in SQLite's PRAGMA user_version. Databases of
# releases without it report 0.
#
# Rules, so that no update and no rollback loses customer data:
#   * Only add (tables, columns). Never drop, rename or rewrite; an older
#     EXE must keep working on a newer database.
#   * New step = new entry at the end of MIGRATIONS. Never edit old ones.
#   * A database with content is backed up before the first step.
# ========================================================
_log = logging.getLogger("TSM.db")

MIGRATIONS: list[list[tuple[str, str, str]]] = [
    # 1: everything added before the schema had a version
    [
        ("settings", "dark_mode", "BOOLEAN NOT NULL DEFAULT 0"),
        ("settings", "custom_positions_json", "TEXT"),
        ("settings", "auto_update", "BOOLEAN NOT NULL DEFAULT 1"),
        ("settings", "language", "VARCHAR(10) NOT NULL DEFAULT 'de'"),
        ("settings", "enable_tire_details", "BOOLEAN NOT NULL DEFAULT 0"),
        ("settings", "enable_seasonal_tracking", "BOOLEAN NOT NULL DEFAULT 0"),
        ("settings", "visible_fields_json", "TEXT"),
        ("wheel_sets", "tire_manufacturer", "VARCHAR(100)"),
        ("wheel_sets", "tire_size", "VARCHAR(50)"),
        ("wheel_sets", "tire_age", "VARCHAR(20)"),
        ("wheel_sets", "season", "VARCHAR(20)"),
        ("wheel_sets", "rim_type", "VARCHAR(20)"),
        ("wheel_sets", "exchange_note", "TEXT"),
        ("wheel_sets", "tires_need_renewal", "BOOLEAN NOT NULL DEFAULT 0"),
    ],
    # 2: configurable warehouse layout and licence plate format
    [
        ("settings", "storage_layout_json", "TEXT"),
        ("settings", "plate_format", "VARCHAR(10)"),
    ],
    # 3: second backup target, optional customer contact data
    [
        ("settings", "backup_mirror_dir", "TEXT"),
        ("settings", "backup_mirror_error", "TEXT"),
        ("settings", "enable_contact", "BOOLEAN NOT NULL DEFAULT 0"),
        ("wheel_sets", "customer_phone", "VARCHAR(40)"),
        ("wheel_sets", "customer_email", "VARCHAR(200)"),
    ],
]
SCHEMA_VERSION = len(MIGRATIONS)


def schema_version() -> int:
    with engine.connect() as conn:
        return conn.execute(text("PRAGMA user_version")).scalar() or 0


def _backup_before_migration(old_version: int) -> str | None:
    """Copy a database that has tables before changing it. Raises on failure."""
    if not inspect(engine).get_table_names():
        return None  # fresh installation
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = os.path.join(
        BACKUP_DIR,
        f"pre_migration_v{old_version}_to_v{SCHEMA_VERSION}_{stamp}.db")
    raw = engine.raw_connection()
    try:
        dest = sqlite3.connect(target)
        try:
            with dest:
                raw.driver_connection.backup(dest)
        finally:
            dest.close()
    finally:
        raw.close()
    _log.info("Database backed up before migration: %s", target)
    return target


def _migrate():
    """Apply all missing migration steps in one transaction."""
    current = schema_version()
    if current >= SCHEMA_VERSION:
        return
    raw = engine.raw_connection()
    try:
        conn = raw.driver_connection
        previous_isolation = conn.isolation_level
        conn.isolation_level = None  # explicit BEGIN, so DDL is transactional
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                for step in MIGRATIONS[current:]:
                    for table, column, ddl in step:
                        existing = {r[1] for r in conn.execute(
                            f"PRAGMA table_info({table})")}
                        if existing and column not in existing:
                            conn.execute(
                                f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        finally:
            conn.isolation_level = previous_isolation
    finally:
        raw.close()


def upgrade_database():
    """Bring the database to the current schema without touching its data."""
    current = schema_version()
    if current > SCHEMA_VERSION:
        # Written by a newer release (e.g. after a rollback). Newer columns
        # are only additions, so leave the schema exactly as it is.
        _log.warning("Database schema %s is newer than this program (%s); "
                     "not changing it.", current, SCHEMA_VERSION)
        return
    if current < SCHEMA_VERSION:
        _backup_before_migration(current)
    Base.metadata.create_all(bind=engine)
    _migrate()


upgrade_database()


# ========================================================
# DB-level helpers shared across the application
# ========================================================

def get_or_create_settings(db) -> Settings:
    """Return the single Settings row, creating it with defaults if absent."""
    s = db.query(Settings).first()
    if s is None:
        s = Settings(backup_interval_minutes=60, backup_copies=10)
        db.add(s)
        db.commit()
    return s


def log_action(db, action: str, wheelset_id=None, details=None) -> None:
    """Append an entry to the AuditLog table and commit."""
    db.add(AuditLog(action=action, wheelset_id=wheelset_id, details=details))
    db.commit()
