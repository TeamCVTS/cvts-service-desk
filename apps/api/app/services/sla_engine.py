"""Database-backed SLA engine. All arithmetic is delegated to the pure modules
business_time.py / sla_rules.py (independently unit tested); this file only loads
and persists. Timestamps are stored in UTC; calendars are evaluated in the
calendar's (tenant) time zone."""
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    BusinessCalendar as CalendarRow,
    BusinessCalendarHours,
    Holiday,
    SlaPause,
    SlaPolicy,
    Tenant,
    TicketSla,
)
from app.models.ticket import Ticket
from app.services.business_time import BusinessCalendar, Pause
from app.services.calendar_rules import HolidayRow, applicable_holidays
from app.services.sla_rules import (
    PolicyRule,
    compute_deadlines,
    evaluate,
    pause_action,
    select_policy,
)

UTC = timezone.utc


def _aware(dt: datetime | None) -> datetime | None:
    return dt.astimezone(UTC) if dt is not None else None


async def load_calendar(
    db: AsyncSession, tenant_id: UUID, calendar_id: UUID | None, service_id: UUID | None = None
) -> tuple[UUID | None, BusinessCalendar]:
    """Policy calendar, else the tenant default, else the provisional built-in default.

    Holidays applied: tenant-wide ones plus those specific to `service_id`; deactivated
    (once-off) holidays are ignored. Always pass the ticket's service so the right calendar is used."""
    stmt = select(CalendarRow).where(CalendarRow.tenant_id == tenant_id)
    stmt = stmt.where(CalendarRow.calendar_id == calendar_id) if calendar_id else stmt.where(CalendarRow.is_default.is_(True))
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        tz = (await db.execute(select(Tenant.time_zone).where(Tenant.tenant_id == tenant_id))).scalar_one_or_none()
        return None, BusinessCalendar.standard(tz or "Africa/Johannesburg")

    hours: dict[int, list] = {}
    for h in (
        await db.execute(
            select(BusinessCalendarHours)
            .where(BusinessCalendarHours.calendar_id == row.calendar_id)
            .order_by(BusinessCalendarHours.weekday, BusinessCalendarHours.start_time)
        )
    ).scalars():
        hours.setdefault(h.weekday, []).append((h.start_time, h.end_time))
    holiday_rows = (
        await db.execute(
            select(Holiday.holiday_date, Holiday.service_id, Holiday.is_active).where(Holiday.calendar_id == row.calendar_id)
        )
    ).all()
    holidays = applicable_holidays([HolidayRow(d, sid, bool(act)) for d, sid, act in holiday_rows], service_id)
    return row.calendar_id, BusinessCalendar(
        tz_name=row.time_zone,
        hours={k: tuple(v) for k, v in hours.items()},
        holidays=holidays,
        is_24x7=bool(row.is_24x7),
    )


def _to_rule(p: SlaPolicy) -> PolicyRule:
    return PolicyRule(
        policy_id=p.policy_id,
        customer_id=p.customer_id,
        service_id=p.service_id,
        ticket_type=p.ticket_type,
        priority=p.priority,
        response_minutes=p.response_minutes,
        resolution_minutes=p.resolution_minutes,
        reopen_resolution_minutes=p.reopen_resolution_minutes,
        warning_percent=p.warning_percent,
        pause_statuses=frozenset(p.pause_statuses or []),
        calendar_id=p.calendar_id,
        is_active=bool(p.is_active),
    )


async def resolve_policy(db: AsyncSession, ticket: Ticket) -> tuple[SlaPolicy, PolicyRule] | None:
    rows = list(
        (
            await db.execute(
                select(SlaPolicy).where(SlaPolicy.tenant_id == ticket.tenant_id, SlaPolicy.is_active.is_(True))
            )
        ).scalars()
    )
    by_id = {r.policy_id: r for r in rows}
    chosen = select_policy(
        [_to_rule(r) for r in rows],
        customer_id=ticket.customer_id,
        service_id=ticket.service_id,
        ticket_type=ticket.type,
        priority=ticket.priority,
    )
    return (by_id[chosen.policy_id], chosen) if chosen else None


async def load_pauses(db: AsyncSession, ticket_id: UUID) -> list[Pause]:
    rows = (
        await db.execute(select(SlaPause).where(SlaPause.ticket_id == ticket_id).order_by(SlaPause.started_at))
    ).scalars()
    return [Pause(_aware(r.started_at), _aware(r.ended_at)) for r in rows]


async def _get_snapshot(db: AsyncSession, ticket_id: UUID) -> TicketSla | None:
    return (await db.execute(select(TicketSla).where(TicketSla.ticket_id == ticket_id))).scalar_one_or_none()


def _apply_deadlines(snap: TicketSla, d, calendar_id: UUID | None) -> None:
    snap.response_due_at = d.response_due or snap.response_due_at
    snap.resolution_due_at = d.resolution_due or snap.resolution_due_at
    snap.response_warning_at = d.response_warning
    snap.resolution_warning_at = d.resolution_warning
    snap.calendar_id = calendar_id


