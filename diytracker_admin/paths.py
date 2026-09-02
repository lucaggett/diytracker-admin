"""Where the deployed app lives.

The admin tool operates on another checkout's data — its database, its logs,
its page cache — so every path is anchored to DIYTRACKER_ROOT rather than to
this package's own location (which is what diytracker/paths.py does with
`parents[1]`). Default is a sibling checkout, matching the server layout.
"""

import os
from pathlib import Path

ROOT = Path(
    os.environ.get(
        "DIYTRACKER_ROOT", Path(__file__).resolve().parents[2] / "diytracker"
    )
).resolve()

INSTANCE_DIR = ROOT / "instance"
CACHE_DIR = INSTANCE_DIR / "cache"
DB_PATH = INSTANCE_DIR / "events.db"
LOGS_DIR = ROOT / "logs"
ENV_FILE = ROOT / ".env"

ACCESS_LOG = LOGS_DIR / "access_log_diytracker"
ERROR_LOG = LOGS_DIR / "error_log_diytracker"
