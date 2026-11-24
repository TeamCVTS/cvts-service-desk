"""Service requests: catalogue submission, approval, fulfilment checklist."""

from datetime import date, datetime, timezone
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import CurrentUser, require_tenant
from app.db import get_db
from app.models import (
    CatalogueItem,
    CustomerContact,
    ServiceRequest,
    ServiceRequestActivity,
    ServiceRequestTask,
    TenantMembership,
)
from app.permissions import APPROVER_ROLES, STAFF_ROLES, require_staff
from app.schemas.service_request import (
    SrApprovalOut,
    SrActivityOut,
    SrAssign,
    SrCreate,
    SrDecision,
    SrDetail,
    SrNote,
    SrOut,
    SrTaskOut,
    SrTaskPatch,
    SrTransition,
)
from app.services.contacts import get_contact_link
from app.services.people import customer_names, group_names, user_names
from app.services.sr_workflow import OPEN_STATUSES, REASON_REQUIRED, available_transitions

router = APIRouter(prefix="/service-requests", tags=["service-requests"])
from app.services.notifications import (
    build_sr_created_emails,
    build_sr_decision_emails,
    build_sr_status_emails,
    resolve_approver_emails,
    resolve_group_emails,
    send_batch,
)


# ------------------------------------------------------------------ helpers
def _can_decide(user: CurrentUser, r: ServiceRequest) -> bool:
    return (
        r.status == "pending_approval"
        and bool(APPROVER_ROLES.intersection(user.roles))
        and r.requester_user_id != user.user_id
    )


async def _build(db: AsyncSession, user: CurrentUser, rows: list[ServiceRequest]) -> list[SrOut]:
    if not rows:
        return []
    ids = [r.request_id for r in rows]
    tasks: dict[UUID, list[ServiceRequestTask]] = {}
    for t in (
        await db.execute(
            select(ServiceRequestTask)
            .where(ServiceRequestTask.request_id.in_(ids))
            .order_by(ServiceRequestTask.position)
        )
    ).scalars():
        tasks.setdefault(t.request_id, []).append(t)

    act_stmt = select(ServiceRequestActivity).where(ServiceRequestActivity.request_id.in_(ids))
    if user.is_customer:
        act_stmt = act_stmt.where(ServiceRequestActivity.kind != "internal")
    acts: dict[UUID, list[ServiceRequestActivity]] = {}
    for a in (await db.execute(act_stmt.order_by(ServiceRequestActivity.created_at))).scalars():
        acts.setdefault(a.request_id, []).append(a)

    assignees = await user_names(db, user.tenant_id, [r.assignee_user_id for r in rows])
    groups = await group_names(db, user.tenant_id, [r.group_id for r in rows])
    customers = await customer_names(db, user.tenant_id, [r.customer_id for r in rows])

    out = []
    for r in rows:
        approval = None
        if r.approval_decision:
            approval = SrApprovalOut(
                by=r.approval_by_name, decision=r.approval_decision,
                reason=r.approval_reason, at=r.approval_at,
            )
        out.append(
            SrOut(
                request_id=r.request_id,
                reference=r.reference,
                item_id=r.item_id,
                item_name=r.item_name,
                title=r.title,
                status=r.status,
                priority=r.priority,
                needs_approval=r.needs_approval,
                requester_name=r.requester_name,
                requester_email=r.requester_email,
                requester_user_id=r.requester_user_id,
                customer_id=r.customer_id,
                customer_name=customers.get(r.customer_id),
                assignee_user_id=r.assignee_user_id,
                assignee_name=assignees.get(r.assignee_user_id),
                group_id=r.group_id,
                group_name=groups.get(r.group_id),
                created_at=r.created_at,
                updated_at=r.updated_at,
                details=[SrDetail(**d) for d in r.answers],
                tasks=[
                    SrTaskOut(task_id=t.task_id, label=t.label, done=t.done, position=t.position)
                    for t in tasks.get(r.request_id, [])
                ],
                approval=approval,
                activities=[
                    SrActivityOut(
                        activity_id=a.activity_id, kind=a.kind, to_status=a.to_status,
                        author_name=a.author_name, body=a.body, created_at=a.created_at,
                    )
                    for a in acts.get(r.request_id, [])
                ],
                allowed_next=available_transitions(
                    r.status, r.needs_approval, staff=user.is_staff
                ),
                can_decide=_can_decide(user, r),
            )
        )
    return out


