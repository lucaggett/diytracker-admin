"""Vendored from diytracker/services/labels.py — unique_slug() only."""

from diytracker_admin.vendor.models import Label
from diytracker_admin.vendor.seo import slugify


def unique_slug(name, exclude_id=None):
    """Slug for *name* that is unique among labels, suffixing -2/-3/... on
    collision. `exclude_id` skips the label being renamed.
    """
    base = slugify(name) or "label"
    slug = base
    counter = 2
    while True:
        query = Label.query.filter_by(slug=slug)
        if exclude_id is not None:
            query = query.filter(Label.id != exclude_id)
        if query.first() is None:
            return slug
        slug = f"{base}-{counter}"
        counter += 1
