#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from offerpilot.bank.loader import cards_by_id
from offerpilot.cli import validate_brief
from offerpilot.config import database_path
from offerpilot.srs.sm2 import ReviewState, next_due, review
from offerpilot.tracker.db import add_application, init_db, move_application, session, update_application


AS_OF = datetime.fromisoformat("2026-08-03T07:00:00-05:00")

APPLICATIONS = [
    ("Google", "Software Engineer, University Graduate", "referral", "2026-05-05", ["oa", "phone", "onsite", "offer"]),
    ("Jane Street", "Quantitative Trader Intern", "recruiter", "2026-05-08", ["oa", "phone", "onsite", "offer"]),
    ("Meta", "Software Engineer, University Graduate", "cold", "2026-05-12", ["oa", "phone", "onsite", "rejected"]),
    ("Amazon", "Software Development Engineer I", "referral", "2026-05-18", ["oa", "phone", "rejected"]),
    ("Apple", "Software Engineer, Early Career", "cold", "2026-05-23", ["rejected"]),
    ("Netflix", "Software Engineer", "cold", "2026-05-28", []),
    ("Citadel", "Quantitative Researcher Intern", "recruiter", "2026-06-02", ["oa", "phone", "onsite", "rejected"]),
    ("Two Sigma", "Quantitative Research Intern", "referral", "2026-06-05", ["oa", "rejected"]),
    ("Hudson River Trading", "Algorithm Developer Intern", "cold", "2026-06-09", ["oa", "phone", "onsite"]),
    ("Databricks", "Software Engineer, New Grad", "referral", "2026-06-13", ["phone", "onsite"]),
    ("Stripe", "Software Engineer, New Grad", "cold", "2026-06-18", ["phone"]),
    ("Cloudflare", "Software Engineer", "cold", "2026-06-22", ["rejected"]),
    ("Roblox", "Software Engineer, New Grad", "referral", "2026-06-27", ["oa", "phone", "rejected"]),
    ("OpenAI", "Software Engineer", "cold", "2026-07-01", ["rejected"]),
    ("Anthropic", "Software Engineer", "cold", "2026-07-03", []),
    ("DRW", "Quantitative Trading Analyst", "recruiter", "2026-07-06", ["oa", "phone"]),
    ("IMC", "Graduate Trader", "cold", "2026-07-09", ["oa", "rejected"]),
    ("Optiver", "Quantitative Trader Intern", "referral", "2026-07-12", ["oa"]),
    ("Ramp", "Software Engineer, New Grad", "cold", "2026-07-15", ["phone"]),
    ("Figma", "Software Engineer", "referral", "2026-07-18", ["phone", "onsite"]),
    ("Snowflake", "Software Engineer, New Grad", "cold", "2026-07-21", []),
    ("Palantir", "Forward Deployed Software Engineer", "referral", "2026-07-24", ["phone"]),
    ("Akuna Capital", "Junior Quantitative Trader", "cold", "2026-07-27", ["oa"]),
    ("Vercel", "Software Engineer", "cold", "2026-07-30", []),
    ("Linear", "Software Engineer", "referral", "2026-08-01", []),
]


def timestamp(day: date, hour: int = 14) -> str:
    return f"{day.isoformat()}T{hour:02d}:00:00-05:00"


def rebuild_database() -> None:
    db = database_path()
    db.parent.mkdir(parents=True, exist_ok=True)
    if db.exists():
        db.unlink()
    init_db()
    with session() as conn:
        app_ids: dict[str, int] = {}
        for company, role, channel, start_text, path in APPLICATIONS:
            start = date.fromisoformat(start_text)
            app = add_application(conn, company, role, "applied", channel, timestamp(start), "Demo fixture record")
            app_id = int(app["id"]); app_ids[company] = app_id
            for offset, stage in enumerate(path, 1):
                when = start + timedelta(days=offset * 7)
                move_application(conn, app_id, stage, timestamp(when), f"demo {stage} event")

        update_application(conn, app_ids["Google"], {"offer_deadline": "2026-08-07T17:00:00-05:00"}, timestamp(date(2026, 7, 30)))
        update_application(conn, app_ids["Jane Street"], {"offer_deadline": "2026-08-05T17:00:00-05:00"}, timestamp(date(2026, 7, 31)))
        update_application(conn, app_ids["Optiver"], {"oa_deadline": "2026-08-05T23:59:00-05:00"}, timestamp(date(2026, 7, 26)))
        update_application(conn, app_ids["Akuna Capital"], {"oa_deadline": "2026-08-08T23:59:00-05:00"}, timestamp(date(2026, 8, 1)))

        conn.execute("INSERT INTO interviews(application_id, kind, scheduled_at) VALUES (?, ?, ?)", (app_ids["Figma"], "onsite", "2026-08-04T10:00:00-05:00"))
        conn.execute("INSERT INTO interviews(application_id, kind, scheduled_at) VALUES (?, ?, ?)", (app_ids["DRW"], "technical", "2026-08-06T13:00:00-05:00"))
        conn.execute("INSERT INTO interviews(application_id, kind, scheduled_at, completed_at) VALUES (?, ?, ?, ?)", (app_ids["Stripe"], "technical", "2026-07-31T11:00:00-05:00", "2026-07-31T12:00:00-05:00"))
        conn.execute("INSERT INTO contacts(application_id, name, relationship, email, last_contacted_at) VALUES (?, ?, ?, ?, ?)", (app_ids["Google"], "Demo Alum", "referrer", "demo@example.invalid", "2026-05-04T15:00:00-05:00"))

        seed_drills(conn)
        seed_briefs(conn)


