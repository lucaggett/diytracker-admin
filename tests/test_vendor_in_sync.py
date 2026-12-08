"""Guard against the vendored copies drifting from the app.

Vendoring is what frees this tool from importing diytracker; the bill is a
copy that can go stale, and the app's Alembic migrations only cover the app's
own models. Two things pay that bill: core.check_vendored_schema() refuses to open a database whose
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
    relationship cascades (Event.genre_links delete-orphan) and the
    onupdate=utcnow audit columns are behaviour, not schema, and a hand-edited copy would keep
    passing the schema check while writing subtly different rows.
    """
    from diytracker_admin.vendor import models as vendored

    app_source = (APP_PACKAGE / "models.py").read_text()
    ours = (
        open(vendored.__file__)
        .read()
        .replace(
            "from diytracker_admin.vendor.utils import ALLOWED_VENUE_CANTONS",
            "from diytracker.utils import ALLOWED_VENUE_CANTONS",
        )
    )
    assert ours == app_source, (
        "diytracker_admin/vendor/models.py has drifted from the app's "
        "diytracker/models.py. Re-copy it (only the ALLOWED_VENUE_CANTONS import "
        "may differ) rather than reconciling by hand."
    )
