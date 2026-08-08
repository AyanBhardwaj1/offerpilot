from __future__ import annotations

import os
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def data_home() -> Path:
    raw = os.environ.get("OFFERPILOT_HOME")
    path = Path(raw).expanduser() if raw else REPO_ROOT / "data" / "user"
    return path.resolve()


def database_path() -> Path:
    return data_home() / "offerpilot.db"


def questionbank_path() -> Path:
    return REPO_ROOT / "questionbank"


def schema_path(name: str) -> Path:
    return REPO_ROOT / "schemas" / name


def weekly_goal() -> int:
    value = int(os.environ.get("OFFERPILOT_WEEKLY_GOAL", "10"))
    if value < 1:
        raise ValueError("OFFERPILOT_WEEKLY_GOAL must be positive")
    return value


def ghost_days() -> int:
    value = int(os.environ.get("OFFERPILOT_GHOST_DAYS", "21"))
    if value < 1:
        raise ValueError("OFFERPILOT_GHOST_DAYS must be positive")
    return value
