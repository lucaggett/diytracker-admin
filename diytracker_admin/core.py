"""Shared plumbing: opening the app's database, schema pre-flight, formatters.

This replaces the old admin/core.py `load_app()`, which called the app's
`create_app()` — building Compress, CSRF, flask-caching, flask-limiter, the
abuse guard, the scrape detector, Babel, security headers and all six
blueprints — purely to end up with a bound `db.session`. Binding the vendored
models to a bare Flask object gets the same session in ten lines and leaves
this tool with no dependency on the application.
"""

import sys
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask

# Re-exported: the moved logic modules import these from core, as they always have.
from diytracker_admin.paths import (  # noqa: F401
    ACCESS_LOG,
    DB_PATH,
    ENV_FILE,
    ERROR_LOG,
    ROOT,
    ROOT as PROJECT_ROOT,
)


# What to do when the live database is behind the models: the app owns the
# schema, and its migrations are applied from its own checkout.
MIGRATE_HINT = (
    "Migrate the database from the app checkout first — deploy.sh does this: "
    "`uv run flask --app diytracker.app:create_app db upgrade`."
)


class AdminError(Exception):
    """A user-facing failure (unknown user, schema drift, missing file).

    The CLI turns this into sys.exit(str(exc)); the TUI shows it as an
    error notification. Logic modules raise it instead of exiting.
    """


def load_app(db_path=None):
    """Bind the vendored models to the app's database. Returns (app, db, Submitter).

    Deliberately does NOT call db.create_all(): this tool attaches to a
    database the app owns, and silently creating an empty one on a mistyped
    DIYTRACKER_ROOT would look like "all your data is gone".
    """
    from diytracker_admin.vendor.models import Submitter, db

    if ENV_FILE.exists():
        load_dotenv(ENV_FILE)

    path = Path(db_path) if db_path is not None else DB_PATH
    if db_path is None and not path.exists():
        raise AdminError(
            f"No database at {path}.\n"
            f"DIYTRACKER_ROOT is {ROOT} — point it at the diytracker checkout, "
            "e.g. DIYTRACKER_ROOT=/srv/diytracker."
        )

    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{path}"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)
    return app, db, Submitter


def missing_columns(db, models):
    """Model columns absent from the live schema (DB behind the code)."""
    from sqlalchemy import inspect

    inspector = inspect(db.engine)
    existing = set(inspector.get_table_names())
    missing = []
    for model in models:
        table = model.__tablename__
        if table not in existing:
            missing.append(f"{table} (table missing)")
            continue
        actual = {column["name"] for column in inspector.get_columns(table)}
        missing.extend(
            f"{table}.{column.name}"
            for column in model.__table__.columns
            if column.name not in actual
        )
    return missing


def require_schema(db, models, hint):
    """Raise AdminError if the live schema is behind the given models."""
    missing = missing_columns(db, models)
    if missing:
        raise AdminError(
            "Database schema is behind the models; missing column(s): "
            + ", ".join(missing)
            + f"\n{hint}"
        )


def all_models(db):
    """Every mapped model in the vendored models module."""
    return [mapper.class_ for mapper in db.Model.registry.mappers]


def check_vendored_schema(app, db):
    """Fail fast when the vendored models no longer match the live database.

    Vendoring buys independence from the app at the cost of a copy that can go
    stale, and the app's Alembic migrations can't see this copy. Running the check once
    at startup turns "a write blows up halfway through a merge" into "the tool
    refuses to open", which is the difference between confusing and safe.
    """
    with app.app_context():
        require_schema(
            db,
            all_models(db),
            "The vendored models are ahead of this database. " + MIGRATE_HINT,
        )


def fmt_size(n_bytes):
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n_bytes < 1024 or unit == "GiB":
            return f"{n_bytes:.1f} {unit}" if unit != "B" else f"{n_bytes} B"
        n_bytes /= 1024


def die(message):
    sys.exit(message)
