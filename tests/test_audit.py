"""The ActionLog audit trail as this tool writes and reads it.

The web side of the trail (queue approve/reject, admin event edits, promoter
label claims) is tested in the app repo, which owns those routes. What is
covered here is the half the tool is responsible for: rows written with
actor="tui", and the reader behind the Audit log screen.
"""

from diytracker_admin import audit, labels as admin_labels
from diytracker_admin.vendor.models import ActionLog


class TestLabelAudit:
    def test_tui_label_delete_logs(self, app, make_user, make_label):
        label = make_label(make_user(email="promo@example.com", is_promoter=True))
        label_id = label.id
        admin_labels.delete_label(label_id)
        row = ActionLog.query.filter_by(action="label.delete").one()
        assert row.actor == "tui"
        assert row.actor_id is None
        assert row.target_id == label_id


class TestAuditReader:
    def test_list_actions_filters_and_orders(self, app, make_user, make_label):
        promoter = make_user(email="promo@example.com", is_promoter=True)
        make_label(promoter, name="First")
        admin_labels.create_label("Second", promoter.email)
        admin_labels.create_label("Third", promoter.email)
        rows = audit.list_actions()
        assert [r.action for r in rows[:2]] == ["label.create", "label.create"]
        assert rows[0].id > rows[1].id  # newest first
        assert audit.list_actions(action="label.create")
        assert audit.list_actions(action="label.") == audit.list_actions(
            action="label.create"
        )
        assert audit.list_actions(action="queue.approve") == []
