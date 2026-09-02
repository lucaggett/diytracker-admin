"""Page-cache invalidation, without flask-caching.

The app's bust_cache() is `Cache.clear()` over a FileSystemCache whose
CACHE_DIR is `instance/cache/` — deleting those files is the whole operation,
and the old Ops screen already deleted and counted them directly alongside the
call. Doing it as a plain unlink drops flask-caching from this tool entirely.

Every write path that changes what a public page renders must call this, or
visitors keep seeing the pre-merge page for up to an hour.
"""

from diytracker_admin.paths import CACHE_DIR


def bust_cache():
    """Empty the per-locale page cache. Returns the number of files removed."""
    if not CACHE_DIR.is_dir():
        return 0
    removed = 0
    for path in CACHE_DIR.glob("*"):
        if path.is_file():
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
    return removed
