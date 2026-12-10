# diytracker-admin

Terminal admin tool for a deployed [diytracker](https://github.com/lucaggett/diytracker)
instance: users and invites, label management, venue and event deduplication,
traffic analysis, the audit log, database maintenance and log tailing.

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
uv run python db_admin_cli.py user add band@example.com --band-only   # can only edit the band pages granted on /admin/bands
uv run python db_admin_cli.py user admin alice@example.com --grant   # or --revoke
uv run python db_admin_cli.py user submit band@example.com --revoke  # make an existing account band-only (or --grant)
uv run python db_admin_cli.py user invite alice@example.com     # resend the invite email
uv run python db_admin_cli.py user delete alice@example.com     # --yes to skip confirmation
```

New users can submit events unless created with `--band-only` (the TUI asks).
A band-only account can log in and edit the band pages an admin grants it on
the site's `/admin/bands`, but can't put events on the calendar or add genres
and tags. Admins and promoters can always submit. In `user list` the SUBMIT
column says `yes` or `band`.

Invites go out in Schwiizerdütsch by default; `--lang gsw|en|fr` picks the
language per invite (the TUI asks).

## What is deliberately not here

Event and venue editing, the flagged-duplicate queue, and genre merging. The
web admin already serves all four — `/edit_event/<id>`, `/edit_venue/<id>`,
`/queue/duplicates`, `/genres` — and a second implementation of the same write
is a second thing to get wrong. Genres are rows linked through `event_genre`
since migration 0004, so a misspelt genre is fixed by merging it there.
The scrape trigger is gone too: scrapes, stats and the suspect report run as
the app's `flask` jobs on systemd timers (`diytracker-job@*.timer`).

Schema changes are the app's too. Its Alembic migrations run on deploy
(`flask db upgrade`); this tool only checks that the database has caught up
with its copy of the models, and refuses to open it otherwise.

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
  event_dedup.py         The matching rules behind the event dedup screen. Moved out
                         of the app's services/ rather than vendored — nothing on
                         the website imported it.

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
