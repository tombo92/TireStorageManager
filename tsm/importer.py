#!/usr/bin/env python
"""
Import wheel sets from CSV or Excel files.

Importing only adds entries. A row whose position is occupied, unknown or
disabled, or whose data is incomplete, is reported and skipped.
"""
from __future__ import annotations

import csv
import io
from datetime import datetime

from openpyxl import load_workbook

from tsm.models import AuditLog, Settings, WheelSet
from tsm.plates import matches
from tsm.positions import get_disabled_positions, get_effective_positions, get_layout, get_occupied_positions

MAX_ROWS = 5000
MAX_BYTES = 5 * 1024 * 1024

# Column headings (lower case) per field: our own export plus common names.
COLUMNS = {
    "customer_name": ("customer_name", "kunde", "name", "kundenname", "customer"),
    "license_plate": ("license_plate", "kennzeichen", "plate"),
    "car_type": ("car_type", "fahrzeug", "auto", "vehicle", "car"),
    "storage_position": ("storage_position", "position", "lagerplatz", "platz"),
    "note": ("note", "notiz", "bemerkung"),
    "tire_manufacturer": ("tire_manufacturer", "hersteller", "manufacturer"),
    "tire_size": ("tire_size", "größe", "groesse", "reifengröße", "size"),
    "tire_age": ("tire_age", "alter/dot", "alter", "dot", "age"),
    "season": ("season", "saison"),
    "rim_type": ("rim_type", "felge", "felgenart", "rim"),
    "exchange_note": ("exchange_note", "wechselnotiz"),
    "tires_need_renewal": ("tires_need_renewal", "erneuerung"),
    "customer_phone": ("customer_phone", "telefon", "phone", "tel"),
    "customer_email": ("customer_email", "e-mail", "email", "mail"),
}
REQUIRED = ("customer_name", "license_plate", "car_type", "storage_position")
_ALIASES = {alias: field for field, names in COLUMNS.items() for alias in names}
_SEASONS = {"sommer": "sommer", "summer": "sommer", "winter": "winter",
            "allwetter": "allwetter", "ganzjahr": "allwetter", "all-season": "allwetter"}
_RIMS = {"stahl": "stahl", "steel": "stahl", "alu": "alu", "alloy": "alu"}


class ImportFileError(ValueError):
    """``key`` is a translation key."""

    def __init__(self, key: str, **params):
        super().__init__(key)
        self.key = key
        self.params = params


def _cells(filename: str, data: bytes):
    if filename.lower().endswith(".xlsx"):
        try:
            sheet = load_workbook(io.BytesIO(data), read_only=True, data_only=True).worksheets[0]
            for row in sheet.iter_rows(values_only=True):
                yield ["" if v is None else str(v) for v in row]
        except Exception as e:  # openpyxl raises many types for bad files
            raise ImportFileError("import_unreadable") from e
        return
    if not filename.lower().endswith(".csv"):
        raise ImportFileError("import_wrong_type")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")  # Excel on German Windows
    first = text.split("\n", 1)[0]
    delimiter = max(";,\t", key=first.count)
    try:
        yield from csv.reader(io.StringIO(text), delimiter=delimiter)
    except csv.Error as e:
        raise ImportFileError("import_unreadable") from e


def read_rows(filename: str, data: bytes) -> list[dict]:
    """Rows as ``{field: text, "line": n}``. Headings may start further down."""
    if len(data) > MAX_BYTES:
        raise ImportFileError("import_too_big", n=MAX_ROWS)
    header: list[str | None] | None = None
    rows = []
    for line, cells in enumerate(_cells(filename, data), 1):
        names = [_ALIASES.get(c.strip().lower()) for c in cells]
        if set(REQUIRED) <= set(names):
            header = names  # also skips repeated heading rows of our XLSX export
            continue
        if header is None:
            if line > 20:
                break
            continue
        row = {f: c.strip() for f, c in zip(header, cells, strict=False) if f}
        # Empty lines and section titles have at most one filled column.
        if sum(bool(v) for v in row.values()) < 2:
            continue
        rows.append({**row, "line": line})
        if len(rows) > MAX_ROWS:
            raise ImportFileError("import_too_big", n=MAX_ROWS)
    if header is None:
        raise ImportFileError("import_no_header")
    return rows


def plan(db, rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Split rows into importable ones and rejected ones with a reason."""
    s = db.query(Settings).first()
    fmt = s.plate_format if s else None
    known = set(get_effective_positions(db)) | set(get_layout(db).codes)
    disabled = get_disabled_positions(db)
    taken = get_occupied_positions(db)
    ready, rejected = [], []
    for row in rows:
        position = row.get("storage_position", "")
        if position not in known:
            position = position.upper()
        plate = row.get("license_plate", "").upper()
        if not all(row.get(f) for f in REQUIRED):
            reason = "import_missing"
        elif not matches(plate, fmt):
            reason = "import_bad_plate"
        elif position not in known:
            reason = "import_unknown_position"
        elif position in disabled:
            reason = "import_disabled_position"
        elif position in taken:
            reason = "import_occupied"
        else:
            taken.add(position)
            ready.append({**row, "license_plate": plate, "storage_position": position})
            continue
        rejected.append({**row, "reason": reason})
    return ready, rejected


def _date(value: str | None):
    try:
        return datetime.fromisoformat(value) if value else None
    except ValueError:
        return None


def apply(db, rows: list[dict]) -> int:
    """Add the planned rows in one transaction."""
    s = db.query(Settings).first()
    contact = bool(s and s.enable_contact)
    for row in rows:
        def text(field, limit, row=row):
            return row.get(field, "")[:limit] or None

        w = WheelSet(
            customer_name=row["customer_name"][:200],
            license_plate=row["license_plate"][:50],
            car_type=row["car_type"][:200],
            storage_position=row["storage_position"],
            note=text("note", 2000),
            tire_manufacturer=text("tire_manufacturer", 100),
            tire_size=text("tire_size", 50),
            tire_age=text("tire_age", 20),
            season=_SEASONS.get(row.get("season", "").lower()),
            rim_type=_RIMS.get(row.get("rim_type", "").lower()),
            exchange_note=text("exchange_note", 2000),
            tires_need_renewal=row.get("tires_need_renewal", "").lower() in ("1", "ja", "yes", "x", "\u26a0"),
            customer_phone=text("customer_phone", 40) if contact else None,
            customer_email=text("customer_email", 200) if contact else None,
        )
        created = _date(row.get("created_at"))
        if created:
            w.created_at = created
        db.add(w)
    db.add(AuditLog(action="import", details=f"{len(rows)} Radsätze importiert"))
    db.commit()
    return len(rows)
