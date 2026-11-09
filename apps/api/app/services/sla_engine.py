from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sla import SlaPolicy, TicketSla
from app.models.ticket import Ticket


async def resolve_policy(
    db: AsyncSession,
    tenant_id: UUID,
    customer_id: UUID | None,
    ticket_type: str,
    priority: str,
) -> SlaPolicy | None:
    """
    Resolve the most specific active policy for a ticket.
    Precedence: customer+type+priority > customer+type > customer > tenant default.
    """
    stmt = select(SlaPolicy).where(
        SlaPolicy.tenant_id == tenant_id,
        SlaPolicy.is_active.is_(True),
    )
    result = await db.execute(stmt)
    candidates = result.scalars().all()

    if not candidates:
        return None

    def matches(p: SlaPolicy) -> bool:
        if p.service_id is not None:
            return False  # service-scoped policies are reserved for a later phase
        if p.customer_id is not None and p.customer_id != customer_id:
            return False
        if p.ticket_type is not None and p.ticket_type != ticket_type:
            return False
        if p.priority is not None and p.priority != priority:
            return False
        return True

    def specificity(p: SlaPolicy) -> int:
        s = 0
        if p.customer_id is not None:
            s += 4
        if p.ticket_type is not None:
            s += 2
        if p.priority is not None:
            s += 1
        return s

    matching = [p for p in candidates if matches(p)]
    if not matching:
        return None
    return max(matching, key=specificity)


def compute_due_times(
    policy: SlaPolicy, created_at: datetime
) -> tuple[datetime, datetime]:
    return (
        created_at + timedelta(minutes=policy.response_minutes),
        created_at + timedelta(minutes=policy.resolution_minutes),
    )


def evaluate_response(
    first_response_at: datetime | None,
    response_due_at: datetime,
    now: datetime,
) -> str:
    if first_response_at is not None:
        return "met" if first_response_at <= response_due_at else "breached"
    return "breached" if now > response_due_at else "running"


def evaluate_resolution(
    resolved_at: datetime | None,
    resolution_due_at: datetime,
    now: datetime,
) -> str:
    if resolved_at is not None:
        return "met" if resolved_at <= resolution_due_at else "breached"
    return "breached" if now > resolution_due_at else "running"


async def create_ticket_sla(
    db: AsyncSession, ticket: Ticket
) -> TicketSla | None:
    """Called when a ticket is created. Returns the SLA snapshot or None if no policy."""
    policy = await resolve_policy(
        db,
        tenant_id=ticket.tenant_id,
        customer_id=ticket.customer_id,
        ticket_type=ticket.type,
        priority=ticket.priority,
    )
    if policy is None:
        return None

    response_due_at, resolution_due_at = compute_due_times(policy, ticket.created_at)
    snapshot = TicketSla(
        ticket_id=ticket.ticket_id,
        tenant_id=ticket.tenant_id,
        policy_id=policy.policy_id,
        response_due_at=response_due_at,
        resolution_due_at=resolution_due_at,
        response_result="running",
        resolution_result="running",
    )
    db.add(snapshot)
    return snapshot


async def refresh_sla_results(
    db: AsyncSession, ticket: Ticket
) -> TicketSla | None:
    """Recalculate met/breached after a status change or first response."""
    result = await db.execute(
        select(TicketSla).where(TicketSla.ticket_id == ticket.ticket_id)
    )
    snapshot = result.scalar_one_or_none()
    if snapshot is None:
        return None

    now = datetime.now(timezone.utc)
    snapshot.response_result = evaluate_response(
        ticket.first_response_at, snapshot.response_due_at, now
    )
    snapshot.resolution_result = evaluate_resolution(
        ticket.resolved_at, snapshot.resolution_due_at, now
    )
    if ticket.status == "cancelled":
        # Spec 8: cancelled work is excluded, not counted as met/breached.
        if snapshot.response_result == "running":
            snapshot.response_result = "excluded"
        if snapshot.resolution_result == "running":
            snapshot.resolution_result = "excluded"
    return snapshot


async def reapply_policy(db: AsyncSession, ticket: Ticket) -> TicketSla | None:
    """Priority changed: re-select the policy and recompute due times from creation.

    Earlier breaches are kept (a later fix never erases a breach); only
    targets that are still running move to the new due time.
    """
    result = await db.execute(
        select(TicketSla).where(TicketSla.ticket_id == ticket.ticket_id)
    )
    snapshot = result.scalar_one_or_none()
    policy = await resolve_policy(
        db, ticket.tenant_id, ticket.customer_id, ticket.type, ticket.priority
    )
    if policy is None:
        return snapshot
    response_due, resolution_due = compute_due_times(policy, ticket.created_at)
    if snapshot is None:
        return await create_ticket_sla(db, ticket)
    snapshot.policy_id = policy.policy_id
    if snapshot.response_result != "breached":
        snapshot.response_due_at = response_due
    if snapshot.resolution_result != "breached":
        snapshot.resolution_due_at = resolution_due
    await db.flush()
    return await refresh_sla_results(db, ticket)