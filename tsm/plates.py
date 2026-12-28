#!/usr/bin/env python
"""
Licence plate rules per country.

The patterns are used by the server (Python) and by the browser
(static/js/script.js), so stick to syntax both understand. All of them are
matched case-insensitively.
"""
from __future__ import annotations

import re

DEFAULT_FORMAT = "de"

PATTERNS: dict[str, str] = {
    # Germany: M AB 1234, B-A 1 H
    "de": r"^[A-ZÄÖÜ]{1,3}[\s\-]?[A-Z]{1,2}[\s\-]?\d{1,4}(?:[\s\-]?[EH])?$",
    # Austria: district, then 2-7 characters with at least one digit
    "at": r"^[A-ZÄÖÜ]{1,2}[\s\-]?(?=[A-Z\s\-]*\d)[A-Z0-9][A-Z0-9\s\-]{1,6}$",
    # Switzerland: canton and up to six digits
    "ch": (r"^(?:AG|AI|AR|BE|BL|BS|FR|GE|GL|GR|JU|LU|NE|NW|OW|SG|SH|SO|SZ|"
           r"TG|TI|UR|VD|VS|ZG|ZH)[\s\-]?\d{1,6}(?:[\s\-]?[UVZ])?$"),
    # Any plate: letters, digits and the usual separators
    "free": r"^[A-ZÄÖÜ0-9][A-ZÄÖÜ0-9\s\-.·]{0,19}$",
}

_COMPILED = {key: re.compile(value, re.IGNORECASE) for key, value in PATTERNS.items()}


def normalize_format(fmt: str | None) -> str:
    return fmt if fmt in PATTERNS else DEFAULT_FORMAT


def matches(value: str, fmt: str | None = None) -> bool:
    return bool(_COMPILED[normalize_format(fmt)].match(value.strip()))
