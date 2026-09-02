"""diytracker admin tooling.

Logic modules here never print, prompt, or sys.exit: they raise AdminError on
user-facing failures and return plain dataclasses (never live ORM objects), so
the CLI and the TUI can render results however they like. Callers provide the
app context from core.load_app().

Everything operates on a deployed diytracker checkout named by DIYTRACKER_ROOT
(see paths.py). The models this reads and writes through are vendored copies —
see vendor/__init__.py for what that costs and how drift is caught.
"""
