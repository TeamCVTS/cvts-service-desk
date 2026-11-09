"""Service request lifecycle (spec 5.2).

submitted -> [pending_approval -> approved] -> in_fulfilment -> fulfilled -> closed
rejected and cancelled are terminal and need a reason.
Approval itself is a separate action (decide), not a status transition.
"""

OPEN_STATUSES = {"submitted", "pending_approval", "approved", "in_fulfilment", "fulfilled"}
REASON_REQUIRED = {"cancelled"}


def available_transitions(status: str, needs_approval: bool, *, staff: bool) -> list[str]:
    cancel = "cancelled"
    if status == "submitted":
        if not staff:
            return [cancel]
        return ["pending_approval" if needs_approval else "in_fulfilment", cancel]
    if status == "pending_approval":
        return [cancel]
    if status == "approved":
        return ["in_fulfilment", cancel] if staff else [cancel]
    if status == "in_fulfilment":
        return ["fulfilled"] if staff else []
    if status == "fulfilled":
        return ["closed"] if staff else []
    return []
