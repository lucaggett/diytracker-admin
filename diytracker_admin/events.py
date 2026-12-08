"""Event deduplication.

List / status / delete used to live here too; they moved out when the tool
stopped duplicating the web admin, which already edits and deletes events at
/edit_event/<id> and /delete_event/<id>. What is left is the dedup work the
web has no equivalent for.

Genre dedup went the same way: genres are rows linked through event_genre
now, and the web's /genres page merges one genre into another.
"""

from dataclasses import dataclass

from diytracker_admin.cache import bust_cache
from diytracker_admin.event_dedup import (
    find_event_dedup_candidates,
    merge_events,
    select_survivor,
)
from diytracker_admin.vendor.events import upcoming_filter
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
