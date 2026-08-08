from __future__ import annotations

import pytest

from offerpilot.cadence.rules import scan
from offerpilot.tracker.db import add_application, add_event, add_note, application_view, move_application
from offerpilot.tracker.stage import FORWARD_TRANSITIONS, STAGES, InvalidTransition, can_transition


@pytest.mark.parametrize("old", STAGES)
@pytest.mark.parametrize("new", STAGES)
def test_complete_transition_matrix(old, new):
    expected = new in FORWARD_TRANSITIONS[old]
    if new in {"rejected", "withdrawn"} and old not in {"rejected", "withdrawn"} and old != new:
        expected = True
    assert can_transition(old, new) is expected


def test_every_illegal_transition_is_rejected(db):
    for old in STAGES:
        for new in STAGES:
            if can_transition(old, new):
                continue
            db.execute("DELETE FROM stage_events")
            db.execute("DELETE FROM applications")
            db.execute("DELETE FROM companies")
            app = add_application(db, f"Company-{old}-{new}", "Engineer", "wishlist", at="2026-01-01T00:00:00Z")
            db.execute("UPDATE applications SET stage=? WHERE id=?", (old, app["id"]))
            with pytest.raises(InvalidTransition):
                move_application(db, app["id"], new, "2026-01-02T00:00:00Z")


def test_forward_path_is_audited(db):
    app = add_application(db, "Acme", "Engineer", "wishlist", at="2026-01-01T00:00:00Z")
    for day, stage in enumerate(("applied", "oa", "phone", "onsite", "offer"), 2):
        move_application(db, app["id"], stage, f"2026-01-{day:02d}T00:00:00Z", stage)
    result = application_view(db, app["id"])
    assert result["stage"] == "offer"
    assert [event["to_stage"] for event in result["stage_history"]] == ["wishlist", "applied", "oa", "phone", "onsite", "offer"]


def test_ghosting_auto_flag_and_response_reversal(db):
    app = add_application(db, "Quiet Co", "Engineer", "applied", at="2026-01-01T09:00:00Z")
    result = scan(db, "2026-01-22T09:00:01Z")
    assert result["ghosted_application_ids"] == [app["id"]]
    assert application_view(db, app["id"])["stage"] == "ghosted"
    response = add_event(db, app["id"], "response", "2026-01-23T10:00:00Z")
    assert response["ghosting_reversed"] is True
    assert response["application"]["stage"] == "applied"
    assert response["application"]["stage_history"][-1]["reason"] == "response received; ghosting reversed"


def test_private_note_does_not_count_as_company_response(db):
    app = add_application(db, "Still Quiet", "Engineer", "applied", at="2026-01-01T09:00:00Z")
    add_note(db, app["id"], "Reviewed the role again", "2026-01-10T09:00:00Z")
    scan(db, "2026-01-22T09:00:01Z")
    assert application_view(db, app["id"])["stage"] == "ghosted"
