#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from offerpilot.cli import build_parser  # noqa: E402


FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
CLI_CALL = re.compile(r"python\s+-m\s+offerpilot\s+([a-z-]+)(?:\s+([a-z-]+))?")
BASE_REF = re.compile(r"\{baseDir\}([^\s`\"']*)")


def command_paths() -> set[tuple[str, ...]]:
    parser = build_parser()
    paths: set[tuple[str, ...]] = set()
    root_action = next(action for action in parser._actions if action.dest == "command")
    for command, command_parser in root_action.choices.items():
        child_actions = [action for action in command_parser._actions if hasattr(action, "choices") and action.choices]
        if not child_actions:
            paths.add((command,))
        else:
            for action in child_actions:
                paths.update((command, child) for child in action.choices)
    return paths


def validate() -> list[str]:
    errors: list[str] = []
    known = command_paths()
    skill_files = sorted((ROOT / "skills").glob("*/SKILL.md"))
    if len(skill_files) != 6:
        errors.append(f"expected 6 skills, found {len(skill_files)}")
    for path in skill_files:
        text = path.read_text(encoding="utf-8")
        match = FRONTMATTER.match(text)
        if not match:
            errors.append(f"{path}: missing YAML frontmatter")
            continue
        try:
            metadata = yaml.safe_load(match.group(1))
        except yaml.YAMLError as error:
            errors.append(f"{path}: invalid YAML: {error}")
            continue
        for field in ("name", "description"):
            if not isinstance(metadata.get(field), str) or not metadata[field].strip():
                errors.append(f"{path}: missing {field}")
        if metadata.get("name") != path.parent.name:
            errors.append(f"{path}: name must match directory")
        for command, action in CLI_CALL.findall(text):
            candidate = (command, action) if action and not action.startswith("--") else (command,)
            if candidate not in known:
                errors.append(f"{path}: CLI command does not exist: {' '.join(candidate)}")
        for suffix in BASE_REF.findall(text):
            clean = suffix.rstrip(".,;:)")
            target = (path.parent / ("." + clean)).resolve() if clean else path.parent.resolve()
            if not target.exists():
                errors.append(f"{path}: baseDir reference does not exist: {{baseDir}}{clean}")
    return errors


def main() -> int:
    errors = validate()
    if errors:
        print("Skill validation failed:")
        for error in errors: print(f"- {error}")
        return 1
    print("Validated 6 OfferPilot skills: pipeline, drill, mock, brief, pulse, funnel")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
