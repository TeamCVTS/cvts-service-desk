from datetime import datetime, timedelta, timezone
import csv
from io import StringIO
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status as http_status
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.permissions import require_staff
from app.db import get_db
from app.models.customer import CustomerOrganisation
from app.models.knowledge import ArticleFeedback, KnowledgeArticle
from app.models.profile import ResolverGroup
from app.models.service import Service
from app.models.sla import TicketSla
from app.models.ticket import Ticket
from app.schemas.dashboard import (
    AgeBand,
    DashboardFilters,
    DashboardSummary,
    FilterOptions,
    GroupWorkload,
    KnowledgeMetric,
    RecentTicket,
    SlaMetric,
    VolumeMetric,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

AGENT_ROLES = {"agent", "tenant_admin", "platform_admin", "group_lead"}
OPEN_STATUSES = (
    "new",
    "triage",
    "pending_approval",
    "in_progress",
    "waiting_on_requester",
    "waiting_on_third_party",
)


def _is_agent(user: CurrentUser) -> bool:
    return bool(set(user.roles).intersection(AGENT_ROLES))


@router.get("/summary", response_model=DashboardSummary)
async def summary(
    period_days: int | None = Query(default=None, ge=1, le=3650),
    customer_id: UUID | None = Query(default=None),
    group_id: UUID | None = Query(default=None),
    service_id: UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> DashboardSummary:
    if not _is_agent(user):
        raise HTTPException(http_status.HTTP_403_FORBIDDEN, "Agents only")

    now = datetime.now(timezone.utc)
    tenant_id = user.tenant_id
    week_ago = now - timedelta(days=7)
    period_start = now - timedelta(days=period_days) if period_days else None

    # Build a common ticket filter for the current scope
    def scoped(stmt):
        stmt = stmt.where(Ticket.tenant_id == tenant_id)
        if period_start is not None:
            stmt = stmt.where(Ticket.created_at >= period_start)
        if customer_id is not None:
            stmt = stmt.where(Ticket.customer_id == customer_id)
        if group_id is not None:
            stmt = stmt.where(Ticket.group_id == group_id)
        if service_id is not None:
            stmt = stmt.where(Ticket.service_id == service_id)
        return stmt

    # ---------- volume ----------
    open_total = int(
        (
            await db.execute(
                scoped(
                    select(func.count(Ticket.ticket_id)).where(
                        Ticket.status.in_(OPEN_STATUSES)
                    )
                )
            )
        ).scalar_one()
        or 0
    )

    new_this_week = int(
        (
            await db.execute(
                scoped(
                    select(func.count(Ticket.ticket_id)).where(
                        Ticket.created_at >= week_ago
                    )
                )
            )
        ).scalar_one()
        or 0
    )

    resolved_this_week = int(
        (
            await db.execute(
                scoped(
                    select(func.count(Ticket.ticket_id)).where(
                        Ticket.resolved_at.isnot(None),
                        Ticket.resolved_at >= week_ago,
                    )
                )
            )
        ).scalar_one()
        or 0
    )

    closed_this_week = int(
        (
            await db.execute(
                scoped(
                    select(func.count(Ticket.ticket_id)).where(
                        Ticket.closed_at.isnot(None),
                        Ticket.closed_at >= week_ago,
                    )
                )
            )
        ).scalar_one()
        or 0
    )

    reopened_this_week = int(
        (
            await db.execute(
                scoped(
                    select(func.count(Ticket.ticket_id)).where(
                        Ticket.reopened_count > 0,
                        Ticket.updated_at >= week_ago,
                    )
                )
            )
        ).scalar_one()
        or 0
    )

    resolution_rows = await db.execute(
        scoped(
            select(
                func.extract(
                    "epoch", Ticket.resolved_at - Ticket.created_at
                ) / 3600.0
            ).where(Ticket.resolved_at.isnot(None))
        )
    )
    durations = [float(r[0]) for r in resolution_rows.all() if r[0] is not None]
    avg_resolution: float | None = None
    median_resolution: float | None = None
    if durations:
        avg_resolution = round(sum(durations) / len(durations), 2)
        s = sorted(durations)
        mid = len(s) // 2
        median_resolution = round(
            s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2,
            2,
        )

    volume = VolumeMetric(
        open_total=open_total,
        new_this_week=new_this_week,
        resolved_this_week=resolved_this_week,
        closed_this_week=closed_this_week,
        reopened_this_week=reopened_this_week,
        avg_resolution_hours=avg_resolution,
        median_resolution_hours=median_resolution,
    )

    # ---------- SLA ----------
    sla_stmt = (
        select(
            func.count(TicketSla.ticket_sla_id),
            func.sum(case((TicketSla.response_result == "met", 1), else_=0)),
            func.sum(case((TicketSla.response_result == "breached", 1), else_=0)),
            func.sum(case((TicketSla.response_result == "running", 1), else_=0)),
            func.sum(case((TicketSla.resolution_result == "met", 1), else_=0)),
            func.sum(case((TicketSla.resolution_result == "breached", 1), else_=0)),
            func.sum(case((TicketSla.resolution_result == "running", 1), else_=0)),
        )
        .select_from(TicketSla)
        .join(Ticket, Ticket.ticket_id == TicketSla.ticket_id)
        .where(TicketSla.tenant_id == tenant_id)
    )
    if period_start is not None:
        sla_stmt = sla_stmt.where(Ticket.created_at >= period_start)
    if customer_id is not None:
        sla_stmt = sla_stmt.where(Ticket.customer_id == customer_id)
    if group_id is not None:
        sla_stmt = sla_stmt.where(Ticket.group_id == group_id)
    if service_id is not None:
        sla_stmt = sla_stmt.where(Ticket.service_id == service_id)

    sla_row = (await db.execute(sla_stmt)).one()
    sla = SlaMetric(
        total_with_sla=int(sla_row[0] or 0),
        response_met=int(sla_row[1] or 0),
        response_breached=int(sla_row[2] or 0),
        response_running=int(sla_row[3] or 0),
        resolution_met=int(sla_row[4] or 0),
        resolution_breached=int(sla_row[5] or 0),
        resolution_running=int(sla_row[6] or 0),
    )

    # ---------- age bands ----------
    age_counts = [0, 0, 0, 0, 0]
    open_created = await db.execute(
        scoped(
            select(Ticket.created_at).where(Ticket.status.in_(OPEN_STATUSES))
        )
    )
    for (created,) in open_created.all():
        if created is None:
            continue
        age_days = (now - created).days
        if age_days <= 1:
            age_counts[0] += 1
        elif age_days <= 3:
            age_counts[1] += 1
        elif age_days <= 7:
            age_counts[2] += 1
        elif age_days <= 14:
            age_counts[3] += 1
        else:
            age_counts[4] += 1

    age_bands = [
        AgeBand(label="0–1 days", count=age_counts[0]),
        AgeBand(label="2–3 days", count=age_counts[1]),
        AgeBand(label="4–7 days", count=age_counts[2]),
        AgeBand(label="8–14 days", count=age_counts[3]),
        AgeBand(label="15+ days", count=age_counts[4]),
    ]

    # ---------- group workload ----------
    groups_stmt = select(ResolverGroup.group_id, ResolverGroup.name).where(
        ResolverGroup.tenant_id == tenant_id,
        ResolverGroup.is_active.is_(True),
    )
    if group_id is not None:
        groups_stmt = groups_stmt.where(ResolverGroup.group_id == group_id)
    groups = (await db.execute(groups_stmt.order_by(ResolverGroup.name))).all()

    group_workload: list[GroupWorkload] = []
    for g_id, g_name in groups:
        open_g = int(
            (
                await db.execute(
                    scoped(
                        select(func.count(Ticket.ticket_id)).where(
                            Ticket.group_id == g_id,
                            Ticket.status.in_(OPEN_STATUSES),
                        )
                    )
                )
            ).scalar_one()
            or 0
        )
        unassigned_g = int(
            (
                await db.execute(
                    scoped(
                        select(func.count(Ticket.ticket_id)).where(
                            Ticket.group_id == g_id,
                            Ticket.assignee_user_id.is_(None),
                            Ticket.status.in_(OPEN_STATUSES),
                        )
                    )
                )
            ).scalar_one()
            or 0
        )
        group_workload.append(
            GroupWorkload(
                group_id=g_id,
                group_name=g_name,
                open_count=open_g,
                unassigned_count=unassigned_g,
            )
        )

    # ---------- needs attention ----------
    attention_stmt = (
        select(Ticket)
        .where(Ticket.status.in_(OPEN_STATUSES))
        .where(
            (Ticket.assignee_user_id.is_(None))
            | (Ticket.priority.in_(("urgent", "high")))
        )
    )
    attention_stmt = scoped(attention_stmt)
    attention_result = await db.execute(
        attention_stmt.order_by(Ticket.created_at.asc()).limit(5)
    )
    needs_attention = [
        RecentTicket(
            ticket_id=t.ticket_id,
            reference=t.reference,
            title=t.title,
            status=t.status,
            priority=t.priority,
            created_at=t.created_at,
        )
        for t in attention_result.scalars().all()
    ]

    # ---------- knowledge metrics ----------
    def ka_count(status_value):
        return select(func.count(KnowledgeArticle.article_id)).where(
            KnowledgeArticle.tenant_id == tenant_id,
            KnowledgeArticle.status == status_value,
        )

    published_count = int(
        (await db.execute(ka_count("published"))).scalar_one() or 0
    )
    draft_count = int(
        (await db.execute(ka_count("draft"))).scalar_one() or 0
    )
    in_review_count = int(
        (await db.execute(ka_count("in_review"))).scalar_one() or 0
    )
    retired_count = int(
        (await db.execute(ka_count("retired"))).scalar_one() or 0
    )

    fb_stmt = select(
        func.count(ArticleFeedback.feedback_id),
        func.sum(case((ArticleFeedback.helpful.is_(True), 1), else_=0)),
    ).where(ArticleFeedback.tenant_id == tenant_id)
    fb_row = (await db.execute(fb_stmt)).one()
    total_fb = int(fb_row[0] or 0)
    total_helpful = int(fb_row[1] or 0)
    total_not_helpful = total_fb - total_helpful

    knowledge = KnowledgeMetric(
        published_articles=published_count,
        draft_articles=draft_count,
        in_review_articles=in_review_count,
        retired_articles=retired_count,
        total_feedback_helpful=total_helpful,
        total_feedback_not_helpful=total_not_helpful,
    )

    # ---------- filter options (always all in tenant) ----------
    customers_rows = (
        await db.execute(
            select(
                CustomerOrganisation.customer_id, CustomerOrganisation.name
            )
            .where(
                CustomerOrganisation.tenant_id == tenant_id,
                CustomerOrganisation.status == "active",
            )
            .order_by(CustomerOrganisation.name)
        )
    ).all()
    groups_all_rows = (
        await db.execute(
            select(ResolverGroup.group_id, ResolverGroup.name)
            .where(
                ResolverGroup.tenant_id == tenant_id,
                ResolverGroup.is_active.is_(True),
            )
            .order_by(ResolverGroup.name)
        )
    ).all()
    services_rows = (
        await db.execute(
            select(Service.service_id, Service.name)
            .where(
                Service.tenant_id == tenant_id,
                Service.is_active.is_(True),
            )
            .order_by(Service.name)
        )
    ).all()

    filter_options = FilterOptions(
        customers=[{"id": str(cid), "name": cname} for cid, cname in customers_rows],
        groups=[{"id": str(gid), "name": gname} for gid, gname in groups_all_rows],
        services=[{"id": str(sid), "name": sname} for sid, sname in services_rows],
    )

    applied_filters = DashboardFilters(
        period_days=period_days,
        customer_id=customer_id,
        group_id=group_id,
        service_id=service_id,
    )

    return DashboardSummary(
        volume=volume,
        sla=sla,
        age_bands=age_bands,
        group_workload=group_workload,
        needs_attention=needs_attention,
        knowledge=knowledge,
        filter_options=filter_options,
        applied_filters=applied_filters,
        computed_at=now,
    )

@router.get("/export/tickets")
async def export_tickets(
    status_filter: str | None = Query(default=None, alias="status"),
    customer_id: UUID | None = Query(default=None),
    group_id: UUID | None = Query(default=None),
    service_id: UUID | None = Query(default=None),
    period_days: int | None = Query(default=None, ge=1, le=3650),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> dict:
    if not _is_agent(user):
        raise HTTPException(http_status.HTTP_403_FORBIDDEN, "Agents only")

    stmt = select(Ticket).where(Ticket.tenant_id == user.tenant_id)
    if status_filter:
        stmt = stmt.where(Ticket.status == status_filter)
    if customer_id:
        stmt = stmt.where(Ticket.customer_id == customer_id)
    if group_id:
        stmt = stmt.where(Ticket.group_id == group_id)
    if service_id:
        stmt = stmt.where(Ticket.service_id == service_id)
    stmt = stmt.order_by(Ticket.created_at.desc())

    period_start = datetime.now(timezone.utc) - timedelta(days=period_days) if period_days else None
    if period_start is not None:
        stmt = stmt.where(Ticket.created_at >= period_start)
    stmt = stmt.order_by(Ticket.created_at.desc())

    result = await db.execute(stmt)
    tickets = list(result.scalars().all())

    def safe_cell(value):
        text_value = "" if value is None else str(value)
        # Prevent spreadsheet formula execution when a CSV is opened in Excel.
        if text_value.lstrip().startswith(("=", "+", "-", "@")):
            text_value = "'" + text_value
        return text_value

    output = StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow([
        "Reference", "Title", "Type", "Status", "Priority", "Requester",
        "Requester Email", "Created", "Resolved", "Reopened count",
    ])
    for ticket in tickets:
        writer.writerow([
            safe_cell(f"#{ticket.reference}"),
            safe_cell(ticket.title),
            safe_cell(ticket.type),
            safe_cell(ticket.status),
            safe_cell(ticket.priority),
            safe_cell(ticket.requester_name),
            safe_cell(ticket.requester_email),
            safe_cell(ticket.created_at.isoformat() if ticket.created_at else ""),
            safe_cell(ticket.resolved_at.isoformat() if ticket.resolved_at else ""),
            safe_cell(ticket.reopened_count),
        ])

    return {"csv": output.getvalue(), "count": len(tickets)}
