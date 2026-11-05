"""Resolution cycles, close, reopen and group transfer (database side).

Callers must load the ticket with fetch_ticket(..., for_update=True) so concurrent
requests serialise on the ticket row, and commit once after all related records
(ticket, history, activity, audit) are added - one transaction per operation."""
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.models import (
    GroupMember,
    ResolverGroup,
    Tenant,
    TicketGroupHistory,
    TicketResolutionHistory,
)
from app.models.ticket import Ticket, TicketActivity
from app.services import sla_engine
from app.services.lifecycle_rules import (
    LifecycleError,
    check_reopen,
    check_resolve,
    reopen_reference_time,
    reopen_window_days,
)
from app.services.sla_engine import _aware
from app.services.sla_rules import compute_reopen_due, evaluate


def _http(e: LifecycleError) -> HTTPException:
    return HTTPException(e.status_code, e.detail)


async def _open_cycle(db: AsyncSession, ticket: Ticket) -> TicketResolutionHistory:
    row = (
        await db.execute(
            select(TicketResolutionHistory)
            .where(TicketResolutionHistory.ticket_id == ticket.ticket_id, TicketResolutionHistory.reopened_at.is_(None))
            .order_by(TicketResolutionHistory.cycle_no.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if row is None:  # defensive: trigger/backfill guarantees one, but never fail a resolve on it
        row = TicketResolutionHistory(
            tenant_id=ticket.tenant_id, ticket_id=ticket.ticket_id, cycle_no=1, opened_at=ticket.created_at
        )
        db.add(row)
        await db.flush()
    return row


def _activity(ticket: Ticket, actor: UUID | None, body: str, before=None, after=None) -> TicketActivity:
    return TicketActivity(
        tenant_id=ticket.tenant_id, ticket_id=ticket.ticket_id, kind="system",
        author_id=actor, body=body, before_value=before, after_value=after,
    )


async def resolve_ticket(db: AsyncSession, ticket: Ticket, actor: UUID, summary: str | None, now: datetime) -> None:
    try:
        check_resolve(summary)
    except LifecycleError as e:
        raise _http(e)
    prev = ticket.status
    cycle = await _open_cycle(db, ticket)
    cycle.resolved_at, cycle.resolved_by, cycle.resolution_summary = now, actor, summary
    ticket.status, ticket.resolution_summary, ticket.resolved_at = "resolved", summary, now
    if ticket.first_resolved_at is None:
        ticket.first_resolved_at = now  # original resolution: set once, immutable (DB trigger)
    if cycle.cycle_no > 1 and cycle.resolution_due_at is not None:
        cycle.sla_result = evaluate(now, _aware(cycle.resolution_due_at), now)
    elif cycle.cycle_no == 1:
        cycle.sla_result = None  # cycle 1 result lives on ticket_sla
    ticket.updated_by = actor
    await db.flush()
    await sla_engine.on_status_change(db, ticket, prev, "resolved", now)
    await sla_engine.refresh_sla_results(db, ticket)
    db.add(_activity(ticket, actor, f"Resolved (cycle {cycle.cycle_no}): {summary}", prev, "resolved"))
    await AuditWriter(db).record(
        tenant_id=ticket.tenant_id, actor_id=actor, entity_type="ticket", entity_id=ticket.ticket_id,
        action="resolve", before={"status": prev}, after={"status": "resolved", "cycle": cycle.cycle_no},
    )


async def close_ticket(
    db: AsyncSession,
    ticket: Ticket,
    actor: UUID | None,
    now: datetime,
    *,
    confirmed_by_requester: bool = False,
    auto_days: int | None = None,
) -> None:
    """Close a resolved ticket. `actor` is None for the automatic (system) closure. The original
    resolution and the full timeline are untouched: closing only stamps the current cycle."""
    prev = ticket.status
    reason = "auto_closed" if auto_days is not None else ("requester_confirmed" if confirmed_by_requester else "staff")
    cycle = await _open_cycle(db, ticket)
    cycle.closed_at, cycle.closed_by, cycle.closed_reason = now, actor, reason
    ticket.status, ticket.closed_at, ticket.updated_by = "closed", now, actor
    if auto_days is not None:
        ticket.status_reason = "auto_closed"
    await db.flush()
    if auto_days is not None:
        body = (f"Automatically closed after {auto_days} day(s) without a response from the requester. "
                "It can be reopened within the reopening window.")
    elif confirmed_by_requester:
        body = "Resolution confirmed by requester; ticket closed"
    else:
        body = "Ticket closed"
    db.add(_activity(ticket, actor, body, prev, "closed"))
    await AuditWriter(db).record(
        tenant_id=ticket.tenant_id, actor_id=actor, entity_type="ticket", entity_id=ticket.ticket_id,
        action="auto_close" if auto_days is not None else "close",
        before={"status": prev}, after={"status": "closed", "closed_reason": reason, "cycle": cycle.cycle_no},
    )


async def reopen_ticket(
    db: AsyncSession, ticket: Ticket, actor: UUID, reason: str | None, now: datetime, *, can_override_window: bool
) -> TicketResolutionHistory:
    """Close the current cycle WITHOUT altering its resolution facts, then open the next one."""
    settings = (await db.execute(select(Tenant.settings).where(Tenant.tenant_id == ticket.tenant_id))).scalar_one_or_none()
    cycle = await _open_cycle(db, ticket)
    try:
        check_reopen(
            status=ticket.status,
            # window runs from resolution, or from the closure after an AUTOMATIC closure
            last_resolved_at=_aware(reopen_reference_time(cycle.resolved_at, cycle.closed_at, cycle.closed_reason)),
            now=now,
            window_days=reopen_window_days(settings),
            reason=reason,
            can_override_window=can_override_window,
        )
    except LifecycleError as e:
        raise _http(e)

    prev = ticket.status
    cycle.reopened_at, cycle.reopened_by, cycle.reopen_reason = now, actor, reason
    await db.flush()  # frees the 'one open cycle per ticket' slot before inserting the next

    new_cycle = TicketResolutionHistory(
        tenant_id=ticket.tenant_id, ticket_id=ticket.ticket_id, cycle_no=cycle.cycle_no + 1,
        opened_at=now, opened_by=actor, opened_reason=reason, sla_result="running",
    )
    found = await sla_engine.resolve_policy(db, ticket)
    if found is not None:
        policy, rule = found
        _, cal = await sla_engine.load_calendar(db, ticket.tenant_id, policy.calendar_id, ticket.service_id)
        new_cycle.resolution_due_at = compute_reopen_due(rule, cal, now, await sla_engine.load_pauses(db, ticket.ticket_id))
    db.add(new_cycle)

    ticket.status, ticket.status_reason = "in_progress", reason
    ticket.reopened_count += 1
    ticket.resolved_at = None   # current-cycle marker only; evidence lives in history + first_resolved_at
    ticket.closed_at = None
    ticket.updated_by = actor
    await db.flush()
    await sla_engine.on_status_change(db, ticket, prev, "in_progress", now)
    db.add(_activity(ticket, actor, f"Reopened (cycle {new_cycle.cycle_no}). Reason: {reason}", prev, "in_progress"))
    await AuditWriter(db).record(
        tenant_id=ticket.tenant_id, actor_id=actor, entity_type="ticket", entity_id=ticket.ticket_id,
        action="reopen", before={"status": prev, "resolved_at": cycle.resolved_at.isoformat() if cycle.resolved_at else None},
        after={"status": "in_progress", "cycle": new_cycle.cycle_no, "reason": reason, "reopened_count": ticket.reopened_count},
    )
    return new_cycle


async def transfer_ticket(db: AsyncSession, ticket: Ticket, actor: UUID, to_group_id: UUID, reason: str, now: datetime) -> None:
    """Move a ticket between resolver groups. created_at, SLA deadlines, resolution cycles and
    the whole activity timeline are untouched; the move itself is recorded."""
    if not reason or not reason.strip():
        raise HTTPException(422, "A reason is required for a transfer")
    target = (
        await db.execute(
            select(ResolverGroup).where(
                ResolverGroup.group_id == to_group_id,
                ResolverGroup.tenant_id == ticket.tenant_id,
                ResolverGroup.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if target is None:
        raise HTTPException(404, "Target group not found")
    if ticket.group_id == to_group_id:
        raise HTTPException(422, "Ticket is already in that group")

    from_group = ticket.group_id
    prev_assignee = ticket.assignee_user_id
    if prev_assignee is not None:
        still_member = (
            await db.execute(
                select(GroupMember.group_member_id).where(
                    GroupMember.group_id == to_group_id, GroupMember.user_id == prev_assignee,
                    GroupMember.is_active.is_(True),
                )
            )
        ).first()
        if still_member is None:
            ticket.assignee_user_id = None  # assignee must belong to the owning group
    ticket.group_id = to_group_id
    ticket.updated_by = actor
    db.add(TicketGroupHistory(
        tenant_id=ticket.tenant_id, ticket_id=ticket.ticket_id, from_group_id=from_group,
        to_group_id=to_group_id, reason=reason.strip(), transferred_by=actor, transferred_at=now,
    ))
    db.add(_activity(ticket, actor, f"Transferred to group '{target.name}'. Reason: {reason.strip()}"))
    await AuditWriter(db).record(
        tenant_id=ticket.tenant_id, actor_id=actor, entity_type="ticket", entity_id=ticket.ticket_id, action="transfer",
        before={"group_id": str(from_group) if from_group else None},
        after={"group_id": str(to_group_id), "assignee_cleared": prev_assignee is not None and ticket.assignee_user_id is None},
    )
