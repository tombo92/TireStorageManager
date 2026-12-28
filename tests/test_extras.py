"""Restore, second backup target, import, storage slip, contact data."""
import io
import re
import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker

import config
import tsm.backup_manager as bm_mod
import tsm.db as db_mod
import tsm.restore as restore_mod
import tsm.routes_extras as extras
from tsm.models import Settings, WheelSet


@pytest.fixture
def filedb(tmp_path, monkeypatch, app):
    """A real database file: restore and backup work on files."""
    engine = create_engine(f"sqlite:///{tmp_path / 'live.db'}")
    session = scoped_session(sessionmaker(bind=engine, autoflush=False))
    backups = tmp_path / "backups"
    backups.mkdir()
    for module in (db_mod, bm_mod):
        monkeypatch.setattr(module, "SessionLocal", session)
        monkeypatch.setattr(module, "BACKUP_DIR", str(backups))
    import tsm.routes as routes_mod
    monkeypatch.setattr(routes_mod, "SessionLocal", session)
    for module in (routes_mod, extras, restore_mod):
        monkeypatch.setattr(module, "BACKUP_DIR", str(backups))
    monkeypatch.setattr(db_mod, "engine", engine)
    db_mod.upgrade_database()
    yield session, engine, backups
    session.remove()
    engine.dispose()


def _add(session, name="Erika", position="C1ROLL", **extra):
    session.add(WheelSet(customer_name=name, license_plate="B-AB 1", car_type="Golf",
                         storage_position=position, **extra))
    session.commit()


def _names(session):
    session.remove()
    return sorted(w.customer_name for w in session.query(WheelSet))


def _post(client, url, data, **kwargs):
    with client.session_transaction() as sess:
        sess["_csrf_token"] = "t"
    return client.post(url, data={**data, "_csrf_token": "t"}, follow_redirects=True, **kwargs)


def _backup(engine, backups):
    bm_mod.BackupManager(engine, str(backups)).perform_backup()
    return max(backups.glob("wheel_storage_*.db")).name


# ── Restore ──────────────────────────────────────────────────
def test_restore_brings_back_data_and_saves_the_current_state(client, filedb):
    session, engine, backups = filedb
    _add(session)
    name = _backup(engine, backups)
    _add(session, "Spaeter", "C1ROL")
    page = client.get(f"/backups/restore?source=local&name={name}").data.decode()
    assert "1 Radsätze, aktuell sind es 2" in page
    _post(client, "/backups/restore", {"source": "local", "name": name})
    assert _names(session) == ["Erika"]
    [safety] = backups.glob("pre_restore_*.db")
    con = sqlite3.connect(safety)
    assert con.execute("SELECT COUNT(*) FROM wheel_sets").fetchone()[0] == 2
    con.close()


@pytest.mark.parametrize("name", ["../live.db", "other.db", "wheel_storage_20000101-000000.db"])
def test_restore_only_accepts_listed_backups(client, filedb, name):
    session, _, backups = filedb
    (backups / "other.db").write_bytes(b"x")
    _add(session)
    _post(client, "/backups/restore", {"source": "local", "name": name})
    assert _names(session) == ["Erika"]


def test_restore_refuses_a_broken_file(client, filedb):
    session, _, backups = filedb
    _add(session)
    (backups / "wheel_storage_20000101-000000.db").write_bytes(b"not a database" * 100)
    html = _post(client, "/backups/restore",
                 {"source": "local", "name": "wheel_storage_20000101-000000.db"}).data.decode()
    assert "keine gültige Sicherung" in html
    assert _names(session) == ["Erika"]


# ── Second target ────────────────────────────────────────────
def test_backup_is_copied_to_the_second_target(client, filedb, tmp_path):
    session, engine, backups = filedb
    usb = tmp_path / "usb"
    usb.mkdir()
    (usb / "wheel_storage_notes.db").write_text("not ours")
    _post(client, "/settings/extras", {"action": "mirror", "backup_mirror_dir": str(usb)})
    _add(session)
    name = _backup(engine, backups)
    assert (usb / name).is_file() and (usb / "wheel_storage_notes.db").is_file()
    assert name in client.get("/backups").data.decode()


def test_missing_target_is_reported_and_not_created(client, filedb, tmp_path):
    session, engine, backups = filedb
    usb = tmp_path / "usb"
    usb.mkdir()
    _post(client, "/settings/extras", {"action": "mirror", "backup_mirror_dir": str(usb)})
    usb.rmdir()
    _backup(engine, backups)
    session.remove()
    assert not usb.exists()
    assert "Folder not found" in session.query(Settings).first().backup_mirror_error


@pytest.mark.parametrize("folder", ["relative/path", "/does/not/exist"])
def test_unusable_target_is_refused(client, filedb, folder):
    session, _, _ = filedb
    _post(client, "/settings/extras", {"action": "mirror", "backup_mirror_dir": folder})
    session.remove()
    assert session.query(Settings).first().backup_mirror_dir is None


# ── Import ───────────────────────────────────────────────────
CSV = ("Kunde;Kennzeichen;Fahrzeug;Position;Saison;Telefon\n"
       "Neu;M-CD 2;Polo;c1rol;Winter;0170 1\n"
       "Belegt;M-CD 3;Polo;C1ROLL;;\n"
       "Doppelt;M-CD 4;Polo;C1ROL;;\n"
       "Falsch;???;Polo;C1ROMM;;\n")


