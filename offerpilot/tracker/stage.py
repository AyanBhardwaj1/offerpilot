from __future__ import annotations

STAGES = (
    "wishlist",
    "applied",
    "oa",
    "phone",
    "onsite",
    "offer",
    "rejected",
    "ghosted",
    "withdrawn",
)

TERMINAL = {"offer", "rejected", "withdrawn"}

FORWARD_TRANSITIONS: dict[str, set[str]] = {
    "wishlist": {"applied"},
    "applied": {"oa", "phone", "ghosted"},
    "oa": {"phone"},
    "phone": {"onsite"},
    "onsite": {"offer"},
    "offer": set(),
    "rejected": set(),
    "ghosted": {"applied", "oa", "phone"},
    "withdrawn": set(),
}


class InvalidTransition(ValueError):
    pass


def can_transition(old: str, new: str) -> bool:
    if old not in STAGES or new not in STAGES or old == new:
        return False
    if new in {"rejected", "withdrawn"} and old not in {"rejected", "withdrawn"}:
        return True
    return new in FORWARD_TRANSITIONS[old]


def validate_transition(old: str, new: str) -> None:
    if not can_transition(old, new):
        raise InvalidTransition(f"illegal application stage transition: {old} -> {new}")

