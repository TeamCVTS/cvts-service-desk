from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.db import get_db
from app.models import ServiceRequest, Ticket, TicketSla
from app.permissions import require_staff
from app.services.people import group_names, user_names
from app.services.sr_workflow import OPEN_STATUSES as SR_OPEN
from app.services.workflow import OPEN_STATUSES

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

AGE_BANDS = [("0-1 days", 0, 2), ("2-3 days", 2, 4), ("4-7 days", 4, 8), ("8-14 days", 8, 15), ("15+ days", 15, 10_000)]


@router.get("")
async def dashboard(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> dict:
    """Manager overview. Computed in Python over the tenant's recent tickets;
    fine for a few thousand rows, move to SQL views if volume grows."""
    now = datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)

    tickets = list(
        (await db.execute(select(Ticket).where(Ticket.tenant_id == user.tenant_id))).scalars()
    )
    slas = {
        s.ticket_id: s
        for s in (
            await db.execute(select(TicketSla).where(TicketSla.tenant_id == user.tenant_id))
        ).scalars()
    }
    open_t = [t for t in tickets if t.status in OPEN_STATUSES]

    def breached(t: Ticket) -> bool:
        s = slas.get(t.ticket_id)
        if s is None:
            return False
        resp = s.response_result == "breached" or (
            s.response_result == "running" and t.first_response_at is None and now > s.response_due_at
        )
        reso = s.resolution_result == "breached" or (
            s.resolution_result == "running" and now > s.resolution_due_at
        )
        return resp or reso

    by_status: dict[str, int] = {}
    for t in tickets:
        by_status[t.status] = by_status.get(t.status, 0) + 1
    by_priority: dict[str, int] = {}
    for t in open_t:
        by_priority[t.priority] = by_priority.get(t.priority, 0) + 1

    ages = {label: 0 for label, _, _ in AGE_BANDS}
    for t in open_t:
        days = (now - t.created_at).total_seconds() / 86400
        for label, lo, hi in AGE_BANDS:
            if lo <= days < hi:
                ages[label] += 1
                break

    # workload per agent and per group
    agent_counts: dict = {}
    group_counts: dict = {}
    for t in open_t:
        agent_counts[t.assignee_user_id] = agent_counts.get(t.assignee_user_id, 0) + 1
        group_counts[t.group_id] = group_counts.get(t.group_id, 0) + 1
    names = await user_names(db, user.tenant_id, [k for k in agent_counts if k])
    gnames = await group_names(db, user.tenant_id, [k for k in group_counts if k])

    sla_done = [s for s in slas.values() if s.resolution_result in ("met", "breached")]
    met = sum(1 for s in sla_done if s.resolution_result == "met")

    reqs = list(
        (
            await db.execute(select(ServiceRequest).where(ServiceRequest.tenant_id == user.tenant_id))
        ).scalars()
    )
    sr_by_status: dict[str, int] = {}
    for r in reqs:
        sr_by_status[r.status] = sr_by_status.get(r.status, 0) + 1

    return {
        "tickets": {
            "open": len(open_t),
            "unassigned": sum(1 for t in open_t if t.assignee_user_id is None),
            "mine": sum(1 for t in open_t if t.assignee_user_id == user.user_id),
            "breached": sum(1 for t in open_t if breached(t)),
            "created_7d": sum(1 for t in tickets if t.created_at >= week_ago),
            "resolved_7d": sum(1 for t in tickets if t.resolved_at and t.resolved_at >= week_ago),
            "by_status": by_status,
            "by_priority": by_priority,
            "age_bands": [{"label": k, "count": v} for k, v in ages.items()],
            "sla_resolution_met_pct": round(100 * met / len(sla_done)) if sla_done else None,
            "by_agent": sorted(
                [
                    {"user_id": str(k) if k else None, "name": names.get(k, "Unassigned"), "open": v}
                    for k, v in agent_counts.items()
                ],
                key=lambda x: -x["open"],
            ),
            "by_group": sorted(
                [
                    {"group_id": str(k) if k else None, "name": gnames.get(k, "No group"), "open": v}
                    for k, v in group_counts.items()
                ],
                key=lambda x: -x["open"],
            ),
        },
        "requests": {
            "open": sum(1 for r in reqs if r.status in SR_OPEN),
            "awaiting_approval": sr_by_status.get("pending_approval", 0),
            "to_start": sr_by_status.get("submitted", 0) + sr_by_status.get("approved", 0),
            "in_fulfilment": sr_by_status.get("in_fulfilment", 0),
            "mine": sum(1 for r in reqs if r.status in SR_OPEN and r.assignee_user_id == user.user_id),
            "by_status": sr_by_status,
        },
    }
