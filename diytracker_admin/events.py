"""Event and genre deduplication.

List / status / delete used to live here too; they moved out when the tool
stopped duplicating the web admin, which already edits and deletes events at
/edit_event/<id> and /delete_event/<id>. What is left is the dedup work the
web has no equivalent for.
"""

from dataclasses import dataclass, field

from diytracker_admin.cache import bust_cache
from diytracker_admin.vendor.event_dedup import (
    find_event_dedup_candidates,
    merge_events,
    select_survivor,
)
from diytracker_admin.vendor.events import upcoming_filter
from diytracker_admin.vendor.genre_dedup import (
    find_genre_dedup_groups,
    merge_genre_tokens,
    pick_canonical,
)
from diytracker_admin.vendor.models import Event, db


@dataclass
class EventRow:
    id: int
    date: str  # YYYY-MM-DD
    status: str
    name: str
    venue: str
    submitter: str


@dataclass
class EventDedupPair:
    a: EventRow
    b: EventRow
    shared: list


@dataclass
class GenreDedupPlan:
    db_name: str
    n_events: int
    # [(variants description, canonical)] for display
    groups: list = field(default_factory=list)
    # {wrong spelling: canonical} to apply
    mapping: dict = field(default_factory=dict)


def _row(event):
    return EventRow(
        id=event.id,
        date=f"{event.date:%Y-%m-%d}",
        status=event.status,
        name=event.name,
        venue=event.venue.name if event.venue else "(no venue)",
        submitter=event.submitter.email if event.submitter else "-",
    )


def scan_event_dups(include_past=False):
    """(n_scanned, [EventDedupPair]) for events whose names share 3+ words
    on the same date."""
    q = Event.query
    if not include_past:
        q = q.filter(upcoming_filter())
    events = q.all()
    pairs = find_event_dedup_candidates(events)
    return len(events), [
        EventDedupPair(a=_row(a), b=_row(b), shared=sorted(shared))
        for a, b, shared in pairs
    ]


def merge_event_pair(id_a, id_b):
    """Merge the pair, keeping the richer event. Returns (survivor_row,
    n_deleted); None if either side was already merged away this run."""
    event_a = db.session.get(Event, id_a)
    event_b = db.session.get(Event, id_b)
    if event_a is None or event_b is None:
        return None
    survivor, losers = select_survivor([event_a, event_b])
    stats = merge_events(survivor, losers)
    db.session.commit()
    bust_cache()
    return _row(survivor), stats["events_deleted"]


def scan_genre_dups():
    """Plan for normalizing genre spellings that differ only by
    case/whitespace."""
    events = Event.query.all()
    plan = GenreDedupPlan(db_name=db.engine.url.database, n_events=len(events))
    for _key, spellings in find_genre_dedup_groups(events).items():
        canonical = pick_canonical(spellings)
        variants = ", ".join(
            f"{spelling!r} x{count}" for spelling, count in spellings.items()
        )
        plan.groups.append((variants, canonical))
        for spelling in spellings:
            if spelling != canonical:
                plan.mapping[spelling] = canonical
    return plan


def apply_genre_merge(mapping):
    """Apply a scan_genre_dups() mapping; returns the changed-event count."""
    changed = merge_genre_tokens(Event.query.all(), mapping)
    db.session.commit()
    bust_cache()
    return changed
