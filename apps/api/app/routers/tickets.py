from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks 
from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import CurrentUser, require_tenant
from app.db import get_db
from app.models.customer import CustomerContact, CustomerOrganisation
from app.models.profile import ResolverGroup
from app.models.sla import TicketSla
from app.models.tenant import TenantMembership
from app.models.ticket import Ticket, TicketActivity
from app.models import Service
from app.permissions import STAFF_ROLES, require_staff

from app.config import get_settings
from app.audit import AuditWriter
from fastapi import HTTPException, status

from app.schemas.ticket import (
    ActivityCreate,
    ActivityOut,
    TicketAssignPatch,
    TicketCreate,
    TicketOut,
    TicketPatch,
    TicketStatusPatch,
)
from app.services.contacts import get_contact_link
from app.services.priority_matrix import resolve_priority
from app.services.people import customer_names, group_names, user_names
from app.services.sla_engine import create_ticket_sla, reapply_policy, refresh_sla_results
from app.services.workflow import (
    OPEN_STATUSES,
    REASON_REQUIRED,
    InvalidTransition,
    allowed_next,
    validate_transition,
    CUSTOMER_TRANSITIONS,
)
from app.services.notifications import (
    build_ticket_assigned_emails,
    build_ticket_created_emails,
    build_ticket_public_reply_emails,
    build_ticket_resolved_emails,
    build_ticket_routed_emails,
    resolve_group_emails,
    resolve_user_email,
    send_batch,
)

from app.schemas.assistant import TicketSuggestion
from app.services.assistant import suggest as assistant_suggest
from app.services.retrieval import gather_ticket_context

router = APIRouter(prefix="/tickets", tags=["tickets"])


# ------------------------------------------------------------------ helpers
async def _next_ref(db: AsyncSession, tenant_id: UUID) -> int:
    result = await db.execute(
        text("select public.next_ticket_ref(:tid)"), {"tid": str(tenant_id)}
    )
    return int(result.scalar_one())


async def _to_outs(
    db: AsyncSession, user: CurrentUser, tickets: list[Ticket]
) -> list[TicketOut]:
    if not tickets:
        return []
    sla_rows = await db.execute(
        select(TicketSla).where(TicketSla.ticket_id.in_([t.ticket_id for t in tickets]))
    )
    sla_map = {s.ticket_id: s for s in sla_rows.scalars().all()}
    assignees = await user_names(db, user.tenant_id, [t.assignee_user_id for t in tickets])
    groups = await group_names(db, user.tenant_id, [t.group_id for t in tickets])
    customers = await customer_names(db, user.tenant_id, [t.customer_id for t in tickets])

    outs = []
    for t in tickets:
        out = TicketOut.model_validate(t)
        sla = sla_map.get(t.ticket_id)
        if sla is not None:
            out.response_due_at = sla.response_due_at
            out.resolution_due_at = sla.resolution_due_at
            out.response_result = sla.response_result
            out.resolution_result = sla.resolution_result
        out.assignee_name = assignees.get(t.assignee_user_id)
        out.group_name = groups.get(t.group_id)
        out.customer_name = customers.get(t.customer_id)
        out.allowed_next = allowed_next(t.status, customer=user.is_customer)
        outs.append(out)
    return outs


async def _get_ticket_for_user(
    db: AsyncSession, ticket_id: UUID, user: CurrentUser
) -> Ticket:
    result = await db.execute(
        select(Ticket).where(
            Ticket.ticket_id == ticket_id, Ticket.tenant_id == user.tenant_id
        )
    )
    t = result.scalar_one_or_none()
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")

    if user.is_customer:
        contact = await get_contact_link(db, user.tenant_id, user.user_id)
        if contact is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")
        if "customer_manager" in user.roles:
            ok = t.customer_id == contact["customer_id"]
        else:
            ok = t.requester_contact_id == contact["contact_id"]
        if not ok:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")
    return t


def _activity(user: CurrentUser, ticket: Ticket, kind: str, body: str, **kw) -> TicketActivity:
    return TicketActivity(
        tenant_id=user.tenant_id,
        ticket_id=ticket.ticket_id,
        kind=kind,
        author_id=user.user_id,
        author_name=user.display_name,
        body=body,
        **kw,
    )


