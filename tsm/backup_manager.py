#!/usr/bin/env python
# @Date    : 2026-02-03 06:54:54
# @Author  : Tom Brandherm (https://github.com/tombo92)
# @Link    : https://github.com/tombo92/TireStorageManager
"""
Backup Manager
"""
# ========================================================
# IMPORTS
# ========================================================
import csv
import logging
import os
import re
import shutil
import sqlite3
import threading
from datetime import UTC, datetime, timedelta

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# --------------------------------------------------------
# Local Imports
# --------------------------------------------------------
from config import BACKUP_DIR
from tsm.db import SessionLocal
from tsm.layout import css_kind
from tsm.models import AuditLog, Settings, WheelSet
from tsm.positions import get_layout, group_by_area


# ========================================================
# CLASSES
# ========================================================
class BackupManager(threading.Thread):
    daemon = True

    _log = logging.getLogger("TSM.backup")

    def __init__(self, engine, backup_dir):
        super().__init__()
        self.engine = engine
        self.backup_dir = backup_dir
        self._stop_event = threading.Event()
        self._last_run = None

    def stop(self):
        self._stop_event.set()

    def run(self):
        while not self._stop_event.is_set():
            try:
                db = SessionLocal()
                try:
                    settings = db.query(Settings).first()
                    if settings is None:
                        settings = Settings(backup_interval_minutes=60,
                                            backup_copies=10)
                        db.add(settings)
                        db.commit()
                    interval = max(1, int(settings.backup_interval_minutes))
                    due = False
                    if self._last_run is None:
                        self._last_run = datetime.now(UTC)
                    elif ((datetime.now(UTC) - self._last_run)
                          >= timedelta(minutes=interval)):
                        due = True
                finally:
                    SessionLocal.remove()
                if due:
                    self.perform_backup()
                    self._last_run = datetime.now(UTC)
            except Exception:
                self._log.warning("BackupManager loop error",
                                  exc_info=True)
            self._stop_event.wait(30)

    def _mirror(self, files: list[str]) -> None:
        """Copy the new backup to the second target. Never fails the backup."""
        db = SessionLocal()
        try:
            settings = db.query(Settings).first()
            if settings is None or not settings.backup_mirror_dir:
                return
            target = settings.backup_mirror_dir
            error = None
            try:
                # The folder is not created: an unplugged drive must not turn
                # into a folder on the system disk.
                if not os.path.isdir(target):
                    raise OSError(f"Folder not found: {target}")
                for path in files:
                    part = os.path.join(target, os.path.basename(path) + ".part")
                    shutil.copyfile(path, part)
                    os.replace(part, part[:-len(".part")])
            except OSError as e:
                error = str(e)
                self._log.warning("Copy to second backup target failed: %s", e)
            settings.backup_mirror_error = error
            db.commit()
        finally:
            SessionLocal.remove()

    def perform_backup(self):
        """Perform a backup of the database and export a CSV and XLSX snapshot. Old backups
        """
        ts = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        bfile = os.path.join(self.backup_dir, f"wheel_storage_{ts}.db")

        raw = self.engine.raw_connection()
        try:
            src = raw.driver_connection  # sqlite3.Connection
            dest = sqlite3.connect(bfile)
            try:
                with dest:
                    src.backup(dest)
            finally:
                dest.close()
        finally:
            raw.close()

        csvfile = os.path.join(self.backup_dir, f"wheel_storage_{ts}.csv")
        export_csv_snapshot(csvfile)

        xlsxfile = os.path.join(self.backup_dir, f"wheel_storage_{ts}.xlsx")
        export_xlsx_snapshot(xlsxfile)

        self._mirror([bfile, csvfile, xlsxfile])

        db = SessionLocal()
        try:
            db.add(AuditLog(action="backup",
                            details=f"Backup erstellt: {os.path.basename(bfile)}"))
            db.commit()

            settings = db.query(Settings).first()
            keep = max(1, settings.backup_copies if settings else 10)

            prune_backups(self.backup_dir, keep)
            mirror = settings.backup_mirror_dir if settings else None
            if mirror and not settings.backup_mirror_error:
                prune_backups(mirror, keep)
        finally:
            SessionLocal.remove()


# ========================================================
# FUNCTIONS
# ========================================================
# Only files named like our backups are ever rotated away.
_BACKUP_NAME = re.compile(r"^wheel_storage_\d{8}-\d{6}\.(db|csv|xlsx)$")


def prune_backups(folder: str, keep: int) -> None:
    """Keep the newest *keep* backup files of each type in *folder*."""
    for ext in ("db", "csv", "xlsx"):
        try:
            names = sorted(f for f in os.listdir(folder)
                           if f.startswith("wheel_storage_") and f.endswith("." + ext))
        except OSError:
            return
        for name in names[:-keep]:
            if not _BACKUP_NAME.match(name):
                continue
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass
def export_csv_snapshot(target_path: str | None = None) -> str:
    db = SessionLocal()
    try:
        rows = db.query(WheelSet).order_by(
            WheelSet.storage_position.asc()).all()
        if target_path is None:
            ts = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
            target_path = os.path.join(BACKUP_DIR, f"wheel_storage_{ts}.csv")
        with open(target_path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=';')
            w.writerow(["customer_name", "license_plate", "car_type", "note",
                        "storage_position",
                        "tire_manufacturer", "tire_size", "tire_age",
                        "season", "rim_type", "exchange_note",
                        "tires_need_renewal",
                        "created_at", "updated_at",
                        "customer_phone", "customer_email"])
            for r in rows:
                w.writerow([
                    r.customer_name,
                    r.license_plate,
                    r.car_type,
                    r.note or "",
                    r.storage_position,
                    r.tire_manufacturer or "",
                    r.tire_size or "",
                    r.tire_age or "",
                    r.season or "",
                    r.rim_type or "",
                    r.exchange_note or "",
                    "1" if r.tires_need_renewal else "0",
                    (r.created_at.isoformat() if r.created_at else ""),
                    (r.updated_at.isoformat() if r.updated_at else ""),
                    r.customer_phone or "",
                    r.customer_email or "",
                ])
        filename = os.path.basename(target_path)
        db.add(AuditLog(action="backup_csv",
                        details=f"CSV exportiert: {filename}"))
        db.commit()
        return target_path
    finally:
        SessionLocal.remove()


