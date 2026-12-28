#!/usr/bin/env python
"""
Routes for restore, import, storage slips, the call list and their settings.
"""
from __future__ import annotations

import io
import json
import logging
import os
import re
import secrets
import socket
import tempfile
from datetime import datetime
from urllib.parse import quote, urlsplit

import segno
from flask import abort, flash, g, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from config import BACKUP_DIR, DATA_DIR
from tsm import db as dbm
from tsm import importer, restore
from tsm.i18n import gettext as _
from tsm.models import Settings, WheelSet
from tsm.positions import get_layout
from tsm.utils import validate_csrf

_log = logging.getLogger("TSM.extras")

_TOKEN = re.compile(r"^[0-9a-f]{32}$")


# ── Restore ──────────────────────────────────────────────────────────────────
def _listed(folder: str | None, pattern: re.Pattern, prefix: str = "") -> list[dict]:
    try:
        names = [f for f in os.listdir(folder) if f.startswith(prefix) and pattern.match(f)]
    except (OSError, TypeError):
        return []
    result = []
    for name in names:
        try:
            stamp = os.path.getmtime(os.path.join(folder, name))
        except OSError:
            continue
        result.append({"name": name, "mtime": datetime.fromtimestamp(stamp).strftime("%Y-%m-%d %H:%M")})
    return sorted(result, key=lambda f: f["mtime"], reverse=True)


def backup_extras() -> dict:
    """Additional values for the backups page."""
    db = dbm.SessionLocal()
    try:
        s = dbm.get_or_create_settings(db)
        mirror, error = s.backup_mirror_dir, s.backup_mirror_error
    finally:
        dbm.SessionLocal.remove()
    return {
        "safety_copies": _listed(BACKUP_DIR, restore.LOCAL_NAME, "pre_")[:20],
        "mirror_dir": mirror,
        "mirror_error": error,
        "mirror_files": _listed(mirror, restore.MIRROR_NAME)[:20] if mirror else [],
    }


def restore_backup():
    values = request.form if request.method == "POST" else request.args
    source, name = values.get("source", "local"), values.get("name", "")
    try:
        path = restore.resolve(source, name)
        if request.method == "POST":
            validate_csrf()
            count = restore.restore(path)
            flash(_("restore_done", n=count), "success")
            return redirect(url_for("list_wheelsets"))
        count = restore.count_wheelsets(path)
    except restore.RestoreError as e:
        flash(_(e.key), "error")
        return redirect(url_for("backups"))
    except Exception:
        _log.exception("Restore failed")
        flash(_("restore_failed"), "error")
        return redirect(url_for("backups"))
    db = dbm.SessionLocal()
    try:
        current = db.query(WheelSet).count()
    finally:
        dbm.SessionLocal.remove()
    return render_template("restore_confirm.html", source=source, name=name,
                           count=count, current=current, active="backups")


# ── Second backup target ─────────────────────────────────────────────────────
def _mirror_problem(folder: str) -> str | None:
    """Translation key if *folder* cannot be used as second backup target."""
    if not os.path.isabs(folder):
        return "mirror_not_absolute"
    if not os.path.isdir(folder):
        return "mirror_missing"
    real = os.path.realpath(folder)
    for own in (BACKUP_DIR, os.path.join(str(DATA_DIR), "db")):
        if real == os.path.realpath(own):
            return "mirror_same"
    try:
        with tempfile.NamedTemporaryFile(dir=folder):
            pass
    except OSError:
        return "mirror_read_only"
    return None


def save_extras():
    validate_csrf()
    db = dbm.SessionLocal()
    try:
        s = dbm.get_or_create_settings(db)
        action = request.form.get("action")
        if action == "mirror":
            folder = request.form.get("backup_mirror_dir", "").strip()
            problem = _mirror_problem(folder) if folder else None
            if problem:
                flash(_(problem), "error")
                return redirect(url_for("settings"))
            s.backup_mirror_dir = folder or None
            s.backup_mirror_error = None
        elif action == "contact":
            s.enable_contact = request.form.get("enable_contact") == "1"
        else:
            abort(400)
        db.commit()
        flash(_("settings_saved"), "success")
    finally:
        dbm.SessionLocal.remove()
    return redirect(url_for("settings"))


# ── Import ───────────────────────────────────────────────────────────────────
def _pending_path(token: str) -> str:
    return os.path.join(str(DATA_DIR), "import", f"{token}.json")


def _clear_pending():
    folder = os.path.join(str(DATA_DIR), "import")
    os.makedirs(folder, exist_ok=True)
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        # Old uploads contain customer data: do not keep them.
        if datetime.now().timestamp() - os.path.getmtime(path) > 3600:
            os.remove(path)


