#!/usr/bin/env python
"""
Restore a database backup into the running application.

The backup is copied into the live database with SQLite's backup API, so no
file is swapped and no restart is needed. The current state is saved first.
"""
from __future__ import annotations

import os
import re
import shutil
import sqlite3
import tempfile
from datetime import datetime

from config import BACKUP_DIR
from tsm import db as dbm

# wheel_storage_*: regular backups; pre_*: safety copies made before changes
LOCAL_NAME = re.compile(
    r"^(wheel_storage_\d{8}-\d{6}|pre_(migration_v\d+_to_v\d+|restore|upgrade|import)_\d{8}-\d{6})\.db$")
KEEP_SAFETY_COPIES = 10
MIRROR_NAME = re.compile(r"^wheel_storage_\d{8}-\d{6}\.db$")
_REQUIRED = {
    "wheel_sets": {"id", "customer_name", "license_plate", "car_type", "storage_position"},
    "settings": {"id", "backup_interval_minutes", "backup_copies"},
}


class RestoreError(ValueError):
    """``key`` is a translation key."""

    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


def mirror_dir() -> str | None:
    db = dbm.SessionLocal()
    try:
        s = dbm.get_or_create_settings(db)
        return s.backup_mirror_dir
    finally:
        dbm.SessionLocal.remove()


def resolve(source: str, name: str) -> str:
    """Path of a backup file; only names this program creates are accepted."""
    folder, pattern = ((mirror_dir(), MIRROR_NAME) if source == "mirror"
                       else (BACKUP_DIR, LOCAL_NAME))
    if folder and pattern.match(name):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            return path
    raise RestoreError("restore_not_found")


def _check(con: sqlite3.Connection) -> int:
    """Validate a backup and return its number of wheel sets."""
    try:
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RestoreError("restore_damaged")
        # The program never creates triggers or views.
        if con.execute("SELECT 1 FROM sqlite_master WHERE type IN ('trigger', 'view')").fetchone():
            raise RestoreError("restore_damaged")
        for table, needed in _REQUIRED.items():
            if not needed <= {r[1] for r in con.execute(f"PRAGMA table_info({table})")}:
                raise RestoreError("restore_damaged")
        if con.execute("PRAGMA user_version").fetchone()[0] > dbm.SCHEMA_VERSION:
            raise RestoreError("restore_too_new")
        return con.execute("SELECT COUNT(*) FROM wheel_sets").fetchone()[0]
    except sqlite3.Error as e:
        raise RestoreError("restore_damaged") from e


class _WorkingCopy:
    """Open a private copy of a backup, so the original is never touched."""

    def __init__(self, path: str):
        self.path = path

    def __enter__(self) -> sqlite3.Connection:
        self.tmp = tempfile.mkdtemp(prefix="tsm_restore_")
        try:
            copy = os.path.join(self.tmp, "backup.db")
            shutil.copyfile(self.path, copy)
            self.con = sqlite3.connect(copy)
        except (OSError, sqlite3.Error) as e:
            shutil.rmtree(self.tmp, ignore_errors=True)
            raise RestoreError("restore_not_found") from e
        return self.con

    def __exit__(self, *exc):
        self.con.close()
        shutil.rmtree(self.tmp, ignore_errors=True)


def count_wheelsets(path: str) -> int:
    with _WorkingCopy(path) as con:
        return _check(con)


def safety_copy(label: str) -> str:
    """Save the live database as ``pre_<label>_<time>.db``."""
    target = os.path.join(BACKUP_DIR, f"pre_{label}_{datetime.now():%Y%m%d-%H%M%S}.db")
    raw = dbm.engine.raw_connection()
    try:
        dest = sqlite3.connect(target)
        try:
            with dest:
                raw.driver_connection.backup(dest)
        finally:
            dest.close()
    finally:
        raw.close()
    # These hold customer data: keep only the newest few of each kind.
    pattern = re.compile(rf"^pre_{label}_\d{{8}}-\d{{6}}\.db$")
    for old in sorted(f for f in os.listdir(BACKUP_DIR) if pattern.match(f))[:-KEEP_SAFETY_COPIES]:
        os.remove(os.path.join(BACKUP_DIR, old))
    return target


def restore(path: str) -> int:
    """Replace the live data with the backup. Returns the number of wheel sets."""
    with _WorkingCopy(path) as src:
        count = _check(src)
        dbm.SessionLocal.remove()
        safety_copy("restore")
        raw = dbm.engine.raw_connection()
        try:
            src.backup(raw.driver_connection)
        finally:
            raw.close()
    dbm.upgrade_database()  # the backup may come from an older release
    return count
