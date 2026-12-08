"""Venue and event dedup — the write paths with no web equivalent.

The pure grouping functions are vendored from the app (vendor/venue.py,
vendor/event_dedup.py) and unit-tested there. What matters here is the layer
this tool owns: that a scan produces an applicable plan, that applying it
actually merges, and that the page cache is invalidated afterwards — the
public calendar is cached for an hour, so a merge nobody sees is a bug.
"""

import pytest

from diytracker_admin import events as admin_events
from diytracker_admin import venues
from diytracker_admin.core import AdminError
from diytracker_admin.vendor.models import Event, EventGenre, Venue, db


def _prime_cache(cache_dir):
    """Two files standing in for cached pages, so busting is observable."""
    for name in ("de_calendar", "fr_calendar"):
        (cache_dir / name).write_text("cached")
    return sorted(p.name for p in cache_dir.iterdir())


class TestVenueDedup:
    def test_scan_groups_exact_duplicates(self, app, make_venue):
        make_venue(name="Rote Fabrik", city="Zürich", plz="8005")
        make_venue(name="rote  fabrik", city="Zürich", plz="8005")
        make_venue(name="Reitschule", city="Bern", plz="3011")

        plan = venues.scan()

        assert plan.n_venues == 3
        assert len(plan.auto_groups) == 1
        group = plan.auto_groups[0]
        assert len(group.losers) == 1

    def test_merge_repoints_events_and_busts_the_cache(
        self, app, cache_dir, make_venue, make_event
    ):
        survivor = make_venue(name="Rote Fabrik", city="Zürich", canton="ZH")
        loser = make_venue(name="Rote Fabrik", city="", canton=None, plz="8005")
        event = make_event(venue=loser)
        assert _prime_cache(cache_dir)

        result = venues.merge_venue_group(survivor.id, [loser.id])

        assert result.events_repointed == 1
        assert result.venues_deleted == 1
        assert db.session.get(Event, event.id).venue_id == survivor.id
        assert db.session.get(Venue, loser.id) is None
        assert list(cache_dir.iterdir()) == [], "merge left the page cache stale"

    def test_merge_of_an_already_merged_venue_raises(self, app, make_venue):
        survivor = make_venue(name="Rote Fabrik", city="Zürich")
        with pytest.raises(AdminError):
            venues.merge_venue_group(survivor.id, [424242])


class TestEventDedup:
    def test_scan_pairs_same_day_near_duplicates(self, app, make_venue, make_event):
        venue = make_venue()
        make_event(name="Noise Night At The Fabrik", venue=venue, days_from_now=5)
        make_event(name="Noise Night At Fabrik", venue=venue, days_from_now=5)
        make_event(name="Quiet Morning", venue=venue, days_from_now=5)

        n_scanned, pairs = admin_events.scan_event_dups()

        assert n_scanned == 3
        assert len(pairs) == 1
        assert {pairs[0].a.name, pairs[0].b.name} == {
            "Noise Night At The Fabrik",
            "Noise Night At Fabrik",
        }

    def test_scan_skips_past_events_by_default(self, app, make_venue, make_event):
        venue = make_venue()
        make_event(name="Old Noise Night Show", venue=venue, days_from_now=-30)
        make_event(name="Old Noise Night Party", venue=venue, days_from_now=-30)

        assert admin_events.scan_event_dups()[1] == []
        assert admin_events.scan_event_dups(include_past=True)[1]

    def test_merge_pair_busts_the_cache(self, app, cache_dir, make_venue, make_event):
        venue = make_venue()
        rich = make_event(
            name="Noise Night At The Fabrik",
            venue=venue,
            days_from_now=5,
            description="full listing",
        )
        thin = make_event(name="Noise Night At Fabrik", venue=venue, days_from_now=5)
        assert _prime_cache(cache_dir)

        survivor, n_deleted = admin_events.merge_event_pair(rich.id, thin.id)

        assert n_deleted == 1
        assert survivor.id == rich.id  # the more complete row wins
        assert db.session.get(Event, thin.id) is None
        assert list(cache_dir.iterdir()) == [], "merge left the page cache stale"

    def test_merge_pair_counts_genres_and_drops_the_losers_links(
        self, app, make_venue, make_event
    ):
        venue = make_venue()
        bare = make_event(name="Noise Night At The Fabrik", venue=venue, genre="")
        tagged = make_event(
            name="Noise Night At Fabrik", venue=venue, genre="Noise, Punk"
        )

        survivor, _ = admin_events.merge_event_pair(bare.id, tagged.id)

        # Having genres is what makes the newer row the richer one.
        assert survivor.id == tagged.id
        assert db.session.get(Event, tagged.id).genre_names == "Noise, Punk"

        # A loser that had genres loses its event_genre links with it.
        tagged_bare = make_event(
            name="Noise Night At Fabrik Again", venue=venue, genre="Punk"
        )
        richer = make_event(
            name="Noise Night At Fabrik Again",
            venue=venue,
            genre="Noise",
            description="full listing",
        )
        admin_events.merge_event_pair(tagged_bare.id, richer.id)
        assert EventGenre.query.filter_by(event_id=tagged_bare.id).count() == 0
        assert db.session.get(Event, richer.id).genre_names == "Noise"

    def test_merge_pair_returns_none_when_one_side_is_gone(self, app, make_event):
        event = make_event()
        assert admin_events.merge_event_pair(event.id, 424242) is None
