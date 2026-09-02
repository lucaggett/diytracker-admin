# diytracker-admin

Terminal admin tool for a deployed [diytracker](https://github.com/lucaggett/diytracker)
instance: users and invites, label management, venue/event/genre deduplication,
traffic analysis, the audit log, database maintenance and log tailing.

It used to live inside the app repo as `diytracker/admin/`, where roughly a
third of the application package was tooling that the website never imported.

## What it talks to

The app's SQLite database and its nginx access logs. Nothing else — this repo
does not import `diytracker`, and does not need it installed.

That is possible because the tool never actually needed the *application*. The
old `load_app()` called the app factory, which built Compress, CSRF, ProxyFix,
flask-caching, flask-limiter, the abuse guard, the scrape detector, Babel,
security headers and all six blueprints, in order to end up with a bound
`db.session`. Here that is ten lines in `diytracker_admin/core.py`.

What it does need is the ORM model definitions, because raw SQL would silently
skip three behaviours: the `before_insert`/`before_update` hook that derives
`Event.parent_genres`, `onupdate=utcnow` on the audit columns, and the foreign
key cascades. So `models.py` is **vendored** — copied verbatim into
`diytracker_admin/vendor/`. See [`vendor/__init__.py`](diytracker_admin/vendor/__init__.py)
for the rules that keeps honest.

## Setup

```bash
git clone <this-repo> diytracker-admin
cd diytracker-admin
uv sync
```

Point `DIYTRACKER_ROOT` at the app checkout. It defaults to a sibling
`../diytracker`, which is the layout on the server:

```
/srv/
  diytracker/          the app: instance/events.db, logs/, .env
  diytracker-admin/    this repo
```

`.env` is read from the app checkout, so invite emails use the same SMTP
credentials the site does. Nothing here is configured separately.

## Running it

```bash
uv run python db_admin_cli.py                # interactive TUI
uv run python db_admin_cli.py logs -f        # tail the access log (--error for the error log)
uv run python db_admin_cli.py user list
uv run python db_admin_cli.py db backup
```

Inside the TUI, `/` filters the list on every table screen and `escape` goes
back. The **Traffic** screen cycles six views with `v` — per-IP classification,
scraping offenders, origin hosts (rDNS domain and /24), device mix of the human
share, event views, and 5xx paths — over a window of 7, 30 or 90 days (`t`).

### Managing users

There is no signup on the site, so this is the only way to create an account:

```bash
uv run python db_admin_cli.py user add alice@example.com        # creates + emails an invite (--no-email to print the link)
uv run python db_admin_cli.py user passwd alice@example.com     # prompts for a password
uv run python db_admin_cli.py user admin alice@example.com --grant   # or --revoke
uv run python db_admin_cli.py user invite alice@example.com     # resend the invite email
uv run python db_admin_cli.py user delete alice@example.com     # --yes to skip confirmation
```

Invites go out in Schwiizerdütsch by default; `--lang gsw|en|fr` picks the
language per invite (the TUI asks).

## What is deliberately not here

Event and venue editing, and the flagged-duplicate queue. The web admin already
serves all three — `/edit_event/<id>`, `/edit_venue/<id>`, `/queue/duplicates` —
and a second implementation of the same write is a second thing to get wrong.
The scrape trigger is gone too; the site's own scheduler owns it.

## Layout

```
db_admin_cli.py          Entrypoint: no arguments for the TUI, subcommands for scripting.

diytracker_admin/
  core.py                Opening the app's database, schema pre-flight, AdminError.
  paths.py               Everything anchored to DIYTRACKER_ROOT.
  cache.py               Page-cache invalidation as a plain file delete.

  users.py invites.py    The logic layer: plain functions that raise AdminError and
  labels.py audit.py     return dataclasses, never live ORM objects, so the CLI and
  venues.py events.py    the TUI can render them however they like. Callers provide
  traffic.py stats.py    the app context.
  rdns.py db_tools.py
  event_dedup.py         The matching rules behind the dedup screens. Moved out of the
  genre_dedup.py         app's services/ rather than vendored — nothing on the website
                         imported them.

  tui/                   Textual screens, one per menu entry. No logic lives here.

  vendor/                Copied from the app. models.py verbatim; everything else a
                         named slice. Read vendor/__init__.py before touching it.
```

## Tests

```bash
uv run pytest
uv run ruff check . && uv run ruff format .
```

`tests/test_vendor_in_sync.py` diffs the vendored copies against the app's
checkout, and skips when `DIYTRACKER_ROOT` does not point at a source tree —
so CI stays green standalone while local runs and the server catch drift.
The other half of that guard is `core.check_vendored_schema()`, which refuses
to open a database whose schema is behind the vendored models.
