"""Venue deduplication: the scan/merge plan.

Browsing and editing venues used to live here too; they moved out when the
tool stopped duplicating the web admin, which lists venues at /venues and
edits them at /edit_venue/<id>. Dedup has no web equivalent, so it stays.

The old CLI interleaved scanning, printing, and input() in one loop;
here scan() returns a plan and merge_venue_group() applies one merge, so
the TUI can rescan after each apply (a merge can backfill a missing city
and reveal a new exact match, so plans go stale after every merge).

Nothing here ever returns `Venue.accessibility_token`. That link lets its
holder overwrite a venue's accessibility answers with no history, so it stays
out of admin listings and terminal scrollback exactly as it stays off public
pages (see the app's CLAUDE.md) — callers get a "token" marker and no more.
"""

from dataclasses import dataclass, field

from sqlalchemy import func

from diytracker_admin.cache import bust_cache
from diytracker_admin.core import AdminError, require_schema
from diytracker_admin.vendor.models import Event, Venue, VenueAccessibility, db
from diytracker_admin.vendor.venue import (
    find_dedup_candidates,
    merge_group,
    select_survivor,
)


@dataclass
class VenueInfo:
    id: int
    summary: str


@dataclass
class AutoGroup:
    survivor: VenueInfo
    losers: list


@dataclass
class PairCandidate:
    reason: str
    a: VenueInfo
    b: VenueInfo
    survivor_id: int
    loser_ids: list


@dataclass
class VenueScan:
    db_name: str
    n_venues: int
    auto_groups: list = field(default_factory=list)
    pairs: list = field(default_factory=list)


@dataclass
class MergeResult:
    backfilled: list  # (field, value, source_id)
    accessibility: list  # notes
    warnings: list
    events_repointed: int
    venues_deleted: int


def venue_summary(venue, n_events):
    plz = venue.plz.strip() if venue.plz else ""
    parts = [
        f'#{venue.id} "{venue.name}"',
        venue.city.strip() if venue.city and venue.city.strip() else "(no city)",
        plz or "(no plz)",
    ]
    if venue.address and venue.address.strip():
        parts.append(venue.address.strip())
    if venue.coords and venue.coords.strip():
        parts.append("coords")
    if venue.accessibility_token:
        parts.append("token")
    parts.append(f"{n_events} event{'' if n_events == 1 else 's'}")
    return " · ".join(parts)


def _event_counts():
    return dict(
        db.session.query(Event.venue_id, func.count(Event.id))
        .group_by(Event.venue_id)
        .all()
    )


def _check_schema():
    # create_all() only creates missing tables — it never adds columns to
    # existing ones. On a DB that predates newer model fields the dedup
    # queries would die mid-run with OperationalError, so refuse to start.
    require_schema(
        db,
        (Venue, Event, VenueAccessibility),
        "Add the missing column(s) with a one-shot ALTER TABLE against "
        "instance/events.db, then rerun dedup — this project has no Alembic "
        "and keeps no migrations directory between releases (see CLAUDE.md).",
    )


def scan():
    """One pass over all venues: exact-duplicate groups that merge
    automatically, plus pairs needing human confirmation."""
    _check_schema()
    counts = _event_counts()
    auto_groups, pairs = find_dedup_candidates(Venue.query.all())
    result = VenueScan(db_name=db.engine.url.database, n_venues=Venue.query.count())
    for group in auto_groups:
        survivor, losers = select_survivor(group, counts)
        result.auto_groups.append(
            AutoGroup(
                survivor=VenueInfo(
                    survivor.id, venue_summary(survivor, counts.get(survivor.id, 0))
                ),
                losers=[
                    VenueInfo(loser.id, venue_summary(loser, counts.get(loser.id, 0)))
                    for loser in losers
                ],
            )
        )
    for venue_a, venue_b, reason in pairs:
        survivor, losers = select_survivor([venue_a, venue_b], counts)
        result.pairs.append(
            PairCandidate(
                reason=reason,
                a=VenueInfo(
                    venue_a.id, venue_summary(venue_a, counts.get(venue_a.id, 0))
                ),
                b=VenueInfo(
                    venue_b.id, venue_summary(venue_b, counts.get(venue_b.id, 0))
                ),
                survivor_id=survivor.id,
                loser_ids=[loser.id for loser in losers],
            )
        )
    return result


def merge_venue_group(survivor_id, loser_ids):
    """Merge losers into the survivor (fresh rows by id). Returns a
    MergeResult; raises AdminError if any venue vanished (stale plan)."""
    survivor = db.session.get(Venue, survivor_id)
    losers = [db.session.get(Venue, loser_id) for loser_id in loser_ids]
    if survivor is None or any(loser is None for loser in losers):
        raise AdminError("Venue already merged away — rescan and retry.")
    stats = merge_group(survivor, losers)
    db.session.commit()
    bust_cache()
    return MergeResult(
        backfilled=stats["backfilled"],
        accessibility=stats["accessibility"],
        warnings=stats["warnings"],
        events_repointed=stats["events_repointed"],
        venues_deleted=stats["venues_deleted"],
    )
