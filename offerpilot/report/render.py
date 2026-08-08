from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
import re

from jinja2 import Environment, FileSystemLoader, select_autoescape

from offerpilot.analytics.funnel import build_funnel
from offerpilot.cadence.rules import due_tasks


def parse_as_of(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc).replace(microsecond=0)
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def pulse_data(conn: sqlite3.Connection, as_of: datetime) -> dict:
    tasks = due_tasks(conn, as_of.isoformat())
    interviews = [dict(row) for row in conn.execute(
        """SELECT i.*, c.name company, a.role FROM interviews i
           JOIN applications a ON a.id=i.application_id JOIN companies c ON c.id=a.company_id
           WHERE i.completed_at IS NULL AND i.scheduled_at>=? AND i.scheduled_at<=?
           ORDER BY i.scheduled_at""",
        (as_of.isoformat(), (as_of + timedelta(days=7)).isoformat()),
    )]
    stage_counts = {row["stage"]: row["count"] for row in conn.execute(
        "SELECT stage, COUNT(*) count FROM applications GROUP BY stage"
    )}
    drill_due = conn.execute("SELECT COUNT(*) FROM drill_cards WHERE due_date<=?", (as_of.date().isoformat(),)).fetchone()[0]
    active = sum(value for stage, value in stage_counts.items() if stage not in {"rejected", "withdrawn", "ghosted"})
    return {"as_of": as_of.isoformat(), "tasks": tasks, "interviews": interviews, "stage_counts": stage_counts,
        "drill_due": drill_due, "active": active}


def render_pulse_markdown(data: dict) -> str:
    lines = [f"# OfferPilot daily pulse — {data['as_of'][:10]}", "", "## Actions due"]
    if data["tasks"]:
        for task in data["tasks"]:
            lines.append(f"- **{task['company']} — {task['role']}**: {task['reason']}")
    else:
        lines.append("- No queued actions are due.")
    lines.extend(["", "## Upcoming interviews"])
    if data["interviews"]:
        for interview in data["interviews"]:
            lines.append(f"- **{interview['company']} — {interview['role']}**: {interview['kind']} at {interview['scheduled_at']}")
    else:
        lines.append("- No interviews in the next seven days.")
    stages = ", ".join(f"{key} {value}" for key, value in sorted(data["stage_counts"].items())) or "empty"
    lines.extend(["", "## Practice", f"- {data['drill_due']} drill cards are due today.", "", "## Pipeline health",
        f"- {data['active']} active applications. Stage counts: {stages}."])
    return "\n".join(lines) + "\n"


def render_funnel_markdown(data: dict) -> str:
    lines = [f"# OfferPilot weekly funnel — {data['as_of'][:10]}", "",
        f"Applications this week: **{data['applications_this_week']}/{data['weekly_goal']}** (previous week: {data['applications_previous_week']}).",
        "", "## Full funnel", "", "| Step | Entered | Advanced | Your rate | Rough benchmark |", "|---|---:|---:|---:|---:|"]
    for row in data["conversions"]:
        lines.append(f"| {row['from']} → {row['to']} | {row['entered']} | {row['advanced']} | {row['rate']:.0%} | {row['benchmark_low']:.0%}–{row['benchmark_high']:.0%} |")
    lines.extend(["", "Benchmarks are rough industry ranges, not guarantees; role, market, and sourcing mix matter.", "", "## Response by channel", ""])
    if data["response_by_channel"]:
        for channel, row in data["response_by_channel"].items():
            lines.append(f"- **{channel}**: {row['responses']}/{row['applications']} ({row['rate']:.0%})")
    else:
        lines.append("- No applied-stage channel data yet.")
    lines.extend(["", "## Time in stage"])
    if data["median_days"]:
        lines.append("- Medians: " + ", ".join(f"{stage} {days:g}d" for stage, days in sorted(data["median_days"].items())) + ".")
    else:
        lines.append("- Not enough completed transitions for medians.")
    if data["outliers"]:
        for item in data["outliers"]:
            lines.append(f"- **{item['company']}**: {item['days']} days in `{item['stage']}` — follow up or close it out.")
    lines.extend(["", "## Drill accountability",
        f"- Adherence: **{data['drill']['completed']}/{data['drill']['scheduled']} ({data['drill']['adherence']:.0%})**.",
        f"- Missed scheduled days: **{data['drill']['status_counts'].get('missed', 0)}**."])
    if data["drill"]["mastery"]:
        lines.append("- Topic EF averages: " + ", ".join(f"{row['topic']} {row['average_ef']:.2f}" for row in data["drill"]["mastery"][:10]) + ".")
    if data["mock_trend"]:
        lines.append("- Mock trend: " + " → ".join(f"{row['generated_at'][:10]} {row['track']} {row['overall_score']:.1f}/5" for row in data["mock_trend"]) + ".")
    lines.extend(["", "## Hard truths"])
    lines.extend(f"- {truth}" for truth in data["hard_truths"])
    return "\n".join(lines) + "\n"


def dashboard_data(conn: sqlite3.Connection, as_of: datetime, weekly_goal: int = 10) -> dict:
    funnel = build_funnel(conn, as_of, weekly_goal)
    apps = [dict(row) for row in conn.execute(
        """SELECT a.id, c.name company, a.role, a.stage, a.channel, a.last_activity_at,
                  a.offer_deadline, a.oa_deadline
           FROM applications a JOIN companies c ON c.id=a.company_id ORDER BY a.updated_at DESC"""
    )]
    columns: dict[str, list[dict]] = defaultdict(list)
    for app in apps:
        app["age_days"] = max(0, (as_of - parse_as_of(app["last_activity_at"])).days)
        columns[app["stage"]].append(app)
    tasks = due_tasks(conn, as_of.isoformat())
    interviews = [dict(row) for row in conn.execute(
        """SELECT i.scheduled_at, i.kind, c.name company, a.role FROM interviews i
           JOIN applications a ON a.id=i.application_id JOIN companies c ON c.id=a.company_id
           WHERE i.completed_at IS NULL ORDER BY i.scheduled_at LIMIT 5"""
    )]
    for row in funnel["drill"]["mastery"]:
        row["percent"] = max(0.0, min(100.0, (row["average_ef"] - 1.3) / 1.7 * 100))
    return {"as_of": as_of, "funnel": funnel, "applications": apps, "columns": columns, "tasks": tasks,
        "interviews": interviews, "stage_order": ["wishlist", "applied", "oa", "phone", "onsite", "offer", "ghosted"]}


def render_dashboard_html(data: dict) -> str:
    env = Environment(
        loader=FileSystemLoader(Path(__file__).parent / "templates"),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.get_template("dashboard.html.j2")
    return template.render(**data)


class _HTMLCheck(HTMLParser):
    pass


def assert_valid_html(content: str) -> None:
    parser = _HTMLCheck()
    parser.feed(content)
    parser.close()
    if re.search(r"\b(?:None|NaN)\b", content):
        raise ValueError("rendered HTML contains a None or NaN value")


def write_output(content: str, path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target.resolve()