async def _check_group(db: AsyncSession, tenant_id: UUID, group_id: UUID) -> ResolverGroup:
    g = (
        await db.execute(
            select(ResolverGroup).where(
                ResolverGroup.group_id == group_id, ResolverGroup.tenant_id == tenant_id
            )
        )
    ).scalar_one_or_none()
    if g is None or not g.is_active:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown or inactive group")
    return g


# ------------------------------------------------------------------ list
@router.get("", response_model=list[TicketOut])
async def list_tickets(
    status_filter: str | None = Query(default=None, alias="status"),
    mine: bool = Query(default=False),
    unassigned: bool = Query(default=False),
    priority: str | None = None,
    type: str | None = None,
    group_id: UUID | None = None,
    customer_id: UUID | None = None,
    assignee_user_id: UUID | None = None,
    q: str | None = None,
    limit: int = Query(default=500, le=1000),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> list[TicketOut]:
    stmt = select(Ticket).where(Ticket.tenant_id == user.tenant_id)

    if user.is_customer:
        contact = await get_contact_link(db, user.tenant_id, user.user_id)
        if contact is None:
            return []
        if "customer_manager" in user.roles:
            stmt = stmt.where(Ticket.customer_id == contact["customer_id"])
        else:
            stmt = stmt.where(Ticket.requester_contact_id == contact["contact_id"])
    else:
        if mine:
            stmt = stmt.where(Ticket.assignee_user_id == user.user_id)
        if unassigned:
            stmt = stmt.where(Ticket.assignee_user_id.is_(None))
        if priority:
            stmt = stmt.where(Ticket.priority == priority)
        if type:
            stmt = stmt.where(Ticket.type == type)
        if group_id:
            stmt = stmt.where(Ticket.group_id == group_id)
        if customer_id:
            stmt = stmt.where(Ticket.customer_id == customer_id)
        if assignee_user_id:
            stmt = stmt.where(Ticket.assignee_user_id == assignee_user_id)

    if status_filter == "open":
        stmt = stmt.where(Ticket.status.in_(OPEN_STATUSES))
    elif status_filter:
        stmt = stmt.where(Ticket.status.in_(status_filter.split(",")))

    if q and q.strip():
        needle = q.strip().lstrip("#")
        like = f"%{needle}%"
        conds = [Ticket.title.ilike(like), Ticket.requester_name.ilike(like)]
        if needle.isdigit():
            conds.append(Ticket.reference == int(needle))
        stmt = stmt.where(or_(*conds))

    stmt = stmt.order_by(Ticket.created_at.desc()).limit(limit)
    tickets = list((await db.execute(stmt)).scalars().all())
    return await _to_outs(db, user, tickets)


# ------------------------------------------------------------------ create
@router.post("", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    payload: TicketCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> TicketOut:
    customer_id = payload.customer_id
    requester_contact_id = payload.requester_contact_id
    requester_name = requester_email = requester_phone = None
    group_id = None
    impact = urgency = None
    priority = payload.priority
    channel = "agent"

    if user.is_customer:
        contact = await get_contact_link(db, user.tenant_id, user.user_id)
        if contact is None:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Your account is not linked to a customer contact"
            )
        customer_id = contact["customer_id"]
        requester_contact_id = contact["contact_id"]
        requester_name = contact["name"]
        requester_email = contact["email"]
        channel = "portal"
        if payload.type != "incident":
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Use the service catalogue to log requests",
            )
    else:
        impact, urgency = payload.impact, payload.urgency
        if payload.group_id:
            await _check_group(db, user.tenant_id, payload.group_id)
            group_id = payload.group_id
        if requester_contact_id is not None:
            contact_row = (
                await db.execute(
                    select(CustomerContact).where(
                        CustomerContact.contact_id == requester_contact_id,
                        CustomerContact.tenant_id == user.tenant_id,
                    )
                )
            ).scalar_one_or_none()
            if contact_row is None:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown contact")
            requester_name = contact_row.name
            requester_email = contact_row.email
            requester_phone = contact_row.phone
            customer_id = customer_id or contact_row.customer_id
        if customer_id is not None:
            cust = (
                await db.execute(
                    select(CustomerOrganisation.customer_id).where(
                        CustomerOrganisation.customer_id == customer_id,
                        CustomerOrganisation.tenant_id == user.tenant_id,
                    )
                )
            ).scalar_one_or_none()
            if cust is None:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown customer")
        matrix = await resolve_priority(db, user.tenant_id, impact, urgency)
        if matrix and "priority" not in payload.model_fields_set:
            priority = matrix

    ref = await _next_ref(db, user.tenant_id)
    if payload.service_id is not None:
        service_result = await db.execute(
            select(Service.service_id).where(
                Service.service_id == payload.service_id,
                Service.tenant_id == user.tenant_id,
                Service.is_active.is_(True),
            )
        )
        if service_result.scalar_one_or_none() is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown or inactive service")

    ticket = Ticket(
        tenant_id=user.tenant_id,
        reference=ref,
        type=payload.type,
        title=payload.title,
        description=payload.description,
        status="new",
        priority=priority,
        impact=impact,
        urgency=urgency,
        channel=channel,
        customer_id=customer_id,
        requester_contact_id=requester_contact_id,
        requester_name=requester_name,
        requester_email=requester_email,
        requester_phone=requester_phone,
        group_id=group_id,
        service_id=payload.service_id,
        created_by=user.user_id,
        updated_by=user.user_id,
    )
    db.add(ticket)
    await db.flush()
    await db.refresh(ticket)  # load server-set created_at for SLA maths
    await create_ticket_sla(db, ticket)

    db.add(_activity(user, ticket, "system", f"Ticket #{ref} created via {channel}"))
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="ticket",
        entity_id=ticket.ticket_id,
        action="create",
        after={"reference": ref, "title": ticket.title, "channel": channel},
    )
    await db.commit()
    await db.refresh(ticket)
    

    group_emails = await resolve_group_emails(db, user.tenant_id, ticket.group_id)
    emails = build_ticket_created_emails(ticket, group_emails)
    if emails:
        background_tasks.add_task(send_batch, emails)
    
    return (await _to_outs(db, user, [ticket]))[0]