def seed_drills(conn) -> None:
    all_cards = list(cards_by_id().values())
    cards = []
    for track in ("faang-swe", "quant", "behavioral"):
        cards.extend([card for card in all_cards if card["track"] == track][:12])
    states: dict[str, ReviewState] = {}
    start = date(2026, 5, 11)
    completed_index = 0
    for offset in range(0, 84, 2):
        day = start + timedelta(days=offset)
        if day > AS_OF.date(): break
        session_id = f"demo-session-{day.isoformat()}"
        missed = offset in {8, 22, 38, 52, 68, 78}
        status = "missed" if missed else "completed"
        reviewed = 0 if missed else 3
        conn.execute(
            "INSERT INTO drill_sessions(session_id, scheduled_date, status, cards_reviewed, started_at, completed_at) VALUES (?, ?, ?, ?, ?, ?)",
            (session_id, day.isoformat(), status, reviewed, timestamp(day, 18) if not missed else None, timestamp(day, 18) if not missed else None),
        )
        if missed: continue
        for _ in range(3):
            card = cards[completed_index % len(cards)]; completed_index += 1
            previous = states.get(card["id"], ReviewState())
            progress = min(5, 2 + completed_index // 30)
            quality = [progress, min(5, progress + 1), max(2, progress - 1)][completed_index % 3]
            updated = review(previous, quality); states[card["id"]] = updated
            due = next_due(day, updated).isoformat()
            conn.execute(
                """INSERT INTO drill_cards(card_id,repetitions,interval_days,easiness,due_date,last_reviewed,topic,track)
                   VALUES (?,?,?,?,?,?,?,?)
                   ON CONFLICT(card_id) DO UPDATE SET repetitions=excluded.repetitions,interval_days=excluded.interval_days,
                     easiness=excluded.easiness,due_date=excluded.due_date,last_reviewed=excluded.last_reviewed""",
                (card["id"], updated.repetitions, updated.interval_days, updated.easiness, due, timestamp(day, 18), card["topic"], card["track"]),
            )
            conn.execute(
                "INSERT INTO drill_reviews(card_id,reviewed_at,quality,note,session_id) VALUES (?,?,?,?,?)",
                (card["id"], timestamp(day, 18), quality, "Scripted demo review with imperfect but improving grades", session_id),
            )


def seed_briefs(conn) -> None:
    sources = [
        ("company_brief", ROOT / "data/demo/briefs/google_swe.json"),
        ("company_brief", ROOT / "data/demo/briefs/jane_street_quant.json"),
        ("mock_report", ROOT / "data/demo/mock_reports/faang_mock.json"),
        ("mock_report", ROOT / "data/demo/mock_reports/quant_mock.json"),
    ]
    for kind, path in sources:
        payload = validate_brief(kind, str(path))
        conn.execute(
            "INSERT INTO briefs(type,company,role,generated_at,payload_json,source_file) VALUES (?,?,?,?,?,?)",
            (kind, payload.get("company", ""), payload.get("role", ""), payload["generated_at"], json.dumps(payload, sort_keys=True), str(path)),
        )


def main() -> None:
    expected = (ROOT / "data" / "demo").resolve()
    if database_path().parent != expected:
        raise SystemExit("OFFERPILOT_HOME must resolve to data/demo for demo seeding")
    rebuild_database()
    with session() as conn:
        counts = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in ("applications", "stage_events", "drill_sessions", "drill_reviews", "briefs")}
    print("Seeded deterministic demo:", json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
