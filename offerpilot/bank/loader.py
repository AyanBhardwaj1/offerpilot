from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import yaml

from offerpilot.config import questionbank_path, schema_path


def load_cards(path: Path | None = None) -> list[dict]:
    root = path or questionbank_path()
    cards: list[dict] = []
    for bank_file in sorted(root.glob("*.yaml")):
        payload = yaml.safe_load(bank_file.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            raise ValueError(f"{bank_file}: top-level value must be a list")
        for index, card in enumerate(payload):
            item = dict(card)
            item["_source"] = f"{bank_file.name}:{index + 1}"
            cards.append(item)
    return cards


def validate_cards(path: Path | None = None) -> dict:
    schema = json.loads(schema_path("question.schema.json").read_text(encoding="utf-8"))
    cards = load_cards(path)
    errors: list[str] = []
    ids: set[str] = set()
    validator = jsonschema.Draft202012Validator(schema)
    for card in cards:
        source = card.pop("_source")
        for error in sorted(validator.iter_errors(card), key=lambda item: list(item.path)):
            location = ".".join(str(part) for part in error.path) or "$"
            errors.append(f"{source} {location}: {error.message}")
        card_id = card.get("id")
        if card_id in ids:
            errors.append(f"{source}: duplicate id {card_id}")
        ids.add(card_id)
    counts = {track: sum(card.get("track") == track for card in cards) for track in ("faang-swe", "quant", "behavioral")}
    if len(cards) < 150:
        errors.append(f"question bank has {len(cards)} cards; minimum is 150")
    return {"valid": not errors, "count": len(cards), "counts": counts, "errors": errors}


def cards_by_id(path: Path | None = None) -> dict[str, dict]:
    result = {}
    for card in load_cards(path):
        card.pop("_source", None)
        result[card["id"]] = card
    return result