async def _get_for_user(db: AsyncSession, request_id: UUID, user: CurrentUser) -> ServiceRequest:
    r = (
        await db.execute(
            select(ServiceRequest).where(
                ServiceRequest.request_id == request_id,
                ServiceRequest.tenant_id == user.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")
    if user.is_customer:
        contact = await get_contact_link(db, user.tenant_id, user.user_id)
        if contact is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")
        if "customer_manager" in user.roles:
            ok = r.customer_id == contact["customer_id"]
        else:
            ok = r.requester_contact_id == contact["contact_id"]
        if not ok:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")
    return r


def _event(user: CurrentUser, r: ServiceRequest, kind: str, *, to: str | None = None, body: str | None = None):
    return ServiceRequestActivity(
        tenant_id=user.tenant_id,
        request_id=r.request_id,
        kind=kind,
        to_status=to,
        author_id=user.user_id,
        author_name=user.display_name,
        body=body,
    )


def _validate_answers(item: CatalogueItem, answers: dict[str, str]) -> list[dict]:
    details = []
    for f in item.fields:
        raw = (answers.get(f["key"]) or "").strip()
        if f.get("required") and not raw:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, f"'{f['label']}' is required"
            )
        if raw:
            kind = f["kind"]
            if kind == "select" and raw not in f.get("options", []):
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_ENTITY, f"'{f['label']}': choose one of the listed options"
                )
            if kind == "date":
                try:
                    date.fromisoformat(raw)
                except ValueError:
                    raise HTTPException(
                        status.HTTP_422_UNPROCESSABLE_ENTITY, f"'{f['label']}' must be a date (YYYY-MM-DD)"
                    )
            if kind == "number":
                try:
                    float(raw)
                except ValueError:
                    raise HTTPException(
                        status.HTTP_422_UNPROCESSABLE_ENTITY, f"'{f['label']}' must be a number"
                    )
        details.append({"label": f["label"], "value": raw or "Not given"})
    return details


# ------------------------------------------------------------------ list / read
@router.get("", response_model=list[SrOut])
async def list_requests(
    status_filter: str | None = Query(default=None, alias="status"),
    item_id: UUID | None = None,
    mine: bool = False,
    open_only: bool = False,
    q: str | None = None,
    limit: int = Query(default=500, le=1000),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> list[SrOut]:
    stmt = select(ServiceRequest).where(ServiceRequest.tenant_id == user.tenant_id)
    if user.is_customer:
        contact = await get_contact_link(db, user.tenant_id, user.user_id)
        if contact is None:
            return []
        if "customer_manager" in user.roles:
            stmt = stmt.where(ServiceRequest.customer_id == contact["customer_id"])
        else:
            stmt = stmt.where(ServiceRequest.requester_contact_id == contact["contact_id"])
    elif mine:
        stmt = stmt.where(ServiceRequest.assignee_user_id == user.user_id)

    if status_filter:
        stmt = stmt.where(ServiceRequest.status.in_(status_filter.split(",")))
    if open_only:
        stmt = stmt.where(ServiceRequest.status.in_(OPEN_STATUSES))
    if item_id:
        stmt = stmt.where(ServiceRequest.item_id == item_id)
    if q and q.strip():
        like = f"%{q.strip().lstrip('SR-').lstrip('#')}%"
        stmt = stmt.where(or_(ServiceRequest.title.ilike(like), ServiceRequest.requester_name.ilike(like), text("service_request.reference::text like :n").bindparams(n=like)))
    rows = list((await db.execute(stmt.order_by(ServiceRequest.created_at.desc()).limit(limit))).scalars())
    return await _build(db, user, rows)


@router.get("/{request_id}", response_model=SrOut)
async def get_request(
    request_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> SrOut:
    r = await _get_for_user(db, request_id, user)
    return (await _build(db, user, [r]))[0]


# ------------------------------------------------------------------ create
@router.post("", response_model=SrOut, status_code=status.HTTP_201_CREATED)
async def create_request(
    payload: SrCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> SrOut:
    item = (
        await db.execute(
            select(CatalogueItem).where(
                CatalogueItem.item_id == payload.item_id,
                CatalogueItem.tenant_id == user.tenant_id,
                CatalogueItem.status == "published",
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That service isn't available")

    customer_id = contact_id = requester_user = requester_email = None
    requester_name = user.display_name
    if user.is_customer:
        contact = await get_contact_link(db, user.tenant_id, user.user_id)
        if contact is None:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Your account is not linked to a customer contact"
            )
        customer_id, contact_id = contact["customer_id"], contact["contact_id"]
        requester_name, requester_email = contact["name"], contact["email"]
        requester_user = user.user_id
    elif payload.requester_contact_id is not None:
        c = (
            await db.execute(
                select(CustomerContact).where(
                    CustomerContact.contact_id == payload.requester_contact_id,
                    CustomerContact.tenant_id == user.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if c is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown contact")
        customer_id, contact_id = c.customer_id, c.contact_id
        requester_name, requester_email, requester_user = c.name, c.email, c.user_id
    else:
        requester_email, requester_user = user.email, user.user_id

    details = _validate_answers(item, payload.answers)
    if payload.notes and payload.notes.strip():
        details.append({"label": "Additional notes", "value": payload.notes.strip()})

    title = item.name
    if item.title_field and (payload.answers.get(item.title_field) or "").strip():
        title = f"{item.name}: {payload.answers[item.title_field].strip()}"

    ref = int(
        (await db.execute(text("select public.next_sr_ref(:t)"), {"t": str(user.tenant_id)})).scalar_one()
    )
    r = ServiceRequest(
        tenant_id=user.tenant_id,
        reference=ref,
        item_id=item.item_id,
        item_name=item.name,
        item_version=item.version,
        title=title,
        status="submitted",
        priority=payload.priority,
        needs_approval=item.needs_approval,
        answers=details,
        customer_id=customer_id,
        requester_contact_id=contact_id,
        requester_user_id=requester_user,
        requester_name=requester_name,
        requester_email=requester_email,
        group_id=item.routing_group_id,
    )
    db.add(r)
    await db.flush()
    for i, label in enumerate(item.tasks):
        db.add(ServiceRequestTask(tenant_id=user.tenant_id, request_id=r.request_id, position=i, label=label))
    db.add(_event(user, r, "status", to="submitted"))
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="service_request", entity_id=r.request_id, action="create",
        after={"reference": ref, "item": item.name, "needs_approval": item.needs_approval},
    )
    await db.commit()
    await db.refresh(r)
    

    approver_emails = (
        await resolve_approver_emails(
            db, user.tenant_id, r.group_id, exclude_user_id=r.requester_user_id
        )
        if r.needs_approval
        else []
    )
    emails = build_sr_created_emails(r, approver_emails)
    if emails:
        background_tasks.add_task(send_batch, emails)
    
    return (await _build(db, user, [r]))[0]


# ------------------------------------------------------------------ status
@router.post("/{request_id}/transition", response_model=SrOut)
async def transition(
    request_id: UUID,
    payload: SrTransition,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> SrOut:
    r = await _get_for_user(db, request_id, user)
    allowed = available_transitions(r.status, r.needs_approval, staff=user.is_staff)
    if payload.to not in allowed:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Cannot move a request from '{r.status}' to '{payload.to}'",
        )
    reason = (payload.reason or "").strip()
    if payload.to in REASON_REQUIRED and not reason:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "A reason is required to cancel")

    if payload.to == "fulfilled":
        open_tasks = (
            await db.execute(
                select(ServiceRequestTask.task_id).where(
                    ServiceRequestTask.request_id == r.request_id,
                    ServiceRequestTask.done.is_(False),
                )
            )
        ).first()
        if open_tasks is not None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "Finish every fulfilment task first"
            )

    before = r.status
    r.status = payload.to
    if payload.to == "in_fulfilment" and r.assignee_user_id is None and user.is_staff:
        r.assignee_user_id = user.user_id
    if payload.to == "closed":
        r.closed_at = datetime.now(timezone.utc)

    db.add(_event(user, r, "status", to=payload.to, body=reason or None))
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="service_request", entity_id=r.request_id, action="status_change",
        before={"status": before}, after={"status": payload.to, "reason": reason or None},
    )
    await db.commit()
    await db.refresh(r)
   


    approver_emails = (
        await resolve_approver_emails(
            db, user.tenant_id, r.group_id, exclude_user_id=r.requester_user_id
        )
        if r.status == "pending_approval"
        else []
    )
    emails = build_sr_status_emails(r, approver_emails)
    if emails:
        background_tasks.add_task(send_batch, emails)
    
    return (await _build(db, user, [r]))[0]


# ------------------------------------------------------------------ approval
@router.post("/{request_id}/decision", response_model=SrOut)
async def decide(
    request_id: UUID,
    payload: SrDecision,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> SrOut:
    r = await _get_for_user(db, request_id, user)
    if r.status != "pending_approval":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "This request isn't awaiting approval")
    if not APPROVER_ROLES.intersection(user.roles):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only an administrator or group lead can approve requests"
        )
    if r.requester_user_id == user.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can't approve your own request")
    reason = (payload.reason or "").strip()
    if payload.decision == "rejected" and not reason:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "A reason is required to reject")

    r.status = payload.decision
    r.approval_decision = payload.decision
    r.approval_by_id = user.user_id
    r.approval_by_name = user.display_name
    r.approval_reason = reason or None
    r.approval_at = datetime.now(timezone.utc)

    db.add(_event(user, r, "status", to=payload.decision, body=reason or None))
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="service_request", entity_id=r.request_id, action=f"approval_{payload.decision}",
        after={"reason": reason or None},
    )
    await db.commit()
    await db.refresh(r)


    group_emails = (
        await resolve_group_emails(db, user.tenant_id, r.group_id)
        if r.approval_decision == "approved"
        else []
    )
    emails = build_sr_decision_emails(r, group_emails)
    if emails:
        background_tasks.add_task(send_batch, emails)
    
    return (await _build(db, user, [r]))[0]


# ------------------------------------------------------------------ tasks / assignee / notes
@router.patch("/{request_id}/tasks/{task_id}", response_model=SrOut)
async def toggle_task(
    request_id: UUID,
    task_id: UUID,
    payload: SrTaskPatch,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> SrOut:
    r = await _get_for_user(db, request_id, user)
    if r.status != "in_fulfilment":
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Tasks can only be changed while the request is in fulfilment"
        )
    t = (
        await db.execute(
            select(ServiceRequestTask).where(
                ServiceRequestTask.task_id == task_id, ServiceRequestTask.request_id == request_id
            )
        )
    ).scalar_one_or_none()
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    before_done = t.done
    t.done = payload.done
    t.done_by = user.user_id if payload.done else None
    t.done_at = datetime.now(timezone.utc) if payload.done else None
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="service_request_task",
        entity_id=t.task_id,
        action="toggle_task",
        before={"done": before_done},
        after={"done": t.done, "request_id": str(r.request_id)},
    )
    await db.commit()
    await db.refresh(r)
    return (await _build(db, user, [r]))[0]


@router.patch("/{request_id}/assignee", response_model=SrOut)
async def assign(
    request_id: UUID,
    payload: SrAssign,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> SrOut:
    r = await _get_for_user(db, request_id, user)
    name = None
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
        name = (await user_names(db, user.tenant_id, [payload.assignee_user_id])).get(payload.assignee_user_id)
    r.assignee_user_id = payload.assignee_user_id
    db.add(_event(user, r, "internal", body=f"Assigned to {name}" if name else "Unassigned"))
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="service_request", entity_id=r.request_id, action="assign",
        after={"assignee_user_id": str(payload.assignee_user_id) if payload.assignee_user_id else None},
    )
    await db.commit()
    await db.refresh(r)
    return (await _build(db, user, [r]))[0]


@router.post("/{request_id}/activities", response_model=SrOut)
async def add_note(
    request_id: UUID,
    payload: SrNote,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> SrOut:
    r = await _get_for_user(db, request_id, user)
    if user.is_customer and payload.kind == "internal":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Customers cannot add internal notes")
    event = _event(user, r, payload.kind, body=payload.body.strip())
    db.add(event)
    await db.flush()
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="service_request_activity",
        entity_id=event.activity_id,
        action="create_activity",
        after={"request_id": str(r.request_id), "kind": event.kind},
    )
    await db.commit()
    await db.refresh(r)
    return (await _build(db, user, [r]))[0]
