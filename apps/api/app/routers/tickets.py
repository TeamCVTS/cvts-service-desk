"""Ticket endpoints.

Every route resolves a database-verified Principal, then applies the record-level
scope in app.authz (requester: own; customer_manager: associated customers; agent /
group_lead: their active groups; tenant_admin or explicit grant: whole tenant).
Out-of-scope, cross-tenant and non-existent tickets all return the same 404.
"""
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import get_principal
from app.authz import access
from app.authz.access import ticket_scope
from app.authz.principal import Principal
from app.authz.roles import P
from app.db import get_db
from app.models import (
    CustomerContact,
    CustomerOrganisation,
    GroupMember,
    ResolverGroup,
    TicketResolutionHistory,
)
from app.models.sla import TicketSla
from app.models.ticket import Ticket, TicketActivity
from app.permissions import require_permission
from app.schemas.ticket import (
    ActivityCreate,
    ActivityOut,
    ResolutionCycleOut,
    TicketAssignPatch,
    TicketCreate,
    TicketOut,
    TicketStatusPatch,
    TicketTransfer,
)
from app.services import sla_engine, ticket_lifecycle
from app.services.db_errors import translate_db_error
from app.services.lifecycle_rules import LifecycleError, check_client_transition
from app.services.ticket_access import facts_of, fetch_ticket, scope_clause
from app.services.workflow import InvalidTransition, validate_transition

