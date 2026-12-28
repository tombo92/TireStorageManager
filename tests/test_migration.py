"""An installation of an earlier release must keep all its customer data."""
import sqlite3

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import tsm.db as db_mod
from tsm.models import Settings, WheelSet
from tsm.positions import get_effective_positions

# Schema of release 1.15.0 (no user_version, no layout or plate columns).
OLD_SCHEMA = """
CREATE TABLE wheel_sets (
    id INTEGER PRIMARY KEY, customer_name VARCHAR(200) NOT NULL,
    license_plate VARCHAR(50) NOT NULL, car_type VARCHAR(200) NOT NULL,
    note TEXT, storage_position VARCHAR(20) NOT NULL UNIQUE,
    tire_manufacturer VARCHAR(100), tire_size VARCHAR(50), tire_age VARCHAR(20),
    season VARCHAR(20), rim_type VARCHAR(20), exchange_note TEXT,
    tires_need_renewal BOOLEAN NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL);
CREATE TABLE settings (
    id INTEGER PRIMARY KEY, backup_interval_minutes INTEGER NOT NULL,
    backup_copies INTEGER NOT NULL, dark_mode BOOLEAN NOT NULL,
    auto_update BOOLEAN NOT NULL, language VARCHAR(10) NOT NULL,
    custom_positions_json TEXT, enable_tire_details BOOLEAN NOT NULL,
    enable_seasonal_tracking BOOLEAN NOT NULL, visible_fields_json TEXT,
    updated_at DATETIME NOT NULL);
INSERT INTO settings VALUES (1, 30, 7, 1, 0, 'en', NULL, 0, 0, NULL,
    '2026-01-01 00:00:00');
INSERT INTO wheel_sets (customer_name, license_plate, car_type,
    storage_position, created_at, updated_at) VALUES
    ('Erika Muster', 'B-AB 1', 'Golf', 'C1ROLL', '2026-01-01', '2026-01-01'),
    ('Max Muster', 'M-CD 2', 'Polo', 'GR8UR', '2026-01-02', '2026-01-02');
"""


@pytest.fixture
def old_db(tmp_path, monkeypatch):
    path = tmp_path / "wheel_storage.db"
    con = sqlite3.connect(path)
    con.executescript(OLD_SCHEMA)
    con.commit()
    con.close()
    engine = create_engine(f"sqlite:///{path}")
    backups = tmp_path / "backups"
    backups.mkdir()
    monkeypatch.setattr(db_mod, "engine", engine)
    monkeypatch.setattr(db_mod, "BACKUP_DIR", str(backups))
    yield engine, path, backups
    engine.dispose()


def _rows(path):
    con = sqlite3.connect(path)
    try:
        return con.execute(
            "SELECT customer_name, license_plate, storage_position "
            "FROM wheel_sets ORDER BY id").fetchall()
    finally:
        con.close()


def test_upgrade_keeps_every_customer_and_setting(old_db):
    engine, path, _ = old_db
    before = _rows(path)
    db_mod.upgrade_database()
    assert _rows(path) == before
    with Session(engine) as db:
        s = db.query(Settings).one()
        assert (s.backup_copies, s.language, s.auto_update) == (7, "en", False)
        assert s.storage_layout_json is None and s.plate_format is None
        positions = get_effective_positions(db)
        assert {w.storage_position for w in db.query(WheelSet)} <= set(positions)
    assert db_mod.schema_version() == db_mod.SCHEMA_VERSION


def test_upgrade_backs_up_the_untouched_database_first(old_db):
    _, path, backups = old_db
    db_mod.upgrade_database()
    [backup] = backups.glob("pre_migration_v0_*.db")
    assert _rows(backup) == _rows(path)
    con = sqlite3.connect(backup)
    columns = {r[1] for r in con.execute("PRAGMA table_info(settings)")}
    con.close()
    assert "storage_layout_json" not in columns


def test_second_start_changes_nothing(old_db):
    _, _, backups = old_db
    db_mod.upgrade_database()
    db_mod.upgrade_database()
    assert len(list(backups.iterdir())) == 1


def test_no_migration_without_backup(old_db, monkeypatch, tmp_path):
    monkeypatch.setattr(db_mod, "BACKUP_DIR", str(tmp_path / "missing" / "dir"))
    with pytest.raises(sqlite3.Error):
        db_mod.upgrade_database()
    assert db_mod.schema_version() == 0


def test_failed_step_is_rolled_back(old_db, monkeypatch):
    _, path, _ = old_db
    before = _rows(path)
    broken = [*db_mod.MIGRATIONS, [("wheel_sets", "x", "NOT A ( TYPE")]]
    monkeypatch.setattr(db_mod, "MIGRATIONS", broken)
    monkeypatch.setattr(db_mod, "SCHEMA_VERSION", len(broken))
    with pytest.raises(Exception):  # noqa: B017 - any SQLite error
        db_mod.upgrade_database()
    assert db_mod.schema_version() == 0
    assert _rows(path) == before


def test_newer_database_is_left_alone(old_db):
    _, path, backups = old_db
    con = sqlite3.connect(path)
    con.execute("PRAGMA user_version = 99")
    con.close()
    db_mod.upgrade_database()
    assert db_mod.schema_version() == 99
    assert not list(backups.iterdir())
