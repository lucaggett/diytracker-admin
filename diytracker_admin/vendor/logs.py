"""Vendored from diytracker/services/analytics.py — the log-reading helpers.

This is the whole of what the Traffic screen needed from the app: finding the
nginx logs, filtering their lines by date, and skipping the admin dashboard's
own requests. Pure stdlib file and date work — goaccess report generation and
the stats-cache thread stay in the app.

BASE_DIR follows DIYTRACKER_ROOT here rather than this package's own location,
because the logs belong to the deployed app, not to the admin tool.
"""

import gzip
import os
from datetime import datetime, timedelta
from pathlib import Path

from diytracker_admin.paths import ROOT

BASE_DIR = ROOT


def find_log_files() -> list[Path]:
    dev_log = BASE_DIR / "logs" / "nginx_access.log"
    if dev_log.exists():
        return [dev_log]

    prod_dir = Path("/var/log/nginx")
    if prod_dir.exists():
        pattern = os.environ.get("NGINX_LOG_PATTERN", "access.log")
        files = sorted(prod_dir.glob(f"{pattern}*"))
        return [f for f in files if f.is_file()]

    return []


def _date_range(timeframe: str):
    today = datetime.now().date()
    if timeframe == "today":
        return today, today
    if timeframe == "yesterday":
        d = today - timedelta(days=1)
        return d, d
    if timeframe == "7d":
        return today - timedelta(days=6), today
    if timeframe == "30d":
        return today - timedelta(days=29), today
    if timeframe == "3mo":
        return today - timedelta(days=89), today
    return None, None  # all


def _build_valid_dates(start, end) -> set[str] | None:
    if start is None:
        return None
    dates = set()
    d = start
    while d <= end:
        dates.add(d.strftime("%d/%b/%Y"))
        d += timedelta(days=1)
    return dates


def _extract_log_date(line: str) -> str | None:
    try:
        idx = line.index("[")
        return line[idx + 1 : idx + 12]  # DD/Mon/YYYY
    except ValueError:
        return None


def _is_admin_request(line: str) -> bool:
    # Admin dashboard traffic (including its 60s stats polling) must not count
    # as visitors, or the analytics end up measuring their own dashboard.
    try:
        start = line.index('"') + 1
        request = line[start : line.index('"', start)]
    except ValueError:
        return False
    parts = request.split(" ")
    if len(parts) < 2:
        return False
    path = parts[1].split("?", 1)[0]
    return path == "/admin" or path.startswith("/admin/")


def _iter_log_lines(files: list[Path], valid_dates: set[str] | None):
    """Log lines inside the date window, admin requests included."""
    for path in files:
        try:
            opener = (
                gzip.open(path, "rt", errors="replace")  # noqa: SIM115 - closed by the `with` on the next line
                if path.suffix == ".gz"
                else path.open(errors="replace")
            )
            with opener as f:
                for line in f:
                    if valid_dates is None or _extract_log_date(line) in valid_dates:
                        yield line
        except OSError:  # noqa: PERF203 - one unreadable log mustn't stop the rest
            continue


def _iter_filtered_lines(files: list[Path], valid_dates: set[str] | None):
    for line in _iter_log_lines(files, valid_dates):
        if not _is_admin_request(line):
            yield line
