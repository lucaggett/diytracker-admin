"""Vendored from diytracker/services/seo.py — slugify() only.

Needed by labels.unique_slug. The rest of seo.py is canonical URLs and
hreflang, which only make sense inside a request.
"""

import re
import unicodedata

# Swiss convention: umlauts transliterate to two letters (Zürich → zuerich),
# unlike the plain accent-stripping applied to everything else (Genève → geneve).
_SWISS_TRANSLIT = str.maketrans(
    {"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "ae", "Ö": "oe", "Ü": "ue", "ß": "ss"}
)


def slugify(value):
    """Slug for URLs, Swiss-style: Zürich → zuerich, Genève 8 → geneve-8."""
    value = (value or "").translate(_SWISS_TRANSLIT)
    value = unicodedata.normalize("NFKD", value)
    value = value.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", value).strip("-")
