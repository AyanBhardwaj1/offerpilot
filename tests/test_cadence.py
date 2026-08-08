from __future__ import annotations

from datetime import datetime

from offerpilot.cadence.rules import evaluate_rules, scan
from offerpilot.tracker.db import add_application, move_application, update_application


def test_pure_cadence_rules_cover_all_action_types():
    as_of = datetime.fromisoformat("2026-08-03T08:00:00-05:00")
    apps = [
        {"id":1,"company":"A","role":"SWE","stage":"applied","applied_at":"2026-07-20T08:00:00-05:00","last_activity_at":"2026-07-20T08:00:00-05:00","offer_deadline":None,"oa_deadline":None},
        {"id":2,"company":"B","role":"SWE","stage":"offer","applied_at":"2026-07-01T08:00:00-05:00","last_activity_at":"2026-08-01T08:00:00-05:00","offer_deadline":"2026-08-05T17:00:00-05:00","oa_deadline":None},
        {"id":3,"company":"C","role":"Trader","stage":"oa","applied_at":"2026-07-28T08:00:00-05:00","last_activity_at":"2026-08-01T08:00:00-05:00","offer_deadline":None,"oa_deadline":"2026-08-04T23:00:00-05:00"},
        {"id":4,"company":"D","role":"SWE","stage":"phone","applied_at":"2026-07-01T08:00:00-05:00","last_activity_at":"2026-08-02T08:00:00-05:00","offer_deadline":None,"oa_deadline":None},
    ]
    interviews = [
        {"id":10,"application_id":4,"scheduled_at":"2026-08-04T08:00:00-05:00","completed_at":None},
        {"id":11,"application_id":4,"scheduled_at":"2026-07-31T08:00:00-05:00","completed_at":"2026-08-01T08:00:00-05:00"},
    ]
    assert {action.kind for action in evaluate_rules(apps, interviews, as_of)} == {
        "application_follow_up", "offer_countdown", "oa_deadline", "prep_brief", "thank_you"
    }


def test_scan_is_idempotent(db):
    app = add_application(db, "Follow Up", "Engineer", "applied", at="2026-07-20T08:00:00Z")
    first = scan(db, "2026-08-03T08:00:00Z")
    second = scan(db, "2026-08-03T08:00:00Z")
    assert first["tasks_created"] == 1
    assert second["tasks_created"] == 0
    assert db.execute("SELECT COUNT(*) FROM tasks WHERE application_id=?", (app["id"],)).fetchone()[0] == 1


def test_offer_and_oa_deadlines_are_queued(db):
    offer = add_application(db, "Offer Co", "Engineer", "applied", at="2026-06-01T00:00:00Z")
    for day, stage in enumerate(("oa", "phone", "onsite", "offer"), 2): move_application(db, offer["id"], stage, f"2026-06-{day:02d}T00:00:00Z")
    update_application(db, offer["id"], {"offer_deadline":"2026-08-06T17:00:00Z"})
    oa = add_application(db, "OA Co", "Trader", "applied", at="2026-07-30T00:00:00Z")
    move_application(db, oa["id"], "oa", "2026-08-01T00:00:00Z")
    update_application(db, oa["id"], {"oa_deadline":"2026-08-04T17:00:00Z"})
    result = scan(db, "2026-08-03T08:00:00Z")
    assert {action["kind"] for action in result["actions"]} == {"offer_countdown", "oa_deadline"}

