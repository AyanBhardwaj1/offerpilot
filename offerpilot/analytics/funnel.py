from __future__ import annotations

import sqlite3
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import median


# Rough directional ranges, never promises. The published sources report different
# funnel definitions, role mixes, and sourcing channels, so these are deliberately
# broad orientation bands rather than normalized scientific estimates:
# Ashby Talent Trends (2026; technical application→interview 3.6%, source mix varies):
# https://www.ashbyhq.com/talent-trends-report/reports/2023-recruiter-productivity-trends-report
# HackerRank Tech Recruiting Benchmark Report (phone-screen passthrough):
# https://www.hackerrank.com/wp-content/uploads/2025/10/Tech-Recruiting-Benchmark-Report.pdf
# Karat Tech Hiring Trends Report (technical passthrough and onsite→offer observations):
# https://connect.karat.com/hubfs/Resources/Reports/Karat%202022%20Tech%20Hiring%20Trends%20Report.pdf
BENCHMARKS = {
    "applied_to_oa": (0.04, 0.30),
    "oa_to_phone": (0.30, 0.50),
    "phone_to_onsite": (0.25, 0.45),
    "onsite_to_offer": (0.25, 0.42),
}

STEPS = [("applied", "oa"), ("oa", "phone"), ("phone", "onsite"), ("onsite", "offer")]


def _parse(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def build_funnel(conn: sqlite3.Connection, as_of: datetime, weekly_goal: int = 10) -> dict:
    rows = [dict(row) for row in conn.execute(
        "SELECT application_id, to_stage, occurred_at FROM stage_events ORDER BY occurred_at, id"
    )]
    reached: dict[str, set[int]] = defaultdict(set)
    timelines: dict[int, list[dict]] = defaultdict(list)
    for row in rows:
        reached[row["to_stage"]].add(int(row["application_id"]))
        timelines[int(row["application_id"])].append(row)
    conversions = []
    for source, target in STEPS:
        denominator = len(reached[source])
        numerator = len(reached[source] & reached[target])
        rate = numerator / denominator if denominator else 0.0
        key = f"{source}_to_{target}"
        conversions.append({"from": source, "to": target, "entered": denominator, "advanced": numerator,
            "rate": rate, "benchmark_low": BENCHMARKS[key][0], "benchmark_high": BENCHMARKS[key][1]})

    durations: dict[str, list[float]] = defaultdict(list)
    for events in timelines.values():
        for current, following in zip(events, events[1:]):
            if current["to_stage"] not in {"rejected", "withdrawn", "ghosted"}:
                durations[current["to_stage"]].append((_parse(following["occurred_at"]) - _parse(current["occurred_at"])).total_seconds() / 86400)
    median_days = {stage: round(median(values), 1) for stage, values in durations.items() if values}

    channels = [dict(row) for row in conn.execute(
        "SELECT id, channel FROM applications WHERE applied_at IS NOT NULL"
    )]
    channel_stats: dict[str, dict[str, int | float]] = {}
    for channel in sorted({row["channel"] for row in channels}):
        ids = {int(row["id"]) for row in channels if row["channel"] == channel}
        responded = len(ids & (reached["oa"] | reached["phone"] | reached["onsite"] | reached["offer"]))
        channel_stats[channel] = {"applications": len(ids), "responses": responded, "rate": responded / len(ids) if ids else 0.0}

    start = (as_of - timedelta(days=as_of.weekday())).date().isoformat()
    applications_week = conn.execute(
        "SELECT COUNT(*) FROM applications WHERE applied_at>=? AND applied_at<=?", (start, as_of.isoformat())
    ).fetchone()[0]
    previous_start = (as_of - timedelta(days=as_of.weekday() + 7)).date().isoformat()
    previous_end = (as_of - timedelta(days=as_of.weekday() + 1)).date().isoformat()
    applications_previous = conn.execute(
        "SELECT COUNT(*) FROM applications WHERE applied_at>=? AND applied_at<=?", (previous_start, previous_end + "T23:59:59+00:00")
    ).fetchone()[0]

    sessions = conn.execute(
        "SELECT status, COUNT(*) count FROM drill_sessions GROUP BY status"
    ).fetchall()
    session_counts = {row["status"]: row["count"] for row in sessions}
    scheduled = sum(session_counts.values())
    completed = session_counts.get("completed", 0)
    adherence = completed / scheduled if scheduled else 0.0
    mastery = [dict(row) for row in conn.execute(
        "SELECT topic, COUNT(*) cards, ROUND(AVG(easiness), 2) average_ef FROM drill_cards GROUP BY topic ORDER BY average_ef DESC, topic"
    )]

    current = [dict(row) for row in conn.execute(
        """SELECT a.id, c.name company, a.role, a.stage, a.last_activity_at
           FROM applications a JOIN companies c ON c.id=a.company_id
           WHERE a.stage NOT IN ('rejected','withdrawn','offer')"""
    )]
    outliers = []
    for app in current:
        days = max(0, (as_of - _parse(app["last_activity_at"])).days)
        if days >= 10:
            outliers.append({**app, "days": days})
    outliers.sort(key=lambda item: item["days"], reverse=True)

    hard_truths: list[str] = []
    if applications_week < weekly_goal:
        hard_truths.append(f"Application velocity is {applications_week}/{weekly_goal} this week.")
        if applications_previous < weekly_goal:
            hard_truths.append("Velocity missed goal for two consecutive weeks.")
    missed_sessions = session_counts.get("missed", 0)
    if missed_sessions:
        hard_truths.append(f"{missed_sessions} scheduled drill day{'s were' if missed_sessions != 1 else ' was'} missed.")
    if adherence < 0.8:
        hard_truths.append(f"Drill adherence is {adherence:.0%}; missed practice is limiting progress.")
    for conversion in conversions:
        if conversion["entered"] >= 3 and conversion["rate"] < conversion["benchmark_low"]:
            hard_truths.append(f"{conversion['from']}→{conversion['to']} conversion ({conversion['rate']:.0%}) is below the rough benchmark range.")
    if not hard_truths:
        hard_truths.append("No rule-based warning fired; keep the cadence and do not coast.")

    mocks = [dict(row) for row in conn.execute(
        "SELECT generated_at, payload_json FROM briefs WHERE type='mock_report' ORDER BY generated_at"
    )]
    mock_trend = []
    for mock in mocks:
        payload = json.loads(mock["payload_json"])
        mock_trend.append({"generated_at": mock["generated_at"], "track": payload["track"], "overall_score": payload["overall_score"]})
    return {
        "as_of": as_of.isoformat(), "weekly_goal": weekly_goal, "applications_this_week": applications_week,
        "applications_previous_week": applications_previous, "conversions": conversions, "median_days": median_days,
        "response_by_channel": channel_stats, "drill": {"scheduled": scheduled, "completed": completed, "adherence": adherence,
        "status_counts": session_counts, "mastery": mastery}, "outliers": outliers, "hard_truths": hard_truths,
        "mock_reports": len(mocks), "mock_trend": mock_trend,
    }