# ------------------------------------------------------------------ read
@router.get("/{ticket_id}", response_model=TicketOut)
async def get_ticket(
    ticket_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> TicketOut:
    t = await _get_ticket_for_user(db, ticket_id, user)
    return (await _to_outs(db, user, [t]))[0]


# ------------------------------------------------------------------ status
@router.patch("/{ticket_id}/status", response_model=TicketOut)
async def change_status(
    ticket_id: UUID,
    payload: TicketStatusPatch,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> TicketOut:
    t = await _get_ticket_for_user(db, ticket_id, user)

    try:
        validate_transition(t.status, payload.status)
    except InvalidTransition as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))

    if user.is_customer:
        if (t.status, payload.status) not in CUSTOMER_TRANSITIONS:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "You can only confirm or reopen a resolved ticket",
            )
        if payload.status == "in_progress" and not (payload.status_reason or "").strip():
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "A reason is required when reopening"
            )

    if payload.status in REASON_REQUIRED and not (payload.status_reason or "").strip():
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "A reason is required for this status",
        )
    if payload.status == "resolved" and not (payload.resolution_summary or "").strip():
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Resolution summary required when resolving",
        )

    before_status = t.status
    t.status = payload.status
    t.updated_by = user.user_id
    now = datetime.now(timezone.utc)

    if payload.status_reason is not None:
        t.status_reason = payload.status_reason.strip() or None
    if payload.status == "resolved":
        t.resolution_summary = payload.resolution_summary.strip()
        t.resolved_at = now
    if payload.status == "closed":
        t.closed_at = now
    if payload.status == "in_progress" and before_status in ("resolved", "closed"):
        t.reopened_count += 1
        t.resolved_at = None
        t.closed_at = None

    await db.flush()
    await refresh_sla_results(db, t)

    body = f"Status changed from {before_status} to {payload.status}"
    if payload.status_reason:
        body += f". Reason: {payload.status_reason.strip()}"
    db.add(
        _activity(
            user, t, "system", body,
            before_value=before_status, after_value=payload.status,
        )
    )
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="ticket",
        entity_id=t.ticket_id,
        action="status_change",
        before={"status": before_status},
        after={"status": t.status, "reason": payload.status_reason},
    )
    await db.commit()
    await db.refresh(t)
    
    
    if payload.status == "resolved":
        emails = build_ticket_resolved_emails(t)
        if emails:
            background_tasks.add_task(send_batch, emails)
    
    return (await _to_outs(db, user, [t]))[0]


