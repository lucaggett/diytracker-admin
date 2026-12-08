"""Vendored from diytracker/utils.py.

Two slices only: the canton allow-list (imported by models.py for the CHECK
constraint on Venue.canton) and the leading-PLZ split (needed by
venue.normalize_city). See vendor/__init__.py for the sync contract.
"""

import re

_VALID_CODES = {
    "AG",
    "AI",
    "AR",
    "BE",
    "BL",
    "BS",
    "FR",
    "GE",
    "GL",
    "GR",
    "JU",
    "LU",
    "NE",
    "NW",
    "OW",
    "SG",
    "SH",
    "SO",
    "SZ",
    "TG",
    "TI",
    "UR",
    "VD",
    "VS",
    "ZG",
    "ZH",
}

# What Venue.canton may hold (models.Venue's CHECK constraint, ingest and venue
# creation all use this). Liechtenstein is on the calendar alongside the
# Swiss cantons; venues anywhere else are refused.
ALLOWED_VENUE_CANTONS = frozenset(_VALID_CODES | {"LI"})


_LEADING_PLZ = re.compile(r"^(\d{4})\s+(.*)$")


def split_leading_plz(value: str) -> tuple:
    """Split a leading Swiss postal code off a city string.

    ``"8005 Zürich"`` → ``("8005", "Zürich")``; no leading PLZ →
    ``("", value)``. Shared by canton inference, venue dedup and the
    scrapers so the PLZ convention lives in one place.
    """
    match = _LEADING_PLZ.match((value or "").strip())
    if match:
        return match.group(1), match.group(2)
    return "", (value or "").strip()
