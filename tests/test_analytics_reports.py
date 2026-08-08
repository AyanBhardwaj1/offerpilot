from __future__ import annotations

from datetime import datetime

from offerpilot.analytics.funnel import build_funnel
from offerpilot.report.render import assert_valid_html, dashboard_data, pulse_data, render_dashboard_html, render_funnel_markdown, render_pulse_markdown
from offerpilot.tracker.db import add_application, move_application


def _move_path(db, name, path):
    app = add_application(db, name, "Engineer", "applied", at="2026-07-01T00:00:00Z")
    for index, stage in enumerate(path, 2):
        move_application(db, app["id"], stage, f"2026-07-{index:02d}T00:00:00Z")
    return app


def test_hand_computed_funnel_math(db):
    _move_path(db, "A", ["oa","phone","onsite","offer"])
    _move_path(db, "B", ["oa","phone","onsite","rejected"])
    _move_path(db, "C", ["oa","rejected"])
    _move_path(db, "D", ["rejected"])
    data = build_funnel(db, datetime.fromisoformat("2026-08-03T00:00:00+00:00"))
    assert [(row["entered"], row["advanced"], row["rate"]) for row in data["conversions"]] == [
        (4,3,0.75), (3,2,2/3), (2,2,1.0), (2,1,0.5)
    ]
    assert data["median_days"] == {"applied":1.0,"oa":1.0,"phone":1.0,"onsite":1.0}


def test_renderers_are_complete_and_clean(db):
    _move_path(db, "Render Co", ["oa"])
    as_of = datetime.fromisoformat("2026-08-03T00:00:00+00:00")
    funnel = build_funnel(db, as_of)
    pulse = render_pulse_markdown(pulse_data(db, as_of))
    weekly = render_funnel_markdown(funnel)
    html = render_dashboard_html(dashboard_data(db, as_of))
    assert "Actions due" in pulse and "Pipeline health" in pulse
    assert "Full funnel" in weekly and "Hard truths" in weekly
    assert "Application pipeline" in html and "Conversion telemetry" in html and "<!doctype html>" in html
    assert_valid_html(html)
    assert "None" not in html and "NaN" not in html

