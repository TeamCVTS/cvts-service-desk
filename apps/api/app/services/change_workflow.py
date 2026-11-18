"""
Change workflow per management decision:
new → in_progress → received → closed
With cancelled as a side branch from new or in_progress.
"""

CHANGE_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "new": {"in_progress", "cancelled"},
    "in_progress": {"received", "cancelled"},
    "received": {"closed"},
    "closed": set(),
    "cancelled": set(),
}


class InvalidChangeTransition(Exception):
    def __init__(self, current: str, target: str):
        super().__init__(f"Cannot transition change from '{current}' to '{target}'")
        self.current = current
        self.target = target


def validate_change_transition(current: str, target: str) -> None:
    allowed = CHANGE_ALLOWED_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise InvalidChangeTransition(current, target)