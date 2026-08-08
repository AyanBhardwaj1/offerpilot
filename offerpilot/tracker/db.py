from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterator

from offerpilot.config import database_path
from offerpilot.tracker.stage import validate_transition


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS companies (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS applications (
  id INTEGER PRIMARY KEY,
  company_id INTEGER NOT NULL REFERENCES companies(id),
  role TEXT NOT NULL,
  stage TEXT NOT NULL,
  channel TEXT NOT NULL DEFAULT 'cold',
  applied_at TEXT,
  last_activity_at TEXT NOT NULL,
  last_response_at TEXT,
  offer_deadline TEXT,
  oa_deadline TEXT,
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(company_id, role)
);
CREATE TABLE IF NOT EXISTS stage_events (
  id INTEGER PRIMARY KEY,
  application_id INTEGER NOT NULL REFERENCES applications(id),
  from_stage TEXT,
  to_stage TEXT NOT NULL,
  occurred_at TEXT NOT NULL,
  reason TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS interviews (
  id INTEGER PRIMARY KEY,
  application_id INTEGER NOT NULL REFERENCES applications(id),
  kind TEXT NOT NULL,
  scheduled_at TEXT NOT NULL,
  completed_at TEXT,
  outcome TEXT NOT NULL DEFAULT '',
  UNIQUE(application_id, kind, scheduled_at)
);
CREATE TABLE IF NOT EXISTS contacts (
  id INTEGER PRIMARY KEY,
  application_id INTEGER REFERENCES applications(id),
  name TEXT NOT NULL,
  relationship TEXT NOT NULL DEFAULT '',
  email TEXT NOT NULL DEFAULT '',
  last_contacted_at TEXT
);
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY,
  application_id INTEGER REFERENCES applications(id),
  kind TEXT NOT NULL,
  due_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  reason TEXT NOT NULL,
  fingerprint TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS drill_cards (
  card_id TEXT PRIMARY KEY,
  repetitions INTEGER NOT NULL DEFAULT 0,
  interval_days INTEGER NOT NULL DEFAULT 0,
  easiness REAL NOT NULL DEFAULT 2.5,
  due_date TEXT NOT NULL,
  last_reviewed TEXT,
  topic TEXT NOT NULL,
  track TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS drill_reviews (
  id INTEGER PRIMARY KEY,
  card_id TEXT NOT NULL REFERENCES drill_cards(card_id),
  reviewed_at TEXT NOT NULL,
  quality INTEGER NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  session_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS drill_sessions (
  session_id TEXT PRIMARY KEY,
  scheduled_date TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL,
  cards_reviewed INTEGER NOT NULL DEFAULT 0,
  started_at TEXT,
  completed_at TEXT
);
CREATE TABLE IF NOT EXISTS briefs (
  id INTEGER PRIMARY KEY,
  type TEXT NOT NULL,
  company TEXT NOT NULL DEFAULT '',
  role TEXT NOT NULL DEFAULT '',
  generated_at TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  source_file TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_stage_events_app_time ON stage_events(application_id, occurred_at);
CREATE INDEX IF NOT EXISTS idx_tasks_due ON tasks(status, due_at);
CREATE INDEX IF NOT EXISTS idx_drill_due ON drill_cards(due_date);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def normalize_time(value: str | None) -> str:
    if not value:
        return utc_now()
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.replace(microsecond=0).isoformat()


def connect(path: Path | None = None) -> sqlite3.Connection:
    db_path = path or database_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection | None = None) -> Path:
    owns = conn is None
    active = conn or connect()
    active.executescript(SCHEMA)
    application_columns = {row[1] for row in active.execute("PRAGMA table_info(applications)")}
    if "last_response_at" not in application_columns:
        active.execute("ALTER TABLE applications ADD COLUMN last_response_at TEXT")
    active.commit()
    path = Path(active.execute("PRAGMA database_list").fetchone()[2])
    if owns:
        active.close()
    return path


@contextmanager
def session(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = connect(path)
    init_db(conn)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def row_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row else None


def application_view(conn: sqlite3.Connection, app_id: int) -> dict:
    row = conn.execute(
        """SELECT a.*, c.name AS company FROM applications a
           JOIN companies c ON c.id=a.company_id WHERE a.id=?""",
        (app_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"application {app_id} not found")
    result = dict(row)
    result["stage_history"] = [
        dict(item)
        for item in conn.execute(
            "SELECT from_stage, to_stage, occurred_at, reason FROM stage_events WHERE application_id=? ORDER BY occurred_at, id",
            (app_id,),
        )
    ]
    return result


def add_application(
    conn: sqlite3.Connection,
    company: str,
    role: str,
    stage: str = "wishlist",
    channel: str = "cold",
    at: str | None = None,
    notes: str = "",
) -> dict:
    if stage not in {"wishlist", "applied"}:
        raise ValueError("new applications must start at wishlist or applied")
    timestamp = normalize_time(at)
    conn.execute("INSERT OR IGNORE INTO companies(name, created_at) VALUES (?, ?)", (company, timestamp))
    company_id = conn.execute("SELECT id FROM companies WHERE name=?", (company,)).fetchone()[0]
    applied_at = timestamp if stage == "applied" else None
    cursor = conn.execute(
        """INSERT INTO applications(company_id, role, stage, channel, applied_at, last_activity_at, notes, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (company_id, role, stage, channel, applied_at, timestamp, notes, timestamp, timestamp),
    )
    app_id = int(cursor.lastrowid)
    conn.execute(
        "INSERT INTO stage_events(application_id, from_stage, to_stage, occurred_at, reason) VALUES (?, NULL, ?, ?, ?)",
        (app_id, stage, timestamp, "application created"),
    )
    return application_view(conn, app_id)


def move_application(
    conn: sqlite3.Connection, app_id: int, new_stage: str, at: str | None = None, reason: str = ""
) -> dict:
    row = conn.execute("SELECT stage, applied_at FROM applications WHERE id=?", (app_id,)).fetchone()
    if not row:
        raise ValueError(f"application {app_id} not found")
    old_stage = row["stage"]
    validate_transition(old_stage, new_stage)
    timestamp = normalize_time(at)
    applied_at = timestamp if new_stage == "applied" and not row["applied_at"] else row["applied_at"]
    conn.execute(
        "UPDATE applications SET stage=?, applied_at=?, last_activity_at=?, updated_at=? WHERE id=?",
        (new_stage, applied_at, timestamp, timestamp, app_id),
    )
    conn.execute(
        "INSERT INTO stage_events(application_id, from_stage, to_stage, occurred_at, reason) VALUES (?, ?, ?, ?, ?)",
        (app_id, old_stage, new_stage, timestamp, reason),
    )
    return application_view(conn, app_id)


def update_application(conn: sqlite3.Connection, app_id: int, fields: dict, at: str | None = None) -> dict:
    allowed = {"role", "channel", "offer_deadline", "oa_deadline", "notes"}
    clean = {key: value for key, value in fields.items() if key in allowed and value is not None}
    if not clean:
        return application_view(conn, app_id)
    timestamp = normalize_time(at)
    assignments = ", ".join(f"{key}=?" for key in clean)
    cursor = conn.execute(
        f"UPDATE applications SET {assignments}, updated_at=? WHERE id=?",
        (*clean.values(), timestamp, app_id),
    )
    if cursor.rowcount == 0:
        raise ValueError(f"application {app_id} not found")
    return application_view(conn, app_id)


def add_note(conn: sqlite3.Connection, app_id: int, note: str, at: str | None = None) -> dict:
    timestamp = normalize_time(at)
    row = conn.execute("SELECT notes FROM applications WHERE id=?", (app_id,)).fetchone()
    if not row:
        raise ValueError(f"application {app_id} not found")
    combined = (row["notes"] + "\n" + f"[{timestamp}] {note}").strip()
    conn.execute(
        "UPDATE applications SET notes=?, last_activity_at=?, updated_at=? WHERE id=?",
        (combined, timestamp, timestamp, app_id),
    )
    return application_view(conn, app_id)


def list_applications(conn: sqlite3.Connection, stage: str | None = None) -> list[dict]:
    sql = """SELECT a.id, c.name AS company, a.role, a.stage, a.channel, a.applied_at,
                    a.last_activity_at, a.offer_deadline, a.oa_deadline, a.notes
             FROM applications a JOIN companies c ON c.id=a.company_id"""
    params: tuple = ()
    if stage:
        sql += " WHERE a.stage=?"
        params = (stage,)
    sql += " ORDER BY a.updated_at DESC, a.id"
    return [dict(row) for row in conn.execute(sql, params)]


def add_event(
    conn: sqlite3.Connection,
    app_id: int,
    kind: str,
    at: str | None = None,
    scheduled_at: str | None = None,
    detail: str = "",
) -> dict:
    timestamp = normalize_time(at)
    app = application_view(conn, app_id)
    restored = False
    if kind in {"response", "recruiter_reply"}:
        conn.execute(
            "UPDATE applications SET last_activity_at=?, last_response_at=?, updated_at=? WHERE id=?", (timestamp, timestamp, timestamp, app_id)
        )
        if app["stage"] == "ghosted":
            move_application(conn, app_id, "applied", timestamp, "response received; ghosting reversed")
            restored = True
    elif kind == "interview_scheduled":
        if not scheduled_at:
            raise ValueError("interview_scheduled requires --scheduled-at")
        conn.execute(
            "INSERT OR IGNORE INTO interviews(application_id, kind, scheduled_at) VALUES (?, ?, ?)",
            (app_id, detail or "interview", normalize_time(scheduled_at)),
        )
        conn.execute("UPDATE applications SET last_activity_at=?, updated_at=? WHERE id=?", (timestamp, timestamp, app_id))
    elif kind == "interview_completed":
        candidate = conn.execute(
            "SELECT id FROM interviews WHERE application_id=? AND completed_at IS NULL ORDER BY scheduled_at DESC LIMIT 1",
            (app_id,),
        ).fetchone()
        if candidate:
            conn.execute("UPDATE interviews SET completed_at=?, outcome=? WHERE id=?", (timestamp, detail, candidate[0]))
        else:
            conn.execute(
                "INSERT INTO interviews(application_id, kind, scheduled_at, completed_at, outcome) VALUES (?, ?, ?, ?, ?)",
                (app_id, "interview", timestamp, timestamp, detail),
            )
        conn.execute("UPDATE applications SET last_activity_at=?, updated_at=? WHERE id=?", (timestamp, timestamp, app_id))
    elif kind == "follow_up_sent":
        conn.execute("UPDATE applications SET last_activity_at=?, updated_at=? WHERE id=?", (timestamp, timestamp, app_id))
        conn.execute(
            "UPDATE tasks SET status='done' WHERE application_id=? AND kind='application_follow_up' AND status='open'",
            (app_id,),
        )
    else:
        raise ValueError(f"unknown event kind: {kind}")
    return {"application": application_view(conn, app_id), "event": kind, "ghosting_reversed": restored}


def today_iso() -> str:
    return date.today().isoformat()
