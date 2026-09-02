"""Guard against the vendored copies drifting from the app.

Vendoring is what frees this tool from importing diytracker; the bill is a
copy that can go stale, and the project has no Alembic to catch it. Two things
pay that bill: core.check_vendored_schema() refuses to open a database whose
schema is behind these models, and this file compares the copies themselves
against the app's checkout.

It skips when DIYTRACKER_ROOT does not point at a source tree, so standalone
CI stays green — it is a local and on-server guard, not a packaging
requirement.
"""

import pytest

from diytracker_admin.paths import ROOT

APP_PACKAGE = ROOT / "diytracker"

pytestmark = pytest.mark.skipif(
    not (APP_PACKAGE / "models.py").is_file(),
    reason=f"no diytracker checkout at {ROOT}; set DIYTRACKER_ROOT to run the sync check",
)


def test_models_are_a_verbatim_copy():
    """models.py must match line for line, bar the one repointed import.

    It is copied rather than sliced precisely so this check can be exact: the
    before_insert hook deriving Event.parent_genres and the onupdate=utcnow
    audit columns are behaviour, not schema, and a hand-edited copy would keep
    passing the schema check while writing subtly different rows.
    """
    from diytracker_admin.vendor import models as vendored

    app_source = (APP_PACKAGE / "models.py").read_text()
    ours = (
        open(vendored.__file__)
        .read()
        .replace(
            "from diytracker_admin.vendor.utils import parent_genres as _compute_parent_genres",
            "from diytracker.utils import parent_genres as _compute_parent_genres",
        )
    )
    assert ours == app_source, (
        "diytracker_admin/vendor/models.py has drifted from the app's "
        "diytracker/models.py. Re-copy it (only the parent_genres import may "
        "differ) rather than reconciling by hand."
    )


@pytest.mark.parametrize(
    "ours, theirs",
    [
        ("event_dedup", "services/event_dedup.py"),
        ("genre_dedup", "services/genre_dedup.py"),
    ],
)
def test_wholesale_copies_match_apart_from_imports(ours, theirs):
    """These two services are admin-only, so they were taken whole."""
    import importlib

    module = importlib.import_module(f"diytracker_admin.vendor.{ours}")
    mine = open(module.__file__).read()
    mine = mine.replace("diytracker_admin.vendor.models", "diytracker.models")
    mine = mine.replace("diytracker_admin.vendor.venue", "diytracker.services.venue")
    assert mine == (APP_PACKAGE / theirs).read_text()