async def create_ticket_sla(db: AsyncSession, ticket: Ticket) -> TicketSla | None:
    """On ticket creation. Deadlines are measured from ticket.created_at (UTC)."""
    found = await resolve_policy(db, ticket)
    if found is None:
        return None
    policy, rule = found
    cal_id, cal = await load_calendar(db, ticket.tenant_id, policy.calendar_id, ticket.service_id)
    d = compute_deadlines(rule, cal, _aware(ticket.created_at))
    snap = TicketSla(
        ticket_id=ticket.ticket_id,
        tenant_id=ticket.tenant_id,
        policy_id=policy.policy_id,
        response_due_at=d.response_due,
        resolution_due_at=d.resolution_due,
        response_result="running",
        resolution_result="running",
        calendar_id=cal_id,
        response_warning_at=d.response_warning,
        resolution_warning_at=d.resolution_warning,
    )
    db.add(snap)
    return snap


async def reassess_policy(db: AsyncSession, ticket: Ticket) -> TicketSla | None:
    """After a priority/service change: reselect the policy and recompute from the
    ORIGINAL creation time (never from 'now'), keeping any recorded breach."""
    snap = await _get_snapshot(db, ticket.ticket_id)
    found = await resolve_policy(db, ticket)
    if snap is None or found is None:
        return snap
    policy, rule = found
    cal_id, cal = await load_calendar(db, ticket.tenant_id, policy.calendar_id, ticket.service_id)
    d = compute_deadlines(rule, cal, _aware(ticket.created_at), await load_pauses(db, ticket.ticket_id))
    snap.policy_id = policy.policy_id
    _apply_deadlines(snap, d, cal_id)
    return snap


async def on_status_change(
    db: AsyncSession, ticket: Ticket, prev_status: str, new_status: str, now: datetime
) -> None:
    """Open/close pause intervals per the policy's configured pause statuses.
    Default policy has none ('waiting' states do not pause), so this is then a no-op."""
    snap = await _get_snapshot(db, ticket.ticket_id)
    if snap is None:
        return
    policy = (await db.execute(select(SlaPolicy).where(SlaPolicy.policy_id == snap.policy_id))).scalar_one()
    action = pause_action(prev_status, new_status, policy.pause_statuses or [])
    if action is None:
        return
    if action == "start":
        db.add(SlaPause(tenant_id=ticket.tenant_id, ticket_id=ticket.ticket_id, status=new_status,
                        reason=f"Status {new_status}", started_at=now))
    else:
        open_pause = (
            await db.execute(
                select(SlaPause).where(SlaPause.ticket_id == ticket.ticket_id, SlaPause.ended_at.is_(None))
            )
        ).scalar_one_or_none()
        if open_pause is not None:
            open_pause.ended_at = now
    await db.flush()
    cal_id, cal = await load_calendar(db, ticket.tenant_id, policy.calendar_id, ticket.service_id)
    d = compute_deadlines(_to_rule(policy), cal, _aware(ticket.created_at), await load_pauses(db, ticket.ticket_id))
    _apply_deadlines(snap, d, cal_id)


async def refresh_sla_results(db: AsyncSession, ticket: Ticket) -> TicketSla | None:
    """Re-evaluate met/breached. Breach is permanent evidence: once recorded
    (*_breached_at) it is never downgraded, even if the work is completed late or a
    later recalculation moves the due time."""
    snap = await _get_snapshot(db, ticket.ticket_id)
    if snap is None:
        return None
    now = datetime.now(UTC)

    resp = evaluate(_aware(ticket.first_response_at), _aware(snap.response_due_at), now)
    if resp == "breached" and snap.response_breached_at is None:
        snap.response_breached_at = _aware(snap.response_due_at)
    snap.response_result = "breached" if snap.response_breached_at else resp

    # Original resolution measurement: first_resolved_at (later cycles live in
    # ticket_resolution_history, so a reopen cannot erase this result).
    res = evaluate(_aware(ticket.first_resolved_at), _aware(snap.resolution_due_at), now)
    if res == "breached" and snap.resolution_breached_at is None:
        snap.resolution_breached_at = _aware(snap.resolution_due_at)
    snap.resolution_result = "breached" if snap.resolution_breached_at else res
    return snap


OPEN_STATUSES_EXCLUDED = ("resolved", "closed", "cancelled")


async def recompute_open_tickets(
    db: AsyncSession, tenant_id: UUID, calendar_id: UUID, service_id: UUID | None = None, *, limit: int = 5000
) -> int:
    """After a holiday change, recompute deadlines of tickets that are still running and use this
    calendar (only tickets of `service_id` when the change is service-specific). Deadlines are
    always re-derived from the original creation time, recorded breaches are never undone."""
    stmt = (
        select(Ticket)
        .join(TicketSla, TicketSla.ticket_id == Ticket.ticket_id)
        .where(
            Ticket.tenant_id == tenant_id,
            TicketSla.calendar_id == calendar_id,
            Ticket.status.not_in(OPEN_STATUSES_EXCLUDED),
        )
        .limit(limit)
    )
    if service_id is not None:
        stmt = stmt.where(Ticket.service_id == service_id)
    tickets = list((await db.execute(stmt)).scalars().all())
    for t in tickets:
        await reassess_policy(db, t)
        await refresh_sla_results(db, t)
    return len(tickets)