def import_wheelsets():
    if request.method == "GET":
        return render_template("import.html", preview=None, active="backups")
    validate_csrf()
    upload = request.files.get("file")
    if not upload or not upload.filename:
        flash(_("import_no_file"), "error")
        return redirect(url_for("import_wheelsets"))
    db = dbm.SessionLocal()
    try:
        rows = importer.read_rows(upload.filename, upload.read(importer.MAX_BYTES + 1))
        ready, rejected = importer.plan(db, rows)
    except importer.ImportFileError as e:
        flash(_(e.key, **e.params), "error")
        return redirect(url_for("import_wheelsets"))
    finally:
        dbm.SessionLocal.remove()
    _clear_pending()
    token = secrets.token_hex(16)
    with open(_pending_path(token), "w", encoding="utf-8") as fh:
        json.dump(rows, fh)
    return render_template("import.html", preview={"ready": ready, "rejected": rejected, "token": token},
                           active="backups")


def import_confirm():
    validate_csrf()
    token = request.form.get("token", "")
    if not _TOKEN.match(token):
        abort(400)
    try:
        with open(_pending_path(token), encoding="utf-8") as fh:
            rows = json.load(fh)
        os.remove(_pending_path(token))  # a second click must not import twice
    except (OSError, ValueError):
        flash(_("import_expired"), "error")
        return redirect(url_for("import_wheelsets"))
    db = dbm.SessionLocal()
    try:
        ready, rejected = importer.plan(db, rows)  # positions may be taken by now
        if ready:
            restore.safety_copy("import")
            importer.apply(db, ready)
        flash(_("import_done", n=len(ready), skipped=len(rejected)), "success")
    except IntegrityError:
        db.rollback()
        flash(_("data_conflict"), "error")
    finally:
        dbm.SessionLocal.remove()
    return redirect(url_for("list_wheelsets"))


# ── Storage slip with QR code ────────────────────────────────────────────────
def _lan_address() -> str | None:
    """Own address in the local network (no packet is sent)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return None


def base_url() -> str:
    """Address other devices can use: "localhost" would not work on a phone."""
    parts = urlsplit(request.host_url)
    if parts.hostname in ("localhost", "127.0.0.1", "::1"):
        address = _lan_address()
        if address:
            port = f":{parts.port}" if parts.port else ""
            return f"{parts.scheme}://{address}{port}/"
    return request.host_url


def wheelset_label(wid):
    db = dbm.SessionLocal()
    try:
        w = db.get(WheelSet, wid)
        if not w:
            abort(404)
        # Search by plate, not by id: SQLite may reuse the id after a deletion,
        # and an old slip must never open another customer's entry.
        url = f"{base_url()}wheelsets?q={quote(w.license_plate)}"
        buffer = io.BytesIO()
        segno.make(url, error="m").save(buffer, kind="svg", scale=4, border=2, xmldecl=False)
        area = get_layout(db).group_label(w.storage_position)
        return render_template("label.html", w=w, area=area, url=url,
                               qr_svg=buffer.getvalue().decode("utf-8"),
                               printed=datetime.now().strftime("%d.%m.%Y"))
    finally:
        dbm.SessionLocal.remove()


# ── Season call list (optional) ──────────────────────────────────────────────
def next_season(month: int) -> str:
    """Stored tyres that are mounted next: summer tyres in spring, winter in autumn."""
    return "sommer" if 1 <= month <= 6 else "winter"


def contact_enabled() -> bool:
    if "_tsm_contact" not in g:
        try:
            s = dbm.SessionLocal().query(Settings).first()
            g._tsm_contact = bool(s and s.enable_contact)
        except Exception:
            _log.exception("Could not read the contact setting")
            g._tsm_contact = False
    return g._tsm_contact


def call_list():
    if not contact_enabled():
        abort(404)
    season = request.args.get("season") or next_season(datetime.now().month)
    if season not in ("sommer", "winter", "allwetter", "all"):
        season = "all"
    db = dbm.SessionLocal()
    try:
        query = db.query(WheelSet)
        if season != "all":
            # Entries without a season would otherwise be forgotten.
            query = query.filter((WheelSet.season == season) | WheelSet.season.is_(None))
        items = query.order_by(WheelSet.customer_name).all()
        return render_template("call_list.html", items=items, season=season, active="call_list")
    finally:
        dbm.SessionLocal.remove()


def register(app) -> None:
    app.config.setdefault("MAX_CONTENT_LENGTH", 8 * 1024 * 1024)

    @app.context_processor
    def inject_contact():
        return {"contact_enabled": contact_enabled()}

    app.add_url_rule("/backups/restore", "restore_backup", restore_backup, methods=["GET", "POST"])
    app.add_url_rule("/settings/extras", "save_extras", save_extras, methods=["POST"])
    app.add_url_rule("/import", "import_wheelsets", import_wheelsets, methods=["GET", "POST"])
    app.add_url_rule("/import/confirm", "import_confirm", import_confirm, methods=["POST"])
    app.add_url_rule("/wheelsets/<int:wid>/label", "wheelset_label", wheelset_label)
    app.add_url_rule("/call-list", "call_list", call_list)
