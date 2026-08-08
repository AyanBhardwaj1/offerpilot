from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from offerpilot.cli import validate_brief


ROOT = Path(__file__).resolve().parents[1]


def run_cli(home: Path, *args: str):
    env = {**os.environ, "OFFERPILOT_HOME": str(home)}
    result = subprocess.run([sys.executable, "-m", "offerpilot", *args], cwd=ROOT, env=env, text=True, capture_output=True, check=True)
    return json.loads(result.stdout)


def test_cli_application_round_trip(tmp_path):
    added = run_cli(tmp_path, "app", "add", "--company", "Round Trip Labs", "--role", "Compiler Engineer", "--stage", "applied", "--channel", "referral", "--at", "2026-08-01T12:00:00Z", "--notes", "met at systems meetup", "--json")
    listed = run_cli(tmp_path, "app", "list", "--json")
    assert listed[0]["id"] == added["id"]
    assert listed[0]["company"] == "Round Trip Labs"
    assert listed[0]["role"] == "Compiler Engineer"
    assert listed[0]["channel"] == "referral"
    assert listed[0]["notes"] == "met at systems meetup"


def test_demo_seed_is_idempotent():
    env = {**os.environ, "OFFERPILOT_HOME": str(ROOT / "data/demo")}
    snapshots = []
    for _ in range(2):
        subprocess.run([sys.executable, "scripts/seed_demo.py"], cwd=ROOT, env=env, check=True, capture_output=True, text=True)
        conn = sqlite3.connect(ROOT / "data/demo/offerpilot.db")
        snapshots.append(tuple(conn.execute("SELECT c.name,a.role,a.stage,a.channel FROM applications a JOIN companies c ON c.id=a.company_id ORDER BY a.id")))
        conn.close()
    assert snapshots[0] == snapshots[1]
    assert len(snapshots[0]) == 25


def test_brief_schema_reports_exact_invalid_field(tmp_path):
    source = tmp_path / "bad.json"
    source.write_text(json.dumps({"company":"Acme","role":"Engineer","generated_at":"not-a-date","demo_fixture":False,"sources":[],"sections":[]}), encoding="utf-8")
    with pytest.raises(ValueError, match=r"generated_at: 'not-a-date' is not a 'date-time'"):
        validate_brief("company_brief", str(source))
