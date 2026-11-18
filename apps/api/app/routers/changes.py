from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import CurrentUser, require_tenant
from app.db import get_db
from app.models.change import ChangeDetail
from app.models.profile import ResolverGroup
from app.models.ticket import Ticket, TicketActivity
from app.schemas.change import (
    ChangeCreate,
    ChangeDetailOut,
    ChangeOut,
    ChangeStatusPatch,
    ChangeUpdate,
)
from app.services.change_workflow import (
    InvalidChangeTransition,
    validate_change_transition,
)
from app.services.sla_engine import create_ticket_sla

router = APIRouter(prefix="/changes", tags=["changes"])

AGENT_ROLES = {"agent", "tenant_admin", "platform_admin", "group_lead"}


def _is_agent(user: CurrentUser) -> bool:
    return bool(set(user.roles).intersection(AGENT_ROLES))


async def _next_ref(db: AsyncSession, tenant_id: UUID) -> int:
    result = await db.execute(
        text("select public.next_ticket_ref(:tid)"), {"tid": str(tenant_id)}
    )
    return int(result.scalar_one())


async def _get_change_for_user(
    db: AsyncSession, ticket_id: UUID, user: CurrentUser
) -> tuple[Ticket, ChangeDetail]:
    if not _is_agent(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Agents only")

    result = await db.execute(
        select(Ticket).where(
            Ticket.ticket_id == ticket_id,
            Ticket.tenant_id == user.tenant_id,
            Ticket.type == "change",
        )
    )
    ticket = result.scalar_one_or_none()
    if ticket is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Change not found")

    detail_result = await db.execute(
        select(ChangeDetail).where(ChangeDetail.ticket_id == ticket.ticket_id)
    )
    detail = detail_result.scalar_one_or_none()
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Change detail not found")
    return ticket, detail


async def _build_out(
    db: AsyncSession, ticket: Ticket, detail: ChangeDetail
) -> ChangeOut:
    group_name = None
    if ticket.group_id is not None:
        g = await db.execute(
            select(ResolverGroup.name).where(
                ResolverGroup.group_id == ticket.group_id,
                ResolverGroup.tenant_id == ticket.tenant_id,
            )
        )
        group_name = g.scalar_one_or_none()

    out = ChangeOut.model_validate(ticket)
    out.group_name = group_name
    out.change_detail = ChangeDetailOut.model_validate(detail)
    return out


@router.get("", response_model=list[ChangeOut])
async def list_changes(
    status_filter: str | None = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> list[ChangeOut]:
    if not _is_agent(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Agents only")

    stmt = select(Ticket).where(
        Ticket.tenant_id == user.tenant_id,
        Ticket.type == "change",
    )
    if status_filter:
        stmt = stmt.where(Ticket.status == status_filter)
    stmt = stmt.order_by(Ticket.created_at.desc())

    result = await db.execute(stmt)
    tickets = list(result.scalars().all())

    if not tickets:
        return []

    detail_result = await db.execute(
        select(ChangeDetail).where(
            ChangeDetail.ticket_id.in_([t.ticket_id for t in tickets])
        )
    )
    detail_map = {d.ticket_id: d for d in detail_result.scalars().all()}

    group_ids = {t.group_id for t in tickets if t.group_id is not None}
    group_names: dict[UUID, str] = {}
    if group_ids:
        g_result = await db.execute(
            select(ResolverGroup.group_id, ResolverGroup.name).where(
                ResolverGroup.group_id.in_(group_ids),
                ResolverGroup.tenant_id == user.tenant_id,
            )
        )
        group_names = {gid: name for gid, name in g_result.all()}

    out_list = []
    for t in tickets:
        d = detail_map.get(t.ticket_id)
        if d is None:
            continue
        o = ChangeOut.model_validate(t)
        o.group_name = group_names.get(t.group_id) if t.group_id else None
        o.change_detail = ChangeDetailOut.model_validate(d)
        out_list.append(o)
    return out_list


@router.get("/{ticket_id}", response_model=ChangeOut)
async def get_change(
    ticket_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> ChangeOut:
    ticket, detail = await _get_change_for_user(db, ticket_id, user)
    return await _build_out(db, ticket, detail)


@router.post("", response_model=ChangeOut, status_code=status.HTTP_201_CREATED)
async def create_change(
    payload: ChangeCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> ChangeOut:
    if not _is_agent(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Agents only")

    ref = await _next_ref(db, user.tenant_id)

    ticket = Ticket(
        tenant_id=user.tenant_id,
        reference=ref,
        type="change",
        title=payload.title,
        description=payload.description,
        status="new",
        priority=payload.priority,
        channel="agent",
        created_by=user.user_id,
        updated_by=user.user_id,
    )
    db.add(ticket)
    await db.flush()

    detail = ChangeDetail(
        tenant_id=user.tenant_id,
        ticket_id=ticket.ticket_id,
        reason=payload.reason,
        affected_service_id=payload.affected_service_id,
        planned_window_start=payload.planned_window_start,
        planned_window_end=payload.planned_window_end,
        risk=payload.risk,
        impact=payload.impact,
        implementation_plan=payload.implementation_plan,
        backout_plan=payload.backout_plan,
    )
    db.add(detail)
    await db.flush()

    db.add(
        TicketActivity(
            tenant_id=user.tenant_id,
            ticket_id=ticket.ticket_id,
            kind="system",
            author_id=user.user_id,
            body=f"Change request #{ref} created",
        )
    )

    await create_ticket_sla(db, ticket)

    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="ticket",
        entity_id=ticket.ticket_id,
        action="create_change",
        after={"reference": ref, "title": ticket.title, "reason": payload.reason},
    )
    await db.commit()
    await db.refresh(ticket)
    await db.refresh(detail)

    return await _build_out(db, ticket, detail)


@router.patch("/{ticket_id}", response_model=ChangeOut)
async def update_change(
    ticket_id: UUID,
    payload: ChangeUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> ChangeOut:
    ticket, detail = await _get_change_for_user(db, ticket_id, user)

    if ticket.status in ("received", "closed", "cancelled"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Cannot edit change in status '{ticket.status}'",
        )

    # Ticket fields
    if payload.title is not None:
        ticket.title = payload.title
    if payload.description is not None:
        ticket.description = payload.description
    if payload.priority is not None:
        ticket.priority = payload.priority

    # Change detail fields
    if payload.reason is not None:
        detail.reason = payload.reason
    if payload.affected_service_id is not None:
        detail.affected_service_id = payload.affected_service_id
    if payload.planned_window_start is not None:
        detail.planned_window_start = payload.planned_window_start
    if payload.planned_window_end is not None:
        detail.planned_window_end = payload.planned_window_end
    if payload.risk is not None:
        detail.risk = payload.risk
    if payload.impact is not None:
        detail.impact = payload.impact
    if payload.implementation_plan is not None:
        detail.implementation_plan = payload.implementation_plan
    if payload.backout_plan is not None:
        detail.backout_plan = payload.backout_plan

    ticket.updated_by = user.user_id
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="ticket",
        entity_id=ticket.ticket_id,
        action="update_change",
        after={"title": ticket.title, "priority": ticket.priority, "reason": detail.reason},
    )
    await db.commit()
    await db.refresh(ticket)
    await db.refresh(detail)

    return await _build_out(db, ticket, detail)


@router.patch("/{ticket_id}/status", response_model=ChangeOut)
async def change_status(
    ticket_id: UUID,
    payload: ChangeStatusPatch,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> ChangeOut:
    ticket, detail = await _get_change_for_user(db, ticket_id, user)

    try:
        validate_change_transition(ticket.status, payload.status)
    except InvalidChangeTransition as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))

    # Outcome required when marking 'received'
    if payload.status == "received" and not payload.outcome:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Outcome is required when marking a change as received",
        )

    # Reason required for cancellation
    if payload.status == "cancelled" and not payload.status_reason:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Cancellation reason is required",
        )

    before = {"status": ticket.status}
    ticket.status = payload.status
    ticket.updated_by = user.user_id
    now = datetime.now(timezone.utc)

    if payload.outcome:
        detail.outcome = payload.outcome
    if payload.status_reason:
        ticket.status_reason = payload.status_reason

    if payload.status == "closed":
        ticket.closed_at = now
    if payload.status == "cancelled":
        ticket.closed_at = now

    body = f"Change status: {before['status']} → {payload.status}"
    if payload.status_reason:
        body += f". Reason: {payload.status_reason}"

    db.add(
        TicketActivity(
            tenant_id=user.tenant_id,
            ticket_id=ticket.ticket_id,
            kind="system",
            author_id=user.user_id,
            body=body,
            before_value=before["status"],
            after_value=payload.status,
        )
    )

    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="ticket",
        entity_id=ticket.ticket_id,
        action="change_status",
        before=before,
        after={"status": ticket.status, "reason": payload.status_reason},
    )
    await db.commit()
    await db.refresh(ticket)
    await db.refresh(detail)

    return await _build_out(db, ticket, detail)