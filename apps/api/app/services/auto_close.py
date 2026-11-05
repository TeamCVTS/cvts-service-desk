"""Automatic closure of RESOLVED tickets with no requester response (decision: default 7 days,
configurable per tenant via `auto_close_days`, 0 disables; notice `auto_close_warning_hours`).

Flow per resolved ticket (rules are pure and tested in lifecycle_rules.auto_close_stage):
  1. at (closure date - notice): notify the requester (in-app + email outbox rows) and record
     `auto_close_warned_at` on the resolution cycle;
  2. only when the closure date has passed AND the full notice period has elapsed: close.
Closing stamps the cycle (`closed_reason='auto_closed'`); the resolution, the cycle history and the
whole timeline are preserved, and the ticket can be reopened within the reopening window.

Safe to run from several instances / on any schedule: a transaction-level advisory lock plus
FOR UPDATE SKIP LOCKED means each ticket is handled once.
"""
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import exists, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.models import CustomerContact, Notification, Tenant, TicketResolutionHistory
from app.models.ticket import Ticket, TicketActivity
from app.services import ticket_lifecycle
from app.services.lifecycle_rules import auto_close_config, auto_close_stage, reopen_window_days

log = logging.getLogger("cvts.auto_close")
UTC = timezone.utc
_LOCK_KEY = 0x43565453_01  # arbitrary constant: 'CVTS' + job id


def _aware(dt: datetime | None) -> datetime | None:
    return dt.astimezone(UTC) if dt is not None else None


async def _requester_responded(db: AsyncSession, t: Ticket, resolved_at: datetime) -> bool:
    """True if anyone on the requester's side (the requester contact, or any contact of the same
    customer) posted a public message after the resolution."""
    contact_users = select(CustomerContact.user_id).where(
        CustomerContact.tenant_id == t.tenant_id,
        CustomerContact.user_id.is_not(None),
        or_(
            CustomerContact.contact_id == t.requester_contact_id,
            (CustomerContact.customer_id == t.customer_id) if t.customer_id is not None else False,
        ),
    )
    return bool(
        (
            await db.execute(
                select(
                    exists().where(
                        TicketActivity.ticket_id == t.ticket_id,
                        TicketActivity.kind == "public",
                        TicketActivity.created_at > resolved_at,
                        TicketActivity.author_id.in_(contact_users),
                    )
                )
            )
        ).scalar()
    )


async def _warn(db: AsyncSession, t: Ticket, cycle: TicketResolutionHistory, cfg, settings: dict, now: datetime) -> None:
    close_at = _aware(cycle.resolved_at) + timedelta(days=cfg.days)
    close_at = max(close_at, now + timedelta(hours=cfg.warning_hours))  # a late warning still gives full notice
    cycle.auto_close_warned_at = now
    payload = {
        "ticket_id": str(t.ticket_id), "reference": t.reference, "title": t.title,
        "closes_at": close_at.isoformat(), "reopen_window_days": reopen_window_days(settings),
    }
    contact = None
    if t.requester_contact_id is not None:
        contact = (await db.execute(select(CustomerContact).where(CustomerContact.contact_id == t.requester_contact_id))).scalar_one_or_none()
    if contact is not None:
        if contact.user_id is not None:
            db.add(Notification(tenant_id=t.tenant_id, recipient_user_id=contact.user_id, recipient_email=contact.email,
                                channel="in_app", template="ticket_auto_close_warning", ticket_id=t.ticket_id, payload=payload))
        db.add(Notification(tenant_id=t.tenant_id, recipient_user_id=contact.user_id, recipient_email=contact.email,
                            channel="email", template="ticket_auto_close_warning", ticket_id=t.ticket_id, payload=payload))
    db.add(TicketActivity(
        tenant_id=t.tenant_id, ticket_id=t.ticket_id, kind="system", author_id=None,
        body=(f"Notice: this resolved ticket will be closed automatically on {close_at:%Y-%m-%d %H:%M} UTC "
              "unless the requester responds."),
    ))
    await AuditWriter(db).record(
        tenant_id=t.tenant_id, actor_id=None, entity_type="ticket", entity_id=t.ticket_id,
        action="auto_close_warning", after={"closes_at": close_at.isoformat(), "cycle": cycle.cycle_no},
    )


async def run_auto_close(db: AsyncSession, now: datetime | None = None, *, batch: int = 500) -> dict:
    """One pass. Returns {'warned': n, 'closed': n, 'skipped': 'locked'|None}. Commits itself."""
    now = now or datetime.now(UTC)
    got = (await db.execute(text("select pg_try_advisory_xact_lock(:k)"), {"k": _LOCK_KEY})).scalar()
    if not got:
        await db.rollback()
        return {"warned": 0, "closed": 0, "skipped": "locked"}

    rows = (
        await db.execute(
            select(Ticket, TicketResolutionHistory, Tenant.settings)
            .join(TicketResolutionHistory, TicketResolutionHistory.ticket_id == Ticket.ticket_id)
            .join(Tenant, Tenant.tenant_id == Ticket.tenant_id)
            .where(
                Ticket.status == "resolved",
                TicketResolutionHistory.reopened_at.is_(None),
                TicketResolutionHistory.closed_at.is_(None),
                TicketResolutionHistory.resolved_at.is_not(None),
            )
            .order_by(TicketResolutionHistory.resolved_at)
            .limit(batch)
            .with_for_update(of=Ticket, skip_locked=True)
        )
    ).all()

    warned = closed = 0
    for t, cycle, settings in rows:
        cfg = auto_close_config(settings)
        if not cfg.enabled:
            continue
        resolved_at = _aware(cycle.resolved_at)
        stage = auto_close_stage(
            status=t.status, resolved_at=resolved_at, warned_at=_aware(cycle.auto_close_warned_at), now=now, cfg=cfg,
            requester_responded=await _requester_responded(db, t, resolved_at) if resolved_at <= now else False,
        )
        if stage == "none":
            continue
        try:
            async with db.begin_nested():            # one bad ticket must not block the others
                if stage == "warn":
                    await _warn(db, t, cycle, cfg, settings, now)
                    warned += 1
                else:
                    await ticket_lifecycle.close_ticket(db, t, None, now, auto_days=cfg.days)
                    closed += 1
        except Exception:                            # noqa: BLE001 - logged, others continue
            log.exception("auto-close failed for ticket %s", t.ticket_id)
    await db.commit()
    return {"warned": warned, "closed": closed, "skipped": None}