# ------------------------------------------------------------------ assign
@router.patch("/{ticket_id}/assignee", response_model=TicketOut)
async def assign(
    ticket_id: UUID,
    payload: TicketAssignPatch,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> TicketOut:
    t = await _get_ticket_for_user(db, ticket_id, user)

    new_name = None
    if payload.assignee_user_id is not None:
        ok = (
            await db.execute(
                select(TenantMembership.membership_id).where(
                    TenantMembership.tenant_id == user.tenant_id,
                    TenantMembership.user_id == payload.assignee_user_id,
                    TenantMembership.is_active.is_(True),
                    TenantMembership.role.in_(STAFF_ROLES),
                )
            )
        ).first()
        if ok is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "Assignee must be an active staff member"
            )
        new_name = (await user_names(db, user.tenant_id, [payload.assignee_user_id])).get(
            payload.assignee_user_id
        )

    before = str(t.assignee_user_id) if t.assignee_user_id else None
    t.assignee_user_id = payload.assignee_user_id
    t.updated_by = user.user_id

    db.add(
        _activity(
            user, t, "system",
            f"Assigned to {new_name}" if new_name else "Unassigned",
            before_value=before,
            after_value=str(payload.assignee_user_id) if payload.assignee_user_id else None,
        )
    )
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="ticket",
        entity_id=t.ticket_id,
        action="assign",
        before={"assignee_user_id": before},
        after={"assignee_user_id": str(payload.assignee_user_id) if payload.assignee_user_id else None},
    )
    await db.commit()
    await db.refresh(t)
    
    
    if payload.assignee_user_id is not None and payload.assignee_user_id != user.user_id:
        assignee_email = await resolve_user_email(db, user.tenant_id, payload.assignee_user_id)
        emails = build_ticket_assigned_emails(t, assignee_email)
        if emails:
            background_tasks.add_task(send_batch, emails)

    return (await _to_outs(db, user, [t]))[0]


# ------------------------------------------------------------------ triage fields
@router.patch("/{ticket_id}", response_model=TicketOut)
async def patch_ticket(
    ticket_id: UUID,
    payload: TicketPatch,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> TicketOut:
    t = await _get_ticket_for_user(db, ticket_id, user)
    sent = payload.model_fields_set
    changes: list[str] = []
    before: dict = {}
    after: dict = {}
    routed_group: ResolverGroup | None = None

    if "impact" in sent and payload.impact != t.impact:
        before["impact"], after["impact"] = t.impact, payload.impact
        t.impact = payload.impact
        changes.append(f"Impact set to {payload.impact}")
    if "urgency" in sent and payload.urgency != t.urgency:
        before["urgency"], after["urgency"] = t.urgency, payload.urgency
        t.urgency = payload.urgency
        changes.append(f"Urgency set to {payload.urgency}")

    new_priority = payload.priority
    if new_priority is None and ("impact" in sent or "urgency" in sent):
        new_priority = await resolve_priority(db, user.tenant_id, t.impact, t.urgency)
    priority_changed = False
    if new_priority and new_priority != t.priority:
        before["priority"], after["priority"] = t.priority, new_priority
        t.priority = new_priority
        changes.append(f"Priority changed to {new_priority}")
        priority_changed = True

    if payload.clear_group and t.group_id is not None:
        before["group_id"], after["group_id"] = str(t.group_id), None
        t.group_id = None
        changes.append("Removed from group")
    elif payload.group_id is not None and payload.group_id != t.group_id:
        g = await _check_group(db, user.tenant_id, payload.group_id)
        if t.group_id is not None and not (payload.group_reason or "").strip():
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "A reason is required to transfer a ticket"
            )
        before["group_id"] = str(t.group_id) if t.group_id else None
        after["group_id"] = str(g.group_id)
        t.group_id = g.group_id
        routed_group = g
        msg = f"Routed to {g.name}"
        if payload.group_reason:
            msg += f". Reason: {payload.group_reason.strip()}"
        changes.append(msg)

    if "service_id" in sent and payload.service_id != t.service_id:
        if payload.service_id is not None:
            service_result = await db.execute(
                select(Service.service_id).where(
                    Service.service_id == payload.service_id,
                    Service.tenant_id == user.tenant_id,
                    Service.is_active.is_(True),
                )
            )
            if service_result.scalar_one_or_none() is None:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown or inactive service")
        before["service_id"] = str(t.service_id) if t.service_id else None
        after["service_id"] = str(payload.service_id) if payload.service_id else None
        t.service_id = payload.service_id
        changes.append("Service classification updated")

    if not changes:
        return (await _to_outs(db, user, [t]))[0]

    t.updated_by = user.user_id
    await db.flush()
    if priority_changed:
        await reapply_policy(db, t)

    for c in changes:
        db.add(_activity(user, t, "system", c))
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="ticket",
        entity_id=t.ticket_id,
        action="update",
        before=before,
        after=after,
    )
    await db.commit()
    await db.refresh(t)

    if routed_group is not None:
        group_emails = await resolve_group_emails(db, user.tenant_id, routed_group.group_id)
        emails = build_ticket_routed_emails(
            t, routed_group.name, payload.group_reason, group_emails
        )
        if emails:
            background_tasks.add_task(send_batch, emails)
    return (await _to_outs(db, user, [t]))[0]


