#!/usr/bin/env python
# @Date    : 2026-02-03 06:54:54
# @Author  : Tom Brandherm (https://github.com/tombo92)
# @Link    : https://github.com/tombo92/TireStorageManager
"""
Positions Logic
"""
# ========================================================
# IMPORTS
# ========================================================
import json
import re

from tsm.layout import Layout, default_layout, load
from tsm.models import DisabledPosition, Settings, WheelSet

# ========================================================
# GLOBALS
# ========================================================
# Patterns of the default layout (the fixed scheme of earlier versions).
RE_CONTAINER = re.compile(r"^C([1-4])([RL])([OMU])(LL|L|MM|M|RR|R)$")
RE_GARAGE = re.compile(r"^GR([1-8])([OMU])([LMR])$")
ALL_POSITIONS = None
SORTED_POSITIONS = None


# ========================================================
# FUNCTIONS
# ========================================================
def get_layout(db) -> Layout:
    """The warehouse layout of this installation."""
    s = db.query(Settings).first()
    return load(s.storage_layout_json if s else None)


def all_valid_positions():
    """All codes of the default layout."""
    return list(default_layout().codes)


def is_valid_position(code: str, layout: Layout | None = None) -> bool:
    return code in (layout or default_layout()).index


def position_sort_key(code: str, layout: Layout | None = None):
    return (layout or default_layout()).sort_key(code)


def get_occupied_positions(db) -> set[str]:
    rows = db.query(WheelSet.storage_position).all()
    return {r[0] for r in rows}


def get_disabled_positions(db) -> set[str]:
    rows = db.query(DisabledPosition.code).all()
    return {r[0] for r in rows}


def is_known_position(db, code: str) -> bool:
    """Part of this installation's position list or layout."""
    return (is_valid_position(code, get_layout(db))
            or code in get_effective_positions(db))


def disable_position(db, code: str, reason: str | None = None) -> bool:
    """
    Mark a position as unusable. Returns True if created, False if already disabled.
    """
    if not is_known_position(db, code):
        return False
    if db.get(DisabledPosition, code):
        return False
    db.add(DisabledPosition(code=code, reason=reason))
    db.commit()
    return True


def enable_position(db, code: str) -> bool:
    """
    Remove a position from the disabled list. Returns True if removed, else False.
    """
    row = db.get(DisabledPosition, code)
    if not row:
        return False
    db.delete(row)
    db.commit()
    return True


def is_usable_position(db, code: str) -> bool:
    """
    Known in this installation and not disabled.
    """
    return is_known_position(db, code) and (code not in get_disabled_positions(db))


def first_free_position(db):
    occupied = get_occupied_positions(db)
    disabled = get_disabled_positions(db)
    effective = get_effective_positions(db)
    for code in effective:
        if code not in occupied and code not in disabled:
            return code
    return None


def free_positions(db):
    occupied = get_occupied_positions(db)
    disabled = get_disabled_positions(db)
    effective = get_effective_positions(db)
    return [
        code for code in effective
        if code not in occupied and code not in disabled
    ]


def group_by_area(rows, layout: Layout) -> list[tuple[int | None, str, list]]:
    """Sort wheel sets by position and group them per area and unit.

    Returns ``(area index or None, label, rows)``; positions outside the
    layout come last.
    """
    groups: list[tuple[int | None, str, list]] = []
    for row in sorted(rows, key=lambda r: layout.sort_key(r.storage_position)):
        area = layout.area_index(row.storage_position)
        label = layout.group_label(row.storage_position) or "Sonstige Positionen"
        if not groups or groups[-1][:2] != (area, label):
            groups.append((area, label, []))
        groups[-1][2].append(row)
    return groups


# ========================================================
# GENERATE POSITIONS AND SORT
# ========================================================
ALL_POSITIONS = all_valid_positions()
SORTED_POSITIONS = sorted(ALL_POSITIONS, key=position_sort_key)


# ========================================================
# CUSTOM POSITIONS (stored in Settings.custom_positions_json)
# ========================================================
def get_effective_positions(db) -> list[str]:
    """Return the active position list.

    If custom_positions_json is set in the DB, use that list.
    Otherwise use the positions generated from the storage layout.
    """
    s = db.query(Settings).first()
    if s and s.custom_positions_json:
        try:
            custom = json.loads(s.custom_positions_json)
            if isinstance(custom, list) and custom:
                return custom
        except (json.JSONDecodeError, TypeError):
            pass
    return list(load(s.storage_layout_json if s else None).codes)


def save_custom_positions(db, positions: list[str]) -> None:
    """Persist a custom position list to the DB."""
    s = db.query(Settings).first()
    if s is None:
        s = Settings(
            backup_interval_minutes=60,
            backup_copies=10,
        )
        db.add(s)
    s.custom_positions_json = json.dumps(
        positions, ensure_ascii=False
    )
    db.commit()


def save_layout(db, layout: Layout) -> None:
    """Store the layout; a free position list would override it, so drop it."""
    s = db.query(Settings).first()
    if s is None:
        s = Settings(backup_interval_minutes=60, backup_copies=10)
        db.add(s)
    s.storage_layout_json = (
        None if layout.data == default_layout().data
        else json.dumps(layout.data, ensure_ascii=False)
    )
    s.custom_positions_json = None
    db.commit()


def occupied_outside(db, new_positions: list[str]) -> list[str]:
    """Occupied positions that would disappear with *new_positions*."""
    current = set(get_effective_positions(db))
    lost = (get_occupied_positions(db) & current) - set(new_positions)
    layout = get_layout(db)
    return sorted(lost, key=layout.sort_key)


def reset_custom_positions(db) -> None:
    """Clear custom positions, reverting to the defaults."""
    s = db.query(Settings).first()
    if s:
        s.custom_positions_json = None
        db.commit()