def _upload(client, text, filename="bestand.csv", encoding="cp1252"):
    return _post(client, "/import", {"file": (io.BytesIO(text.encode(encoding)), filename)},
                 content_type="multipart/form-data")


def test_import_adds_only_valid_rows_after_confirmation(client, filedb):
    session, _, backups = filedb
    _add(session)
    html = _upload(client, CSV).data.decode()
    assert "1 Zeilen können importiert werden, 3 werden übersprungen" in html
    assert _names(session) == ["Erika"]  # the check changes nothing
    token = re.search(r'name="token" value="([0-9a-f]+)"', html).group(1)
    _post(client, "/import/confirm", {"token": token})
    assert _names(session) == ["Erika", "Neu"]
    new = session.query(WheelSet).filter_by(customer_name="Neu").one()
    assert (new.storage_position, new.season, new.customer_phone) == ("C1ROL", "winter", None)
    assert list(backups.glob("pre_import_*.db"))
    _post(client, "/import/confirm", {"token": token})
    assert _names(session) == ["Erika", "Neu"]


def test_own_csv_export_can_be_imported_again(client, filedb):
    session, engine, backups = filedb
    _add(session, note="Notiz; mit Semikolon")
    exported = Path(bm_mod.export_csv_snapshot(str(backups / "x.csv"))).read_text("utf-8-sig")
    session.remove()
    session.query(WheelSet).delete()
    session.commit()
    html = _upload(client, exported, encoding="utf-8").data.decode()
    token = re.search(r'name="token" value="([0-9a-f]+)"', html).group(1)
    _post(client, "/import/confirm", {"token": token})
    session.remove()
    assert session.query(WheelSet).one().note == "Notiz; mit Semikolon"


def test_xlsx_and_bad_files(client, filedb):
    from openpyxl import Workbook
    wb = Workbook()
    wb.active.append(["Bestand"])
    wb.active.append(["Position", "Kunde", "Kennzeichen", "Fahrzeug"])
    wb.active.append(["C1ROLL", "Excel", "B-AB 1", "Golf"])
    buffer = io.BytesIO()
    wb.save(buffer)
    page = _post(client, "/import", {"file": (io.BytesIO(buffer.getvalue()), "a.xlsx")},
                 content_type="multipart/form-data").data.decode()
    assert "1 Zeilen können importiert werden" in page
    assert "Keine Kopfzeile" in _upload(client, "a;b\n1;2\n").data.decode()
    assert "nicht gelesen" in _upload(client, "kaputt", "a.xlsx").data.decode()


# ── Storage slip ─────────────────────────────────────────────
def test_label_has_a_qr_code_that_searches_by_plate(client, filedb, monkeypatch):
    session, _, _ = filedb
    _add(session)
    monkeypatch.setattr(extras, "_lan_address", lambda: "192.168.1.20")
    html = client.get("/wheelsets/1/label").data.decode()
    assert "<svg" in html and "http://192.168.1.20/wheelsets?q=B-AB%201" in html


# ── Optional contact data ────────────────────────────────────
def test_contact_data_is_off_by_default(client, filedb):
    assert 'name="customer_phone"' not in client.get("/wheelsets/new").data.decode()
    assert client.get("/call-list").status_code == 404


def test_contact_data_and_call_list_when_switched_on(client, filedb):
    session, _, _ = filedb
    _post(client, "/settings/extras", {"action": "contact", "enable_contact": "1"})
    _post(client, "/wheelsets/new", {"customer_name": "Ohne", "license_plate": "B-AB 1",
                                     "car_type": "Golf", "storage_position": "C1ROLL"})
    _add(session, "Winterkunde", "C1ROL", season="winter", customer_phone="0170 22")
    assert _names(session) == ["Ohne", "Winterkunde"]
    html = client.get("/call-list?season=sommer").data.decode()
    assert "Ohne" in html and "Winterkunde" not in html
    assert "tel:017022" in client.get("/call-list?season=winter").data.decode()
    _post(client, "/settings/extras", {"action": "contact"})
    session.remove()
    assert session.query(WheelSet).filter_by(customer_name="Winterkunde").one().customer_phone == "0170 22"


def test_season_of_the_call_list():
    assert extras.next_season(3) == "sommer" and extras.next_season(10) == "winter"


# ── Data folder and offline use ──────────────────────────────
def test_packaged_program_never_stores_data_next_to_its_code(monkeypatch, tmp_path):
    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setattr("sys.platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert config.default_data_dir(tmp_path / "_MEI1") == tmp_path / "TireStorageManager"


def test_pages_load_nothing_from_a_cdn(client, filedb):
    html = client.get("/").data.decode()
    assert "jsdelivr" not in html
    for asset in re.findall(r'(?:href|src)="(/static/vendor/[^"]+)"', html):
        assert client.get(asset).status_code == 200
    css = client.get("/static/vendor/bootstrap-icons/bootstrap-icons.min.css").data.decode()
    for font in re.findall(r'url\("?([^")?]+)', css):
        assert client.get("/static/vendor/bootstrap-icons/" + font.lstrip("./")).status_code == 200
