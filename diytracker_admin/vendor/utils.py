"""Vendored from diytracker/utils.py.

Two slices only: the leading-PLZ split (needed by venue.normalize_city) and
the genre taxonomy (needed by models._sync_event_parent_genres, which derives
Event.parent_genres on every insert/update). See vendor/__init__.py for the
sync contract.
"""

import re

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


# ---------------------------------------------------------------------------
# Genre taxonomy
# ---------------------------------------------------------------------------

# Event-format descriptors that appear in petzi's style field but are not
# musical genres. Stripped before mapping to a parent genre.
_GENRE_NOISE = {
    "concert",
    "konzert",
    "live",
    "club",
    "festival",
    "party",
    "workshop",
    "performance",
    "theatre",
    "theater",
    "movie",
    "outdoor",
    "free",
    "covers",
    "unbekannt",
    "unknown",
}

# Parent genres in the order they should appear in UI listings.
PARENT_GENRES_ORDER = [
    "Metal",
    "Hardcore",
    "Punk",
    "Rock",
    "Goth/Industrial",
    "Electronic",
    "Hip-Hop",
    "Folk",
    "Jazz/Blues",
    "Reggae/Ska",
    "Pop",
    "Other",
]

# Sub-genre → parent genre. Keys are lowercased.
_GENRE_PARENT_MAP = {
    # Metal
    "metal": "Metal",
    "heavy metal": "Metal",
    "black metal": "Metal",
    "melodic black metal": "Metal",
    "death metal": "Metal",
    "melodic death metal": "Metal",
    "brutal death metal": "Metal",
    "doom metal": "Metal",
    "doom": "Metal",
    "thrash metal": "Metal",
    "speed metal": "Metal",
    "power metal": "Metal",
    "folk metal": "Metal",
    "viking metal": "Metal",
    "pagan metal": "Metal",
    "gothic metal": "Metal",
    "melodic metal": "Metal",
    "progressive metal": "Metal",
    "alternative metal": "Metal",
    "nu metal": "Metal",
    "extreme metal": "Metal",
    "dark metal": "Metal",
    "post metal": "Metal",
    "post-metal": "Metal",
    "sludge": "Metal",
    "drone": "Metal",
    "djent": "Metal",
    # Hardcore
    "hardcore": "Hardcore",
    "metalcore": "Hardcore",
    "deathcore": "Hardcore",
    "grindcore": "Hardcore",
    "goregrind": "Hardcore",
    "post hardcore": "Hardcore",
    "post-hardcore": "Hardcore",
    "beatdown": "Hardcore",
    "crossover": "Hardcore",
    "emo": "Hardcore",
    "screamo": "Hardcore",
    "powerviolence": "Hardcore",
    "mathcore": "Hardcore",
    # Punk
    "punk": "Punk",
    "punk rock": "Punk",
    "crustpunk": "Punk",
    "crust punk": "Punk",
    "crust": "Punk",
    "post-punk": "Punk",
    "post punk": "Punk",
    # Rock
    "rock": "Rock",
    "hard rock": "Rock",
    "rock'n'roll": "Rock",
    "rock n roll": "Rock",
    "rock and roll": "Rock",
    "alternative": "Rock",
    "indie": "Rock",
    "grunge": "Rock",
    "stoner rock": "Rock",
    "stoner": "Rock",
    "garage": "Rock",
    "psychedelic": "Rock",
    "experimental": "Rock",
    "shoegaze": "Rock",
    # Goth / Industrial
    "goth": "Goth/Industrial",
    "gothic": "Goth/Industrial",
    "industrial": "Goth/Industrial",
    "ebm": "Goth/Industrial",
    "darkwave": "Goth/Industrial",
    "new wave": "Goth/Industrial",
    "ndw": "Goth/Industrial",
    "wave": "Goth/Industrial",
    "neofolk": "Goth/Industrial",
    "synthpop": "Goth/Industrial",
    # Electronic
    "electro": "Electronic",
    "electronic": "Electronic",
    "techno": "Electronic",
    "house": "Electronic",
    "trance": "Electronic",
    "drum & bass": "Electronic",
    "drum and bass": "Electronic",
    "dnb": "Electronic",
    "dubstep": "Electronic",
    "synth": "Electronic",
    "ambient": "Electronic",
    "noise": "Electronic",
    "hyperpop": "Electronic",
    "gabber": "Electronic",
    "psycore": "Electronic",
    # Hip-Hop
    "hip-hop": "Hip-Hop",
    "hip hop": "Hip-Hop",
    "hiphop": "Hip-Hop",
    "rap": "Hip-Hop",
    "urban": "Hip-Hop",
    # Folk
    "folk": "Folk",
    "songwriting": "Folk",
    "songwriter": "Folk",
    # Jazz / Blues
    "jazz": "Jazz/Blues",
    "blues": "Jazz/Blues",
    "soul": "Jazz/Blues",
    # Reggae / Ska
    "reggae": "Reggae/Ska",
    "dub": "Reggae/Ska",
    "dancehall": "Reggae/Ska",
    "ska": "Reggae/Ska",
    # Pop
    "pop": "Pop",
}


def _split_genre_tokens(raw):
    if not raw:
        return []
    return [p.strip() for p in raw.replace("·", ",").split(",") if p.strip()]


def clean_genre_tokens(raw):
    """Return the sub-genre tokens from *raw* with noise descriptors removed."""
    return [t for t in _split_genre_tokens(raw) if t.lower() not in _GENRE_NOISE]


def parent_genres(raw):
    """Map a comma-separated genre string to a de-duplicated list of parents.

    Noise descriptors (concert, club, festival, …) are dropped. Unknown
    tokens collapse to ``'Other'``. The result is ordered by
    :data:`PARENT_GENRES_ORDER`.
    """
    seen = set()
    for token in _split_genre_tokens(raw):
        low = token.lower()
        if low in _GENRE_NOISE:
            continue
        seen.add(_GENRE_PARENT_MAP.get(low, "Other"))
    return [p for p in PARENT_GENRES_ORDER if p in seen]


def parent_for_token(token):
    """Return the parent genre for a single sub-genre token (or 'Other')."""
    return _GENRE_PARENT_MAP.get((token or "").lower(), "Other")