router = APIRouter(prefix="/tickets", tags=["tickets"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _next_ref(db: AsyncSession, tenant_id: UUID) -> int:
    result = await db.execute(text("select public.next_ticket_ref(:tid)"), {"tid": str(tenant_id)})
    return int(result.scalar_one())


def _ticket_to_out(ticket: Ticket, sla: TicketSla | None) -> TicketOut:
    out = TicketOut.model_validate(ticket)
    if sla is not None:
        out.response_due_at = sla.response_due_at
        out.resolution_due_at = sla.resolution_due_at
        out.response_result = sla.response_result
        out.resolution_result = sla.resolution_result
    return out


async def _out(db: AsyncSession, t: Ticket) -> TicketOut:
    sla = (await db.execute(select(TicketSla).where(TicketSla.ticket_id == t.ticket_id))).scalar_one_or_none()
    return _ticket_to_out(t, sla)


@router.get("", response_model=list[TicketOut])
async def list_tickets(
    status_filter: str | None = Query(default=None, alias="status"),
    mine: bool = Query(default=False),
    group_id: UUID | None = Query(default=None),
    unassigned: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(get_principal),
) -> list[TicketOut]:
    # Scope is applied in SQL: rows outside it are never loaded.
    stmt = select(Ticket).where(scope_clause(ticket_scope(p)))
    if mine:
        stmt = stmt.where(Ticket.assignee_user_id == p.user_id)
    if unassigned:
        stmt = stmt.where(Ticket.assignee_user_id.is_(None))
    if group_id:
        stmt = stmt.where(Ticket.group_id == group_id)  # narrows within scope, never widens
    if status_filter:
        stmt = stmt.where(Ticket.status == status_filter)
    stmt = stmt.order_by(Ticket.created_at.desc()).limit(limit).offset(offset)
    tickets = list((await db.execute(stmt)).scalars().all())
    if not tickets:
        return []
    sla_rows = await db.execute(select(TicketSla).where(TicketSla.ticket_id.in_([t.ticket_id for t in tickets])))
    sla_map = {s.ticket_id: s for s in sla_rows.scalars().all()}
    return [_ticket_to_out(t, sla_map.get(t.ticket_id)) for t in tickets]


@router.post("", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    payload: TicketCreate,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TICKETS_CREATE_OWN, P.TICKETS_CREATE_FOR_CUSTOMER, any_of=True)),
) -> TicketOut:
    now = _now()
    requester_name = requester_email = requester_phone = None
    staff = p.has(P.TICKETS_CREATE_FOR_CUSTOMER)

    if staff:
        channel = "agent"
        customer_id, contact_id = payload.customer_id, payload.requester_contact_id
        if contact_id is not None:
            c = (
                await db.execute(
                    select(CustomerContact).where(
                        CustomerContact.contact_id == contact_id, CustomerContact.tenant_id == p.tenant_id
                    )
                )
            ).scalar_one_or_none()
            if c is None:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Contact not found")
            if customer_id is not None and c.customer_id != customer_id:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Contact does not belong to that customer")
            customer_id = c.customer_id
            requester_name, requester_email, requester_phone = c.name, c.email, c.phone
        if customer_id is not None:
            cust = (
                await db.execute(
                    select(CustomerOrganisation).where(
                        CustomerOrganisation.customer_id == customer_id, CustomerOrganisation.tenant_id == p.tenant_id
                    )
                )
            ).scalar_one_or_none()
            if cust is None:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Customer not found")
            if cust.status != "active":
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Customer is inactive")
    else:
        channel = "portal"
        if p.contact_id is None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is not linked to a customer contact")
        # A client can only raise tickets for themselves; any other target is refused, not overridden.
        if payload.customer_id not in (None, p.contact_customer_id) or payload.requester_contact_id not in (None, p.contact_id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Tickets can only be raised for your own organisation and contact")
        if payload.group_id is not None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Clients cannot choose a resolver group")
        contact = (
            await db.execute(select(CustomerContact).where(CustomerContact.contact_id == p.contact_id))
        ).scalar_one()
        customer_id, contact_id = p.contact_customer_id, p.contact_id
        requester_name, requester_email, requester_phone = contact.name, contact.email, contact.phone

    # Routing: triage group by default; staff may route to a group they are allowed to use.
    if payload.group_id is not None:
        g = (
            await db.execute(
                select(ResolverGroup).where(
                    ResolverGroup.group_id == payload.group_id,
                    ResolverGroup.tenant_id == p.tenant_id,
                    ResolverGroup.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if g is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Group not found")
        if not (p.has(P.TICKETS_READ_ALL) or g.group_id in p.group_ids):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You cannot route tickets to that group")
        group_id = g.group_id
    else:
        triage = (
            await db.execute(
                select(ResolverGroup.group_id).where(
                    ResolverGroup.tenant_id == p.tenant_id,
                    ResolverGroup.is_triage.is_(True),
                    ResolverGroup.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if triage is None:
            raise HTTPException(status.HTTP_409_CONFLICT, "Tenant has no active triage group configured")
        group_id = triage

    ref = await _next_ref(db, p.tenant_id)
    ticket = Ticket(
        tenant_id=p.tenant_id, reference=ref, type=payload.type, title=payload.title,
        description=payload.description, status="new", priority=payload.priority, channel=channel,
        customer_id=customer_id, requester_contact_id=contact_id, group_id=group_id,
        requester_name=requester_name, requester_email=requester_email, requester_phone=requester_phone,
        created_by=p.user_id, updated_by=p.user_id,
    )
    db.add(ticket)
    try:
        await db.flush()  # DB trigger opens resolution cycle 1; composite FKs enforce tenant consistency
        await sla_engine.create_ticket_sla(db, ticket)
        db.add(TicketActivity(
            tenant_id=p.tenant_id, ticket_id=ticket.ticket_id, kind="system", author_id=p.user_id,
            body=f"Ticket #{ref} created via {channel}",
        ))
        await AuditWriter(db).record(
            tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="ticket", entity_id=ticket.ticket_id,
            action="create", after={"reference": ref, "title": ticket.title, "channel": channel, "group_id": str(group_id)},
        )
        await db.commit()
    except DBAPIError as e:
        await db.rollback()
        raise translate_db_error(e)
    await db.refresh(ticket)
    return await _out(db, ticket)


@router.get("/{ticket_id}", response_model=TicketOut)
async def get_ticket(
    ticket_id: UUID, db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)
) -> TicketOut:
    return await _out(db, await fetch_ticket(db, p, ticket_id))


@router.patch("/{ticket_id}/status", response_model=TicketOut)
async def change_status(
    ticket_id: UUID,
    payload: TicketStatusPatch,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(get_principal),
) -> TicketOut:
    t = await fetch_ticket(db, p, ticket_id, for_update=True)
    prev, target, now = t.status, payload.status, _now()
    try:
        validate_transition(prev, target)
    except InvalidTransition as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))

    reopening = prev in ("resolved", "closed") and target == "in_progress"
    try:
        if not access.can_update_ticket(p, facts_of(t)):
            # CLIENT path: confirm or dispute/reopen only.
            if not p.has(P.TICKETS_CONFIRM_RESOLUTION):
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
            check_client_transition(prev, target)
            if reopening:
                await ticket_lifecycle.reopen_ticket(
                    db, t, p.user_id, payload.status_reason, now, can_override_window=p.has(P.TICKETS_REOPEN_OVERRIDE)
                )
            else:
                await ticket_lifecycle.close_ticket(db, t, p.user_id, now, confirmed_by_requester=True)
        elif target == "resolved":
            if not p.has(P.TICKETS_RESOLVE):
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
            await ticket_lifecycle.resolve_ticket(db, t, p.user_id, payload.resolution_summary, now)
        elif reopening:
            if not p.has(P.TICKETS_REOPEN):
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
            await ticket_lifecycle.reopen_ticket(
                db, t, p.user_id, payload.status_reason, now, can_override_window=p.has(P.TICKETS_REOPEN_OVERRIDE)
            )
        elif target == "closed":
            await ticket_lifecycle.close_ticket(db, t, p.user_id, now, confirmed_by_requester=False)
        else:
            t.status, t.updated_by = target, p.user_id
            if payload.status_reason is not None:
                t.status_reason = payload.status_reason
            await db.flush()
            await sla_engine.on_status_change(db, t, prev, target, now)
            body = f"Status changed from {prev} to {target}" + (f". Reason: {payload.status_reason}" if payload.status_reason else "")
            db.add(TicketActivity(
                tenant_id=p.tenant_id, ticket_id=t.ticket_id, kind="system", author_id=p.user_id,
                body=body, before_value=prev, after_value=target,
            ))
            await AuditWriter(db).record(
                tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="ticket", entity_id=t.ticket_id,
                action="status_change", before={"status": prev}, after={"status": target, "reason": payload.status_reason},
            )
        await sla_engine.refresh_sla_results(db, t)
        await db.commit()
    except LifecycleError as e:
        await db.rollback()
        raise HTTPException(e.status_code, e.detail)
    except DBAPIError as e:
        await db.rollback()
        raise translate_db_error(e)
    except HTTPException:
        await db.rollback()
        raise
    await db.refresh(t)
    return await _out(db, t)


@router.patch("/{ticket_id}/assignee", response_model=TicketOut)
async def assign(
    ticket_id: UUID,
    payload: TicketAssignPatch,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TICKETS_ASSIGN_SELF, P.TICKETS_ASSIGN_OTHERS, any_of=True)),
) -> TicketOut:
    t = await fetch_ticket(db, p, ticket_id, for_update=True)
    if not access.can_assign(p, facts_of(t), payload.assignee_user_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You may only assign tickets to yourself")
    if payload.assignee_user_id is not None:
        if t.group_id is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Ticket has no resolver group")
        member = (
            await db.execute(
                select(GroupMember.group_member_id).where(
                    GroupMember.tenant_id == p.tenant_id, GroupMember.group_id == t.group_id,
                    GroupMember.user_id == payload.assignee_user_id, GroupMember.is_active.is_(True),
                )
            )
        ).first()
        if member is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Assignee must be an active member of the ticket's group")

    before = {"assignee_user_id": str(t.assignee_user_id) if t.assignee_user_id else None}
    t.assignee_user_id, t.updated_by = payload.assignee_user_id, p.user_id
    after = {"assignee_user_id": str(payload.assignee_user_id) if payload.assignee_user_id else None}
    db.add(TicketActivity(
        tenant_id=p.tenant_id, ticket_id=t.ticket_id, kind="system", author_id=p.user_id,
        body="Assignee updated", before_value=before["assignee_user_id"], after_value=after["assignee_user_id"],
    ))
    await AuditWriter(db).record(
        tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="ticket", entity_id=t.ticket_id,
        action="assign", before=before, after=after,
    )
    try:
        await db.commit()
    except DBAPIError as e:
        await db.rollback()
        raise translate_db_error(e)
    await db.refresh(t)
    return await _out(db, t)


@router.post("/{ticket_id}/transfer", response_model=TicketOut)
async def transfer(
    ticket_id: UUID,
    payload: TicketTransfer,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TICKETS_TRANSFER)),
) -> TicketOut:
    t = await fetch_ticket(db, p, ticket_id, for_update=True)
    if not access.can_transfer(p, facts_of(t)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
    try:
        await ticket_lifecycle.transfer_ticket(db, t, p.user_id, payload.group_id, payload.reason, _now())
        await db.commit()
    except DBAPIError as e:
        await db.rollback()
        raise translate_db_error(e)
    except HTTPException:
        await db.rollback()
        raise
    await db.refresh(t)
    # NB: after a transfer the caller may no longer be in scope; the response is built from the committed row.
    return await _out(db, t)


@router.get("/{ticket_id}/resolution-history", response_model=list[ResolutionCycleOut])
async def resolution_history(
    ticket_id: UUID,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(get_principal),
) -> list[TicketResolutionHistory]:
    await fetch_ticket(db, p, ticket_id)
    rows = await db.execute(
        select(TicketResolutionHistory)
        .where(TicketResolutionHistory.ticket_id == ticket_id, TicketResolutionHistory.tenant_id == p.tenant_id)
        .order_by(TicketResolutionHistory.cycle_no)
    )
    return list(rows.scalars().all())


@router.get("/{ticket_id}/activities", response_model=list[ActivityOut])
async def list_activities(
    ticket_id: UUID, db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)
) -> list[ActivityOut]:
    t = await fetch_ticket(db, p, ticket_id)
    kinds = access.visible_activity_kinds(p, facts_of(t))
    rows = await db.execute(
        select(TicketActivity)
        .where(
            TicketActivity.ticket_id == ticket_id, TicketActivity.tenant_id == p.tenant_id,
            TicketActivity.kind.in_(kinds),
        )
        .order_by(TicketActivity.created_at.asc())
    )
    out = [ActivityOut.model_validate(a) for a in rows.scalars().all()]
    if not p.has(P.TICKETS_INTERNAL_READ):
        # before/after values carry internal identifiers (e.g. assignee ids): staff-only.
        for a in out:
            a.before_value = a.after_value = None
    return out


@router.post("/{ticket_id}/activities", response_model=ActivityOut, status_code=status.HTTP_201_CREATED)
async def add_activity(
    ticket_id: UUID,
    payload: ActivityCreate,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(get_principal),
) -> TicketActivity:
    t = await fetch_ticket(db, p, ticket_id, for_update=True)
    facts = facts_of(t)
    allowed = access.can_write_internal(p, facts) if payload.kind == "internal" else access.can_reply_public(p, facts)
    if not allowed:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")

    activity = TicketActivity(
        tenant_id=p.tenant_id, ticket_id=t.ticket_id, kind=payload.kind,
        author_id=p.user_id, author_name=p.email, body=payload.body,
    )
    db.add(activity)
    # First response = a HUMAN staff public reply. Requester replies, internal notes and
    # automatic acknowledgements never count.
    if payload.kind == "public" and t.first_response_at is None and p.has(P.TICKETS_INTERNAL_WRITE):
        t.first_response_at = _now()
        await db.flush()
        await sla_engine.refresh_sla_results(db, t)
    await db.commit()
    await db.refresh(activity)
    return activity
