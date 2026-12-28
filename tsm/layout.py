#!/usr/bin/env python
"""
Storage layout: which positions exist in a warehouse and how they are grouped.

A layout is a list of areas. A position code is
``prefix + unit + side + level + slot``; sides are optional.

Installations without a stored layout (all versions before this one) use
DEFAULT_LAYOUT, which produces exactly the codes the old fixed scheme had.
"""
from __future__ import annotations

import copy
import json
import re

MAX_AREAS = 12
MAX_POSITIONS = 5000
MAX_CODE_LENGTH = 20
PARTS = ("units", "sides", "levels", "slots")

DEFAULT_LAYOUT = {
    "areas": [
        {
            "name": "Container",
            "prefix": "C",
            "unit_label": "Container",
            "units": ["1", "2", "3", "4"],
            "sides": ["R", "L"],
            "levels": ["O", "M", "U"],
            "slots": ["LL", "L", "MM", "M", "RR", "R"],
        },
        {
            "name": "Garage",
            "prefix": "GR",
            "unit_label": "Garage \u2013 Regal",
            "units": [str(n) for n in range(1, 9)],
            "sides": [],
            "levels": ["O", "M", "U"],
            "slots": ["L", "M", "R"],
        },
    ]
}

_TOKEN_RE = re.compile(r"^[A-Z0-9\u00c4\u00d6\u00dc._-]*$")


class LayoutError(ValueError):
    """Invalid layout definition. ``key`` is a translation key."""

    def __init__(self, key: str, **params):
        super().__init__(key)
        self.key = key
        self.params = params


class Layout:
    """A validated layout with its generated position codes."""

    def __init__(self, data: dict):
        self.data = data
        self.areas = data["areas"]
        self.codes: list[str] = []
        # code -> (sort key, area index, group label)
        self.index: dict[str, tuple[tuple, int, str]] = {}
        for a, area in enumerate(self.areas):
            sides = area["sides"] or [""]
            for u, unit in enumerate(area["units"]):
                label = f"{area['unit_label']} {unit}".strip()
                for s, side in enumerate(sides):
                    for lv, level in enumerate(area["levels"]):
                        for p, slot in enumerate(area["slots"]):
                            code = f"{area['prefix']}{unit}{side}{level}{slot}"
                            if len(code) > MAX_CODE_LENGTH:
                                raise LayoutError("layout_code_too_long", code=code)
                            if code in self.index:
                                raise LayoutError("layout_duplicate", code=code)
                            self.index[code] = ((a, u, s, lv, p), a, label)
                            self.codes.append(code)

    def sort_key(self, code: str) -> tuple:
        entry = self.index.get(code)
        if entry:
            return (*entry[0], "")
        return (len(self.areas), 0, 0, 0, 0, code)

    def area_index(self, code: str) -> int | None:
        entry = self.index.get(code)
        return entry[1] if entry else None

    def group_label(self, code: str) -> str | None:
        entry = self.index.get(code)
        return entry[2] if entry else None

    def area_codes(self, prefix: str) -> list[str] | None:
        """All codes of the area with *prefix*, or None if there is no such area."""
        for a, area in enumerate(self.areas):
            if area["prefix"] == prefix:
                return [c for c in self.codes if self.index[c][1] == a]
        return None


def css_kind(area_index: int | None) -> str:
    """Suffix for the ``pos-*`` / ``section-*`` CSS classes of an area."""
    if area_index is None:
        return "other"
    if area_index < 2:
        return ("container", "garage")[area_index]
    return f"area-{(area_index - 2) % 4 + 3}"


def parse_values(text: str) -> list[str]:
    """``"1-4, A, B"`` -> ``["1", "2", "3", "4", "A", "B"]`` (upper-cased)."""
    values: list[str] = []
    for raw in (text or "").split(","):
        token = raw.strip().upper()
        if not token:
            continue
        span = re.fullmatch(r"(\d{1,4})\s*-\s*(\d{1,4})", token)
        if span:
            first, last = int(span.group(1)), int(span.group(2))
            if last < first or last - first >= MAX_POSITIONS:
                raise LayoutError("layout_bad_range", value=token)
            values.extend(str(n) for n in range(first, last + 1))
        else:
            values.append(token)
    return values


def format_values(values: list[str]) -> str:
    """Inverse of parse_values: collapse runs of numbers into ranges."""
    if len(values) > 2 and all(v.isdigit() and str(int(v)) == v for v in values):
        numbers = [int(v) for v in values]
        if numbers == list(range(numbers[0], numbers[-1] + 1)):
            return f"{numbers[0]}-{numbers[-1]}"
    return ", ".join(values)


def build(areas: list[dict]) -> Layout:
    """Validate raw area definitions and return the Layout."""
    if not areas:
        raise LayoutError("layout_no_area")
    if len(areas) > MAX_AREAS:
        raise LayoutError("layout_too_many_areas", n=MAX_AREAS)
    clean, total, prefixes = [], 0, set()
    for area in areas:
        name = str(area.get("name") or "").strip()[:40]
        prefix = str(area.get("prefix") or "").strip().upper()
        if not name:
            raise LayoutError("layout_name_missing")
        if prefix in prefixes:
            raise LayoutError("layout_prefix_twice", prefix=prefix)
        prefixes.add(prefix)
        item = {
            "name": name,
            "prefix": prefix,
            "unit_label": str(area.get("unit_label") or "").strip()[:40] or name,
        }
        count = 1
        for part in PARTS:
            values = [str(v) for v in area.get(part) or []]
            if part != "sides" and not values:
                raise LayoutError("layout_part_missing", area=name)
            if len(set(values)) != len(values):
                raise LayoutError("layout_duplicate", code=", ".join(values))
            item[part] = values
            count *= len(values) or 1
        for token in [prefix, *(v for part in PARTS for v in item[part])]:
            if not _TOKEN_RE.match(token):
                raise LayoutError("layout_bad_chars", value=token)
        total += count
        if total > MAX_POSITIONS:
            raise LayoutError("layout_too_big", n=MAX_POSITIONS)
        clean.append(item)
    return Layout({"areas": clean})


_default: Layout | None = None


def default_layout() -> Layout:
    global _default
    if _default is None:
        _default = Layout(copy.deepcopy(DEFAULT_LAYOUT))
    return _default


def load(stored: str | None) -> Layout:
    """Layout from the settings column; the default if empty or unreadable."""
    if stored:
        try:
            return build(json.loads(stored)["areas"])
        except (ValueError, TypeError, KeyError, AttributeError):
            pass
    return default_layout()
