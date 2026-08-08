#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from offerpilot.cli import drill_next, drill_record
from offerpilot.tracker.db import session


def main() -> None:
    with session() as conn:
        selection = drill_next(conn, limit=5, new_limit=2, track=None, on_date="2026-08-03")
        grades = [4, 3, 5, 2, 4]
        results = []
        for card, grade in zip(selection["cards"], grades):
            results.append(drill_record(conn, card["card_id"], grade, "Offline scripted answer graded against the committed rubric", "2026-08-03T18:00:00-05:00", selection["session_id"]))
    print(json.dumps({"session_id": selection["session_id"], "recorded": len(results), "grades": grades}, sort_keys=True))


if __name__ == "__main__":
    main()
