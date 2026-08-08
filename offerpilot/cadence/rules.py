from __future__ import annotations

import sqlite3
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone

from offerpilot.tracker.db import move_application, normalize_time


def parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


@dataclass(frozen=True)
class DueAction:
    application_id: int
    company: str
    role: str
    kind: str
    due_at: str
    reason: str
    fingerprint: str

    def to_dict(self) -> dict:
        return asdict(self)


def evaluate_rules(applications: list[dict], interviews: list[dict], as_of: datetime) -> list[DueAction]:
    actions: list[DueAction] = []
    for app in applications:
        app_id = int(app["id"])
        company = app["company"]
        role = app["role"]
        if app["stage"] == "applied" and app.get("applied_at"):
            applied = parse_time(app["applied_at"])
            due = applied + timedelta(days=7)
            if due <= as_of and not app.get("last_response_at"):
                actions.append(DueAction(app_id, company, role, "application_follow_up", due.isoformat(),
                    "Applied 7+ days ago with no response; send one polite follow-up.", f"followup:{app_id}:{due.date()}"))
        if app["stage"] == "offer" and app.get("offer_deadline"):
            deadline = parse_time(app["offer_deadline"])
            if as_of <= deadline:
                days = max(0, (deadline.date() - as_of.date()).days)
                actions.append(DueAction(app_id, company, role, "offer_countdown", as_of.isoformat(),
                    f"Offer decision is due in {days} day{'s' if days != 1 else ''} ({deadline.date()}).", f"offer:{app_id}:{as_of.date()}"))
        if app["stage"] == "oa" and app.get("oa_deadline"):
            deadline = parse_time(app["oa_deadline"])
            if as_of <= deadline:
                days = max(0, (deadline.date() - as_of.date()).days)
                actions.append(DueAction(app_id, company, role, "oa_deadline", as_of.isoformat(),
                    f"Online assessment deadline is in {days} day{'s' if days != 1 else ''} ({deadline.date()}).", f"oa:{app_id}:{as_of.date()}"))
    app_index = {int(app["id"]): app for app in applications}
    for interview in interviews:
        app = app_index[int(interview["application_id"])]
        if interview.get("completed_at"):
            due = parse_time(interview["completed_at"]) + timedelta(days=1)
            if due <= as_of:
                actions.append(DueAction(int(app["id"]), app["company"], app["role"], "thank_you", due.isoformat(),
                    "Interview completed 1+ day ago; send a concise thank-you note.", f"thanks:{interview['id']}"))
        else:
            scheduled = parse_time(interview["scheduled_at"])
            if as_of <= scheduled <= as_of + timedelta(hours=48):
                actions.append(DueAction(int(app["id"]), app["company"], app["role"], "prep_brief", as_of.isoformat(),
                    f"Interview is within 48 hours ({scheduled.isoformat()}); run /brief.", f"brief:{interview['id']}"))
    return sorted(actions, key=lambda action: (action.due_at, action.company, action.kind))


def scan(conn: sqlite3.Connection, as_of_value: str | None = None, ghost_days: int = 21) -> dict:
    as_of = parse_time(normalize_time(as_of_value))
    ghosted: list[int] = []
    candidates = conn.execute(
        "SELECT id, applied_at, last_response_at FROM applications WHERE stage='applied' AND applied_at IS NOT NULL"
    ).fetchall()
    for row in candidates:
        applied = parse_time(row["applied_at"])
        if as_of >= applied + timedelta(days=ghost_days) and not row["last_response_at"]:
            move_application(conn, row["id"], "ghosted", as_of.isoformat(), f"{ghost_days} days of silence")
            ghosted.append(int(row["id"]))

    previous = (as_of.date() - timedelta(days=1)).isoformat()
    conn.execute(
        "UPDATE drill_sessions SET status='missed' WHERE scheduled_date<=? AND status IN ('scheduled', 'started')",
        (previous,),
    )
    applications = [dict(row) for row in conn.execute(
        """SELECT a.*, c.name AS company FROM applications a JOIN companies c ON c.id=a.company_id"""
    )]
    interviews = [dict(row) for row in conn.execute("SELECT * FROM interviews")]
    actions = evaluate_rules(applications, interviews, as_of)
    created = 0
    for action in actions:
        cursor = conn.execute(
            """INSERT OR IGNORE INTO tasks(application_id, kind, due_at, reason, fingerprint, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (action.application_id, action.kind, action.due_at, action.reason, action.fingerprint, as_of.isoformat()),
        )
        created += cursor.rowcount
    return {"as_of": as_of.isoformat(), "ghosted_application_ids": ghosted, "actions": [item.to_dict() for item in actions], "tasks_created": created}


def due_tasks(conn: sqlite3.Connection, as_of_value: str | None = None) -> list[dict]:
    as_of = parse_time(normalize_time(as_of_value))
    rows = [dict(row) for row in conn.execute(
        """SELECT t.*, c.name AS company, a.role FROM tasks t
           LEFT JOIN applications a ON a.id=t.application_id
           LEFT JOIN companies c ON c.id=a.company_id
           WHERE t.status='open' ORDER BY t.id"""
    )]
    return sorted((row for row in rows if parse_time(row["due_at"]) <= as_of), key=lambda row: (parse_time(row["due_at"]), row["id"]))
