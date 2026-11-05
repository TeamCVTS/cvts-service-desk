"""SLA policy selection, due-date computation and result evaluation. PURE (stdlib only)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.services.business_time import BusinessCalendar, Pause, add_business_minutes


class AmbiguousPolicy(Exception):
    """Two active policies with the same specificity both match a ticket."""


@dataclass(frozen=True)
class PolicyRule:
    policy_id: UUID
    customer_id: UUID | None = None
    service_id: UUID | None = None
    ticket_type: str | None = None
    priority: str | None = None
    response_minutes: int = 0
    resolution_minutes: int = 0
    reopen_resolution_minutes: int | None = None
    warning_percent: int = 80
    pause_statuses: frozenset[str] = frozenset()
    calendar_id: UUID | None = None
    is_active: bool = True


def _matches(p: PolicyRule, customer_id, service_id, ticket_type, priority) -> bool:
    return (
        p.is_active
        and (p.customer_id is None or p.customer_id == customer_id)
        and (p.service_id is None or p.service_id == service_id)
        and (p.ticket_type is None or p.ticket_type == ticket_type)
        and (p.priority is None or p.priority == priority)
    )


def _rank(p: PolicyRule) -> tuple[int, int, int]:
    """Spec §8 precedence: customer+service > customer default > tenant service > tenant default.
    Ties inside a tier are broken by ticket-type then priority specificity."""
    if p.customer_id is not None and p.service_id is not None:
        tier = 4
    elif p.customer_id is not None:
        tier = 3
    elif p.service_id is not None:
        tier = 2
    else:
        tier = 1
    return (tier, int(p.ticket_type is not None), int(p.priority is not None))


def select_policy(
    policies, *, customer_id=None, service_id=None, ticket_type: str, priority: str
) -> PolicyRule | None:
    matching = [p for p in policies if _matches(p, customer_id, service_id, ticket_type, priority)]
    if not matching:
        return None
    best = max(_rank(p) for p in matching)
    top = [p for p in matching if _rank(p) == best]
    if len(top) > 1:
        raise AmbiguousPolicy(f"{len(top)} active policies tie at rank {best}")
    return top[0]


@dataclass(frozen=True)
class Deadlines:
    response_due: datetime | None
    resolution_due: datetime | None
    response_warning: datetime | None
    resolution_warning: datetime | None


def compute_deadlines(
    policy: PolicyRule,
    cal: BusinessCalendar,
    start: datetime,
    pauses=(),
) -> Deadlines:
    """Deadlines are always measured from the ORIGINAL ticket creation time `start`, so a
    group transfer or priority change recomputes against the same origin and never
    resets ticket age. Pauses extend the due time; an open pause yields None."""
    pauses = list(pauses)

    def due(minutes: int):
        return add_business_minutes(cal, start, minutes, pauses)

    def warn(minutes: int):
        return add_business_minutes(cal, start, (minutes * policy.warning_percent) // 100, pauses)

    return Deadlines(
        response_due=due(policy.response_minutes),
        resolution_due=due(policy.resolution_minutes),
        response_warning=warn(policy.response_minutes),
        resolution_warning=warn(policy.resolution_minutes),
    )


def compute_reopen_due(
    policy: PolicyRule, cal: BusinessCalendar, reopened_at: datetime, pauses=()
) -> datetime | None:
    """Resolution due for a reopened cycle: measured from the reopen instant."""
    minutes = policy.reopen_resolution_minutes or policy.resolution_minutes
    return add_business_minutes(cal, reopened_at, minutes, list(pauses))


def evaluate(
    completed_at: datetime | None,
    due_at: datetime | None,
    now: datetime,
    *,
    excluded: bool = False,
) -> str:
    """'met' | 'breached' | 'running' | 'excluded'.

    A completion after the due time is 'breached'; this result must be persisted at
    the moment of breach (see *_breached_at) so a later response never erases it."""
    if excluded:
        return "excluded"
    if due_at is None:  # open pause: cannot be breached while the clock is stopped
        return "met" if completed_at is not None else "running"
    if completed_at is not None:
        return "met" if completed_at <= due_at else "breached"
    return "breached" if now > due_at else "running"


def pause_action(prev_status: str, new_status: str, pause_statuses) -> str | None:
    """'start' | 'end' | None. Default policy has no pause statuses, so never pauses."""
    ps = set(pause_statuses)
    was, now = prev_status in ps, new_status in ps
    if now and not was:
        return "start"
    if was and not now:
        return "end"
    return None


def is_automatic_ack(kind: str, author_is_staff: bool, is_system_generated: bool) -> bool:
    """Spec §8: automatic acknowledgements never count as first response."""
    return kind != "public" or not author_is_staff or is_system_generated
