"""Code copied from the diytracker app, kept here so this tool has no import
dependency on it.

The contract, in order of importance:

1. **models.py is copied verbatim.** Exactly one line differs — the
   `ALLOWED_VENUE_CANTONS` import, repointed at `vendor/utils.py`. Never
   "improve" it here. `tests/test_vendor_in_sync.py` diffs it against the
   app's copy when `DIYTRACKER_ROOT` points at a checkout, and
   `core.require_schema()` checks the live database against these models
   when the tool opens it, so drift surfaces on launch rather than mid-write.

   One app import is deliberately left alone: the lazy
   `genre_catalog.parents_of` inside `Event.parent_genre_names`. It runs only
   when that property is read, and nothing here reads it — the taxonomy
   lookup lives behind the app's page cache. Use `Event.genre_names`.

2. **Every other module is a named slice**, and its docstring says which
   functions were taken and why the rest was left behind. Slices exist because
   the originals reach into request state or the ingest pipeline; taking the
   whole file would drag the app back in.

3. **Fixes belong upstream first.** Change the app, then re-copy. A fix applied
   only here is invisible to the site that actually serves the data.
"""
