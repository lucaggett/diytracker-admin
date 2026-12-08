"""Shared pytest fixtures.

The app here is the ten-line shim from core.load_app() pointed at a temp-file
SQLite database — not the diytracker factory, which this repo cannot import
and does not need. Schema is rebuilt per test (drop_all/create_all) so tests
are isolated; create_all is fine against a scratch file, unlike the real
database the tool attaches to.
"""

import os
import sys
import tempfile

import pytest
from flask import Flask

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from diytracker_admin.vendor.models import (  # noqa: E402
    Event,
    Submitter,
    Venue,
    db,
)

# A shared temp-file DB (rather than sqlite:///:memory:) so every connection
# from the pool sees the same database.
_DB_FD, _DB_PATH = tempfile.mkstemp(suffix=".db", prefix="diytracker-admin-test-")
os.close(_DB_FD)

_app = Flask(__name__)
_app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{_DB_PATH}"
_app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db.init_app(_app)


def pytest_unconfigure(config):
    try:
        os.unlink(_DB_PATH)
    except OSError:
        pass


@pytest.fixture
def cache_dir(tmp_path, monkeypatch):
    """Redirect the page cache somewhere disposable.

    CACHE_DIR resolves under DIYTRACKER_ROOT, i.e. a real deployment's
    instance/cache — a test that called bust_cache() for real would empty the
    live site's cache. bust_cache() reads the module global, so patching it
    here covers every caller.
    """
    from diytracker_admin import cache as cache_module

    path = tmp_path / "cache"
    path.mkdir()
    monkeypatch.setattr(cache_module, "CACHE_DIR", path)
    return path


@pytest.fixture
def app(cache_dir):
    with _app.app_context():
        db.drop_all()
        db.create_all()
        try:
            yield _app
        finally:
            db.session.remove()
            db.drop_all()


# --- Model factories --------------------------------------------------------


@pytest.fixture
def make_user(app):
    def _make(
        email="user@example.com",
        password="password123",
        is_admin=False,
        is_promoter=False,
    ):
        user = Submitter(email=email)
        user.is_admin = is_admin
        user.is_promoter = is_promoter
        if password:
            user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user

    return _make


@pytest.fixture
def admin(make_user):
    return make_user(email="admin@example.com", password="adminpass", is_admin=True)


@pytest.fixture
def make_venue(app):
    def _make(name="Kasheme", city="Zürich", plz="8001", canton="ZH", **kw):
        venue = Venue(name=name, city=city, plz=plz, canton=canton, **kw)
        db.session.add(venue)
        db.session.commit()
        return venue

    return _make


@pytest.fixture
def make_event(app, make_venue):
    from datetime import datetime, time, timedelta

    from diytracker_admin.vendor.models import EventGenre, Genre

    def _genres(text):
        # The app's resolve_genres() in miniature: each comma-separated name
        # becomes a catalog row (reused when it exists), linked in order.
        rows = []
        for name in (part.strip() for part in (text or "").split(",")):
            if not name:
                continue
            genre = Genre.query.filter_by(name=name).first()
            if genre is None:
                genre = Genre(name=name)
                db.session.add(genre)
                db.session.flush()
            rows.append(genre)
        return [EventGenre(genre=g, position=i) for i, g in enumerate(rows)]

    def _make(
        name="Test Show",
        venue=None,
        days_from_now=10,
        genre="Punk",
        acts="Band A, Band B",
        **kw,
    ):
        if venue is None:
            venue = make_venue()
        ev = Event(
            name=name,
            date=datetime.now() + timedelta(days=days_from_now),
            doors=time(19, 0),
            acts=acts,
            ticket_price=kw.pop("ticket_price", "20"),
            ticket_link=kw.pop("ticket_link", ""),
            venue_id=venue.id,
            **kw,
        )
        ev.genre_links = _genres(genre)
        db.session.add(ev)
        db.session.commit()
        return ev

    return _make


@pytest.fixture
def make_label(app):
    from diytracker_admin.vendor.labels import unique_slug
    from diytracker_admin.vendor.models import Label

    def _make(promoter, name="Cool Label", **kw):
        label = Label(name=name, slug=unique_slug(name), promoter_id=promoter.id, **kw)
        db.session.add(label)
        db.session.commit()
        return label

    return _make


# --- Outgoing mail ----------------------------------------------------------


class FakeSMTP:
    """Stand-in for smtplib.SMTP_SSL as a context manager."""

    instances = []

    def __init__(self, host, port, context=None):
        self.host = host
        self.port = port
        self.login_args = None
        self.sent_message = None
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, username, password):
        self.login_args = (username, password)

    def send_message(self, msg):
        self.sent_message = msg


class BrokenSMTP(FakeSMTP):
    def login(self, username, password):
        raise ConnectionError("smtp down")


@pytest.fixture
def fake_smtp(monkeypatch):
    """Credentials in the environment and SMTP_SSL replaced; yields the class
    so a test can read `.instances`."""
    from diytracker_admin.vendor import mail

    monkeypatch.setenv("EMAIL_SERVER", "smtp.example.com")
    monkeypatch.setenv("EMAIL_USERNAME", "bot@example.com")
    monkeypatch.setenv("EMAIL_PASSWORD", "hunter2")
    FakeSMTP.instances.clear()

    def use(cls):
        monkeypatch.setattr(mail.smtplib, "SMTP_SSL", cls)
        return cls

    use(FakeSMTP)
    FakeSMTP.use = staticmethod(use)
    yield FakeSMTP
    FakeSMTP.instances.clear()