# ------------------------------------------------------------------ activity
@router.get("/{ticket_id}/activities", response_model=list[ActivityOut])
async def list_activities(
    ticket_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> list[TicketActivity]:
    await _get_ticket_for_user(db, ticket_id, user)

    stmt = select(TicketActivity).where(
        TicketActivity.ticket_id == ticket_id,
        TicketActivity.tenant_id == user.tenant_id,
    )
    if user.is_customer:  # internal notes never leave the service desk
        stmt = stmt.where(TicketActivity.kind != "internal")
    stmt = stmt.order_by(TicketActivity.created_at.asc())
    return list((await db.execute(stmt)).scalars().all())


@router.post(
    "/{ticket_id}/activities",
    response_model=ActivityOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_activity(
    ticket_id: UUID,
    payload: ActivityCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> TicketActivity:
    t = await _get_ticket_for_user(db, ticket_id, user)

    if user.is_customer and payload.kind == "internal":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Customers cannot add internal notes")

    activity = _activity(user, t, payload.kind, payload.body.strip())
    db.add(activity)

    if payload.kind == "public" and user.is_staff and t.first_response_at is None:
        # Only a real agent reply counts; automatic acknowledgements are "system".
        t.first_response_at = datetime.now(timezone.utc)
        await db.flush()
        await refresh_sla_results(db, t)

    await db.flush()
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="ticket_activity",
        entity_id=activity.activity_id,
        action="create_activity",
        after={"ticket_id": str(t.ticket_id), "kind": activity.kind},
    )

    if user.is_customer and t.status == "waiting_on_requester":
        t.status = "in_progress"
        db.add(
            _activity(
                user, t, "system", "Requester replied; status returned to in_progress",
                before_value="waiting_on_requester", after_value="in_progress",
            )
        )

    await db.commit()
    await db.refresh(activity)
    
    if payload.kind == "public" and user.is_staff:
        emails = build_ticket_public_reply_emails(t, activity.body or "", user.display_name)
        if emails:
            background_tasks.add_task(send_batch, emails)

    return activity

# ------------------------------------------------------------------ AI assist
@router.post("/{ticket_id}/suggest", response_model=TicketSuggestion)
async def suggest_ticket(
    ticket_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> TicketSuggestion:
    """Return an AI-generated troubleshooting suggestion for this ticket.

    Staff-only. Read-only: no field of the ticket is changed. The suggestion
    is audited (who requested it, for which ticket, which provider served it)
    so we can measure usefulness later.
    """
    t = await _get_ticket_for_user(db, ticket_id, user)
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")

    settings = get_settings()
    provider = (settings.ASSISTANT_PROVIDER or "disabled").strip().lower()
    if provider == "disabled":
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "AI assist is not configured. Set ASSISTANT_PROVIDER in .env.",
        )

    context = await gather_ticket_context(db, t, user)
    result = await assistant_suggest(context)
    if result is None:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "AI provider did not return a usable suggestion. Try again later.",
        )

    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="ticket",
        entity_id=t.ticket_id,
        action="assist_request",
        after={"provider": result.get("provider"), "model": result.get("model")},
    )
    await db.commit()

    return TicketSuggestion(**result)