from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import CurrentUser
from app.db import get_db
from app.models import CustomerOrganisation, SlaPolicy
from app.permissions import require_admin, require_staff
from app.schemas.admin import SlaPolicyCreate, SlaPolicyOut, SlaPolicyUpdate

router = APIRouter(prefix="/sla-policies", tags=["sla"])


async def _out(db: AsyncSession, tenant_id: UUID, rows: list[SlaPolicy]) -> list[SlaPolicyOut]:
    cust_ids = {p.customer_id for p in rows if p.customer_id}
    names = {}
    if cust_ids:
        names = dict(
            (
                await db.execute(
                    select(CustomerOrganisation.customer_id, CustomerOrganisation.name).where(
                        CustomerOrganisation.tenant_id == tenant_id,
                        CustomerOrganisation.customer_id.in_(cust_ids),
                    )
                )
            ).all()
        )
    out = []
    for p in rows:
        o = SlaPolicyOut.model_validate(p)
        o.customer_name = names.get(p.customer_id)
        out.append(o)
    return out


async def _assert_unambiguous(
    db: AsyncSession, tenant_id: UUID, scope: tuple, exclude: UUID | None = None
) -> None:
    """Spec 8: reject ambiguous overlapping rules at configuration time."""
    customer_id, ticket_type, priority = scope
    rows = (
        await db.execute(
            select(SlaPolicy).where(SlaPolicy.tenant_id == tenant_id, SlaPolicy.is_active.is_(True))
        )
    ).scalars().all()
    for p in rows:
        if p.policy_id == exclude:
            continue
        if (p.customer_id, p.ticket_type, p.priority) == (customer_id, ticket_type, priority):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Policy '{p.name}' already covers exactly this scope. "
                "Deactivate it or change this rule's scope.",
            )


@router.get("", response_model=list[SlaPolicyOut])
async def list_policies(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> list[SlaPolicyOut]:
    rows = (
        await db.execute(
            select(SlaPolicy)
            .where(SlaPolicy.tenant_id == user.tenant_id)
            .order_by(SlaPolicy.is_active.desc(), SlaPolicy.name)
        )
    ).scalars().all()
    return await _out(db, user.tenant_id, list(rows))


@router.post("", response_model=SlaPolicyOut, status_code=status.HTTP_201_CREATED)
async def create_policy(
    payload: SlaPolicyCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> SlaPolicyOut:
    if payload.response_minutes > payload.resolution_minutes:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Response target can't be longer than resolution"
        )
    if payload.customer_id is not None:
        ok = (
            await db.execute(
                select(CustomerOrganisation.customer_id).where(
                    CustomerOrganisation.customer_id == payload.customer_id,
                    CustomerOrganisation.tenant_id == user.tenant_id,
                )
            )
        ).first()
        if ok is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown customer")
    await _assert_unambiguous(
        db, user.tenant_id, (payload.customer_id, payload.ticket_type, payload.priority)
    )
    p = SlaPolicy(
        tenant_id=user.tenant_id,
        name=payload.name.strip(),
        customer_id=payload.customer_id,
        ticket_type=payload.ticket_type,
        priority=payload.priority,
        response_minutes=payload.response_minutes,
        resolution_minutes=payload.resolution_minutes,
    )
    db.add(p)
    await db.flush()
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="sla_policy", entity_id=p.policy_id, action="create",
        after=payload.model_dump(mode="json"),
    )
    await db.commit()
    await db.refresh(p)
    return (await _out(db, user.tenant_id, [p]))[0]


@router.patch("/{policy_id}", response_model=SlaPolicyOut)
async def update_policy(
    policy_id: UUID,
    payload: SlaPolicyUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> SlaPolicyOut:
    p = (
        await db.execute(
            select(SlaPolicy).where(
                SlaPolicy.policy_id == policy_id, SlaPolicy.tenant_id == user.tenant_id
            )
        )
    ).scalar_one_or_none()
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Policy not found")
    sent = payload.model_fields_set
    new_resp = payload.response_minutes if "response_minutes" in sent and payload.response_minutes else p.response_minutes
    new_reso = payload.resolution_minutes if "resolution_minutes" in sent and payload.resolution_minutes else p.resolution_minutes
    if new_resp > new_reso:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Response target can't be longer than resolution"
        )
    if payload.is_active and not p.is_active:
        await _assert_unambiguous(
            db, user.tenant_id, (p.customer_id, p.ticket_type, p.priority), exclude=p.policy_id
        )
    if "name" in sent and payload.name:
        p.name = payload.name.strip()
    p.response_minutes, p.resolution_minutes = new_resp, new_reso
    if "is_active" in sent and payload.is_active is not None:
        p.is_active = payload.is_active
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="sla_policy", entity_id=p.policy_id, action="update",
        after=payload.model_dump(exclude_unset=True, mode="json"),
    )
    await db.commit()
    await db.refresh(p)
    return (await _out(db, user.tenant_id, [p]))[0]
