ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "new": {"triage"},
    "triage": {"in_progress", "waiting_on_requester", "waiting_on_third_party", "cancelled"},
    "in_progress": {"waiting_on_requester", "waiting_on_third_party", "resolved", "cancelled"},
    "waiting_on_requester": {"in_progress", "resolved", "cancelled"},
    "waiting_on_third_party": {"in_progress", "resolved", "cancelled"},
    "resolved": {"closed", "in_progress"},
    "closed": {"in_progress"},
    "cancelled": set(),
}


class InvalidTransition(Exception):
    def __init__(self, current: str, target: str):
        super().__init__(f"Cannot transition from '{current}' to '{target}'")
        self.current = current
        self.target = target


def validate_transition(current: str, target: str) -> None:
    allowed = ALLOWED_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise InvalidTransition(current, target)