"""Vendored from diytracker/services/search.py — the pattern builders only.

search_events()/search_venues() are request-shaped and stay in the app; the
admin screens AND their own base queries onto these patterns instead. Nothing
here touches the models, so the whole slice is pure string work.
"""

# Long enough for a band plus a city, short enough that nobody can hand the
# database a kilobyte of LIKE patterns.
MAX_QUERY_LENGTH = 80
MAX_TERMS = 6


def normalise_query(raw):
    """Trimmed, length-capped query string; '' when there is nothing to search."""
    return " ".join((raw or "").split())[:MAX_QUERY_LENGTH].strip()


def _terms(query):
    return [term for term in query.split(" ") if term][:MAX_TERMS]


def _pattern(term):
    """LIKE pattern matching *term* anywhere, with wildcards neutralised.

    Without escaping, a query of "%" matches every row and "_" matches any
    single character — user input must not be able to steer the pattern.
    """
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def like_patterns(query):
    """Escaped LIKE patterns, one per term of an already-normalised query,
    for callers that AND them onto their own base query (claim-page search).
    """
    return [_pattern(term) for term in _terms(query)]
