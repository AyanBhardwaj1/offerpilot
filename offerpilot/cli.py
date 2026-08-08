from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import jsonschema

from offerpilot.analytics.funnel import build_funnel
from offerpilot.bank.loader import cards_by_id, validate_cards
from offerpilot.cadence.rules import due_tasks, scan
from offerpilot.config import ghost_days, schema_path, weekly_goal
from offerpilot.report.render import (
    assert_valid_html,
    dashboard_data,
    parse_as_of,
    pulse_data,
    render_dashboard_html,
    render_funnel_markdown,
    render_pulse_markdown,
    write_output,
)
from offerpilot.srs.sm2 import ReviewState, next_due, review
from offerpilot.tracker.db import (
    add_application,
    add_event,
    add_note,
    application_view,
    init_db,
    list_applications,
    move_application,
    normalize_time,
    session,
    update_application,
)


def emit(payload, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return
    if isinstance(payload, str):
        print(payload, end="" if payload.endswith("\n") else "\n")
    elif isinstance(payload, list):
        if not payload:
            print("No records.")
        for item in payload:
            if isinstance(item, dict):
                print(" · ".join(str(item.get(key, "")) for key in ("id", "company", "role", "stage") if key in item))
            else:
                print(item)
    elif isinstance(payload, dict):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
    else:
        print(payload)


def add_json_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m offerpilot", description="Local-first job-hunt operations")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="initialize the local database")
    add_json_flag(init)

    app = commands.add_parser("app", help="manage application records")
    app_commands = app.add_subparsers(dest="action", required=True)
    add = app_commands.add_parser("add")
    add.add_argument("--company", required=True); add.add_argument("--role", required=True)
    add.add_argument("--stage", choices=["wishlist", "applied"], default="wishlist")
    add.add_argument("--channel", choices=["cold", "referral", "recruiter"], default="cold")
    add.add_argument("--at"); add.add_argument("--notes", default=""); add_json_flag(add)
    update = app_commands.add_parser("update"); update.add_argument("id", type=int)
    update.add_argument("--role"); update.add_argument("--channel", choices=["cold", "referral", "recruiter"])
    update.add_argument("--offer-deadline"); update.add_argument("--oa-deadline"); update.add_argument("--notes"); update.add_argument("--at")
    add_json_flag(update)
    move = app_commands.add_parser("move"); move.add_argument("id", type=int); move.add_argument("stage")
    move.add_argument("--at"); move.add_argument("--reason", default=""); add_json_flag(move)
    note = app_commands.add_parser("note"); note.add_argument("id", type=int); note.add_argument("text"); note.add_argument("--at"); add_json_flag(note)
    listing = app_commands.add_parser("list"); listing.add_argument("--stage"); add_json_flag(listing)
    show = app_commands.add_parser("show"); show.add_argument("id", type=int); add_json_flag(show)

    event = commands.add_parser("event", help="record external events or list due actions")
    event_commands = event.add_subparsers(dest="action", required=True)
    event_add = event_commands.add_parser("add"); event_add.add_argument("app_id", type=int)
    event_add.add_argument("kind", choices=["response", "recruiter_reply", "interview_scheduled", "interview_completed", "follow_up_sent"])
    event_add.add_argument("--at"); event_add.add_argument("--scheduled-at"); event_add.add_argument("--detail", default=""); add_json_flag(event_add)
    event_due = event_commands.add_parser("due"); event_due.add_argument("--as-of"); add_json_flag(event_due)

    bank = commands.add_parser("bank", help="validate the committed question bank")
    bank_commands = bank.add_subparsers(dest="action", required=True)
    bank_validate = bank_commands.add_parser("validate"); add_json_flag(bank_validate)

    drill = commands.add_parser("drill", help="run deterministic spaced repetition")
    drill_commands = drill.add_subparsers(dest="action", required=True)
    drill_next = drill_commands.add_parser("next"); drill_next.add_argument("--limit", type=int, default=5)
    drill_next.add_argument("--new-limit", type=int, default=2); drill_next.add_argument("--track", choices=["faang-swe", "quant", "behavioral"])
    drill_next.add_argument("--on-date"); add_json_flag(drill_next)
    drill_record = drill_commands.add_parser("record"); drill_record.add_argument("card_id"); drill_record.add_argument("quality", type=int)
    drill_record.add_argument("--note", default=""); drill_record.add_argument("--reviewed-at"); drill_record.add_argument("--session-id"); add_json_flag(drill_record)
    drill_stats = drill_commands.add_parser("stats"); add_json_flag(drill_stats)
    drill_miss = drill_commands.add_parser("miss"); drill_miss.add_argument("--on-date"); add_json_flag(drill_miss)

    cadence = commands.add_parser("cadence", help="evaluate deterministic follow-up rules")
    cadence_commands = cadence.add_subparsers(dest="action", required=True)
    cadence_scan = cadence_commands.add_parser("scan"); cadence_scan.add_argument("--as-of"); cadence_scan.add_argument("--ghost-days", type=int, default=ghost_days()); add_json_flag(cadence_scan)

    funnel = commands.add_parser("funnel", help="compute event-derived analytics")
    funnel_commands = funnel.add_subparsers(dest="action", required=True)
    funnel_report = funnel_commands.add_parser("report"); funnel_report.add_argument("--as-of"); funnel_report.add_argument("--weekly-goal", type=int, default=weekly_goal()); add_json_flag(funnel_report)

    brief = commands.add_parser("brief", help="validate and store typed agent handoffs")
    brief_commands = brief.add_subparsers(dest="action", required=True)
    for name in ("validate", "save"):
        item = brief_commands.add_parser(name); item.add_argument("--type", required=True, choices=["company_brief", "mock_report"])
        item.add_argument("--file", required=True); add_json_flag(item)

    render = commands.add_parser("render", help="render reports from local data")
    render_commands = render.add_subparsers(dest="action", required=True)
    for name in ("dashboard", "pulse", "funnel"):
        item = render_commands.add_parser(name); item.add_argument("--as-of"); item.add_argument("--output")
        if name in {"dashboard", "funnel"}: item.add_argument("--weekly-goal", type=int, default=weekly_goal())
        add_json_flag(item)
    return parser


def _sync_cards(conn, on_date: str) -> dict[str, dict]:
    cards = cards_by_id()
    for card in cards.values():
        conn.execute(
            """INSERT OR IGNORE INTO drill_cards(card_id, due_date, topic, track) VALUES (?, ?, ?, ?)""",
            (card["id"], on_date, card["topic"], card["track"]),
        )
    return cards


def drill_next(conn, limit: int, new_limit: int, track: str | None, on_date: str | None) -> dict:
    day = on_date or date.today().isoformat()
    cards = _sync_cards(conn, day)
    filters = "due_date<=?" + (" AND track=?" if track else "")
    params = (day, track) if track else (day,)
    learned = [dict(row) for row in conn.execute(
        f"SELECT * FROM drill_cards WHERE {filters} AND repetitions>0 ORDER BY due_date, last_reviewed LIMIT ?", (*params, max(0, limit - new_limit))
    )]
    remaining = limit - len(learned)
    fresh_cap = min(remaining, new_limit if learned else limit)
    fresh = [dict(row) for row in conn.execute(
        f"SELECT * FROM drill_cards WHERE {filters} AND repetitions=0 ORDER BY card_id LIMIT ?", (*params, fresh_cap)
    )]
    selected = learned + fresh
    session_id = f"drill-{day}"
    conn.execute(
        """INSERT INTO drill_sessions(session_id, scheduled_date, status, started_at)
           VALUES (?, ?, 'started', ?)
           ON CONFLICT(scheduled_date) DO UPDATE SET status=CASE WHEN status='completed' THEN status ELSE 'started' END,
             started_at=COALESCE(started_at, excluded.started_at)""",
        (session_id, day, normalize_time(day + "T18:00:00+00:00")),
    )
    output = []
    for row in selected:
        output.append({**row, **cards[row["card_id"]]})
    return {"session_id": session_id, "date": day, "count": len(output), "cards": output}


def drill_record(conn, card_id: str, quality: int, note: str, reviewed_at: str | None, session_id: str | None) -> dict:
    timestamp = normalize_time(reviewed_at)
    day = timestamp[:10]
    cards = _sync_cards(conn, day)
    if card_id not in cards:
        raise ValueError(f"unknown card: {card_id}")
    row = conn.execute("SELECT * FROM drill_cards WHERE card_id=?", (card_id,)).fetchone()
    state = ReviewState(row["repetitions"], row["interval_days"], row["easiness"])
    updated = review(state, quality)
    due = next_due(date.fromisoformat(day), updated).isoformat()
    active_session = session_id or f"drill-{day}"
    conn.execute(
        "INSERT OR IGNORE INTO drill_sessions(session_id, scheduled_date, status, started_at) VALUES (?, ?, 'started', ?)",
        (active_session, day, timestamp),
    )
    conn.execute(
        """UPDATE drill_cards SET repetitions=?, interval_days=?, easiness=?, due_date=?, last_reviewed=? WHERE card_id=?""",
        (updated.repetitions, updated.interval_days, updated.easiness, due, timestamp, card_id),
    )
    conn.execute(
        "INSERT INTO drill_reviews(card_id, reviewed_at, quality, note, session_id) VALUES (?, ?, ?, ?, ?)",
        (card_id, timestamp, quality, note, active_session),
    )
    conn.execute(
        "UPDATE drill_sessions SET status='completed', cards_reviewed=cards_reviewed+1, completed_at=? WHERE session_id=?",
        (timestamp, active_session),
    )
    return {"card_id": card_id, "quality": quality, "previous": state.__dict__, "updated": updated.__dict__, "due_date": due, "session_id": active_session}


def drill_stats(conn) -> dict:
    reviews = conn.execute("SELECT COUNT(*) FROM drill_reviews").fetchone()[0]
    sessions = {row["status"]: row["count"] for row in conn.execute("SELECT status, COUNT(*) count FROM drill_sessions GROUP BY status")}
    scheduled = sum(sessions.values()); completed = sessions.get("completed", 0)
    topics = [dict(row) for row in conn.execute(
        "SELECT topic, COUNT(*) cards, ROUND(AVG(easiness),2) average_ef FROM drill_cards GROUP BY topic ORDER BY average_ef DESC, topic"
    )]
    return {"reviews": reviews, "sessions": sessions, "adherence": completed / scheduled if scheduled else 0.0, "topics": topics}


def validate_brief(kind: str, source: str) -> dict:
    path = Path(source)
    payload = json.loads(path.read_text(encoding="utf-8"))
    schema_name = "company_brief.schema.json" if kind == "company_brief" else "mock_report.schema.json"
    schema = json.loads(schema_path(schema_name).read_text(encoding="utf-8"))
    checker = jsonschema.FormatChecker()

    @checker.checks("date-time")
    def valid_date_time(value: object) -> bool:
        if not isinstance(value, str):
            return True
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed.tzinfo is not None
        except ValueError:
            return False

    @checker.checks("date")
    def valid_date(value: object) -> bool:
        if not isinstance(value, str):
            return True
        try:
            date.fromisoformat(value)
            return len(value) == 10
        except ValueError:
            return False

    validator = jsonschema.Draft202012Validator(schema, format_checker=checker)
    errors = sorted(validator.iter_errors(payload), key=lambda error: list(error.path))
    if errors:
        error = errors[0]
        location = ".".join(str(part) for part in error.path) or "$"
        raise ValueError(f"{location}: {error.message}")
    return payload


def run(args: argparse.Namespace) -> None:
    if args.command == "init":
        path = init_db(); emit({"initialized": True, "database": str(path)}, args.json); return
    if args.command == "bank":
        result = validate_cards(); emit(result, args.json)
        if not result["valid"]: raise SystemExit(1)
        return
    with session() as conn:
        if args.command == "app":
            if args.action == "add": result = add_application(conn, args.company, args.role, args.stage, args.channel, args.at, args.notes)
            elif args.action == "update": result = update_application(conn, args.id, vars(args), args.at)
            elif args.action == "move": result = move_application(conn, args.id, args.stage, args.at, args.reason)
            elif args.action == "note": result = add_note(conn, args.id, args.text, args.at)
            elif args.action == "list": result = list_applications(conn, args.stage)
            else: result = application_view(conn, args.id)
        elif args.command == "event":
            result = add_event(conn, args.app_id, args.kind, args.at, args.scheduled_at, args.detail) if args.action == "add" else due_tasks(conn, args.as_of)
        elif args.command == "cadence": result = scan(conn, args.as_of, args.ghost_days)
        elif args.command == "drill":
            if args.action == "next": result = drill_next(conn, args.limit, args.new_limit, args.track, args.on_date)
            elif args.action == "record": result = drill_record(conn, args.card_id, args.quality, args.note, args.reviewed_at, args.session_id)
            elif args.action == "miss":
                day = args.on_date or date.today().isoformat(); session_id = f"drill-{day}"
                conn.execute("INSERT OR REPLACE INTO drill_sessions(session_id, scheduled_date, status) VALUES (?, ?, 'missed')", (session_id, day))
                result = {"session_id": session_id, "status": "missed"}
            else: result = drill_stats(conn)
        elif args.command == "funnel":
            data = build_funnel(conn, parse_as_of(args.as_of), args.weekly_goal)
            result = data if args.json else render_funnel_markdown(data)
        elif args.command == "brief":
            payload = validate_brief(args.type, args.file)
            if args.action == "save":
                company = payload.get("company", ""); role = payload.get("role", "")
                conn.execute(
                    "INSERT INTO briefs(type, company, role, generated_at, payload_json, source_file) VALUES (?, ?, ?, ?, ?, ?)",
                    (args.type, company, role, payload["generated_at"], json.dumps(payload, sort_keys=True), str(Path(args.file).resolve())),
                )
            result = {"valid": True, "saved": args.action == "save", "type": args.type, "file": str(Path(args.file).resolve())}
        elif args.command == "render":
            as_of = parse_as_of(args.as_of)
            if args.action == "pulse":
                content = render_pulse_markdown(pulse_data(conn, as_of)); output = args.output or "out/pulse.md"
            elif args.action == "funnel":
                content = render_funnel_markdown(build_funnel(conn, as_of, args.weekly_goal)); output = args.output or "out/funnel.md"
            else:
                content = render_dashboard_html(dashboard_data(conn, as_of, args.weekly_goal)); assert_valid_html(content); output = args.output or "out/dashboard.html"
            target = write_output(content, output)
            result = {"rendered": args.action, "output": str(target), "bytes": len(content.encode())}
        else:
            raise ValueError(f"unhandled command: {args.command}")
        emit(result, getattr(args, "json", False))


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        run(parser.parse_args(argv))
        return 0
    except (ValueError, json.JSONDecodeError, jsonschema.ValidationError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