def export_xlsx_snapshot(target_path: str | None = None) -> str:
    """Export a print-ready XLSX inventory grouped by storage area and unit."""
    db = SessionLocal()
    try:
        rows = db.query(WheelSet).all()
        groups = group_by_area(rows, get_layout(db))

        if target_path is None:
            ts = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
            target_path = os.path.join(BACKUP_DIR, f"wheel_storage_{ts}.xlsx")

        # ── styles ────────────────────────────────────────────────────────
        CONTAINER_FILL = PatternFill("solid", fgColor="BDD7EE")
        GARAGE_FILL = PatternFill("solid", fgColor="C6EFCE")
        OTHER_FILL = PatternFill("solid", fgColor="FFFFCC")
        AREA_FILLS = {
            "container": CONTAINER_FILL, "garage": GARAGE_FILL,
            "area-3": PatternFill("solid", fgColor="FCE4D6"),
            "area-4": PatternFill("solid", fgColor="E2D5F1"),
            "area-5": PatternFill("solid", fgColor="D9F2F2"),
            "area-6": PatternFill("solid", fgColor="F8D7E3"),
        }
        HEADER_FILL = PatternFill("solid", fgColor="2F75B6")
        ALT_FILL = PatternFill("solid", fgColor="F2F2F2")
        THIN = Side(style="thin")
        FULL_BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

        # ── workbook ──────────────────────────────────────────────────────
        wb = Workbook()
        ws = wb.active
        ws.title = "Bestandsübersicht"

        col_widths = [5, 14, 24, 14, 22, 24, 14, 12, 10, 10, 10, 5]
        col_headers = ["Nr.", "Position", "Kunde", "Kennzeichen",
                       "Fahrzeug", "Notiz",
                       "Hersteller", "Gr\u00f6\u00dfe", "Alter/DOT",
                       "Saison", "Erneuerung", "\u2713"]
        num_cols = len(col_headers)
        last_col = get_column_letter(num_cols)

        for i, w in enumerate(col_widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w

        # Title
        ws.merge_cells(f"A1:{last_col}1")
        c = ws["A1"]
        c.value = "Reifenlager \u2013 Bestandsübersicht"
        c.font = Font(bold=True, size=14)
        c.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 22

        # Sub-title with date and total count
        ws.merge_cells(f"A2:{last_col}2")
        c = ws["A2"]
        c.value = (
            f"Erstellt: "
            f"{datetime.now(UTC).strftime('%d.%m.%Y %H:%M')} UTC"
            f"  \u2013  Gesamt: {len(rows)} Rads\u00e4tze"
        )
        c.font = Font(italic=True, size=10)
        c.alignment = Alignment(horizontal="center")

        current_row = 3  # blank separator after header rows

        for area_index, glabel, group_rows in groups:
            group_fill = AREA_FILLS.get(css_kind(area_index), OTHER_FILL)

            # Blank row before each section (skip before first if immediately after header)
            current_row += 1

            # Section header
            ws.merge_cells(f"A{current_row}:{last_col}{current_row}")
            c = ws.cell(row=current_row, column=1,
                        value=f"  {glabel}  ({len(group_rows)} Rads\u00e4tze)")
            c.font = Font(bold=True, size=11)
            c.fill = group_fill
            c.alignment = Alignment(horizontal="left", vertical="center",
                                    indent=1)
            ws.row_dimensions[current_row].height = 18

            # Column header row
            current_row += 1
            for col_idx, header in enumerate(col_headers, 1):
                c = ws.cell(row=current_row, column=col_idx, value=header)
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = HEADER_FILL
                c.border = FULL_BORDER
                c.alignment = Alignment(horizontal="center", vertical="center")
            ws.row_dimensions[current_row].height = 16

            # Data rows
            for i, r in enumerate(group_rows):
                current_row += 1
                fill = ALT_FILL if i % 2 == 1 else None
                values = [
                    i + 1,
                    r.storage_position,
                    r.customer_name,
                    r.license_plate,
                    r.car_type,
                    r.note or "",
                    r.tire_manufacturer or "",
                    r.tire_size or "",
                    r.tire_age or "",
                    r.season or "",
                    "\u26a0" if r.tires_need_renewal else "",
                    "",
                ]
                for col_idx, val in enumerate(values, 1):
                    c = ws.cell(row=current_row, column=col_idx, value=val)
                    c.border = FULL_BORDER
                    c.alignment = Alignment(vertical="center")
                    if fill:
                        c.fill = fill
                    if col_idx == num_cols:
                        c.alignment = Alignment(horizontal="center",
                                                vertical="center")
                ws.row_dimensions[current_row].height = 15

        # Print settings: landscape, fit to one page wide
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.page_setup.fitToPage = True
        ws.page_margins.left = 0.5
        ws.page_margins.right = 0.5
        ws.page_margins.top = 0.75
        ws.page_margins.bottom = 0.75

        wb.save(target_path)
        db.add(AuditLog(
            action="backup_xlsx",
            details=f"XLSX exportiert: {os.path.basename(target_path)}"
        ))
        db.commit()
        return target_path
    finally:
        SessionLocal.remove()
