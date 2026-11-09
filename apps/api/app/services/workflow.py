"""Incident / ticket state machine and priority matrix."""

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "new": {"triage", "cancelled"},
    "triage": {"in_progress", "waiting_on_requester", "waiting_on_third_party", "cancelled"},
    "in_progress": {"waiting_on_requester", "waiting_on_third_party", "resolved", "cancelled"},
    "waiting_on_requester": {"in_progress", "resolved", "cancelled"},
    "waiting_on_third_party": {"in_progress", "resolved", "cancelled"},
    "resolved": {"closed", "in_progress"},
    "closed": {"in_progress"},
    "cancelled": set(),
}

# Spec 5.1: waiting states and cancellation must record a reason.
REASON_REQUIRED = {"waiting_on_requester", "waiting_on_third_party", "cancelled"}

# What a customer (requester) may do: confirm a resolution, or reopen it.
CUSTOMER_TRANSITIONS = {("resolved", "closed"), ("resolved", "in_progress")}

OPEN_STATUSES = {"new", "triage", "in_progress", "waiting_on_requester", "waiting_on_third_party"}
FINAL_STATUSES = {"resolved", "closed", "cancelled"}


class InvalidTransition(Exception):
    def __init__(self, current: str, target: str):
        super().__init__(f"Cannot transition from '{current}' to '{target}'")
        self.current = current
        self.target = target


def validate_transition(current: str, target: str) -> None:
    if target not in ALLOWED_TRANSITIONS.get(current, set()):
        raise InvalidTransition(current, target)


def allowed_next(current: str, *, customer: bool) -> list[str]:
    nxt = ALLOWED_TRANSITIONS.get(current, set())
    if customer:
        return sorted(t for t in nxt if (current, t) in CUSTOMER_TRANSITIONS)
    return sorted(nxt)


_LEVEL = {"low": 1, "medium": 2, "high": 3}


def priority_from_matrix(impact: str | None, urgency: str | None) -> str | None:
    """Impact x urgency -> priority. None until both are known."""
    if impact not in _LEVEL or urgency not in _LEVEL:
        return None
    score = _LEVEL[impact] * _LEVEL[urgency]
    if score >= 9:
        return "urgent"
    if score >= 6:
        return "high"
    if score >= 3:
        return "normal"
    return "low"
